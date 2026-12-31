import json
import logging
import os
import signal
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    stream=sys.stdout
)

logger = logging.getLogger('devops-task-board')

ROOT = Path(__file__).resolve().parent

# Connection settings come from environment variables
DB_SETTINGS = {
    'host': os.environ.get('DB_HOST'),
    'port': os.environ.get('DB_PORT', '5432'),
    'dbname': os.environ.get('DB_NAME', 'taskboard'),
    'user': os.environ.get('DB_USER'),
    'password': os.environ.get('DB_PASSWORD'),
    'sslmode': os.environ.get('DB_SSLMODE', 'require'),
    'connect_timeout': 3,
}

# Added only when the table is first created
SEED_TASKS = [
    ('Build Docker image', True),
    ('Deploy application to Kubernetes', False),
    ('Configure Prometheus monitoring', False),
]

SCHEMA_LOCK_ID = 727001
schema_ready = threading.Event()

FILES = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/static/styles.css': ('static/styles.css', 'text/css; charset=utf-8'),
    '/static/app.js': ('static/app.js', 'application/javascript; charset=utf-8'),
    '/static/images/logo.svg': ('static/images/logo.svg', 'image/svg+xml'),
    '/static/images/empty-state.svg': ('static/images/empty-state.svg', 'image/svg+xml'),
}


def connect():
    if not DB_SETTINGS['host']:
        raise psycopg.OperationalError('DB_HOST is not set')

    return psycopg.connect(**DB_SETTINGS, row_factory=dict_row)


def query(sql, params=()):
    # Commits on success, rolls back on error, then closes
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def log_db_error(action, error):
    text = str(error).strip()
    password = DB_SETTINGS['password']

    if password:
        text = text.replace(password, '***')

    logger.error('%s failed: %s: %s', action, type(error).__name__, text)


def init_schema():
    with connect() as conn:
        # Only one Pod at a time can run this section
        conn.execute('SELECT pg_advisory_xact_lock(%s)', (SCHEMA_LOCK_ID,))

        found = conn.execute(
            "SELECT to_regclass('public.tasks') IS NOT NULL AS found"
        ).fetchone()['found']

        if found:
            return

        conn.execute(
            'CREATE TABLE IF NOT EXISTS tasks ('
            'id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
            'title VARCHAR(120) NOT NULL, '
            'done BOOLEAN NOT NULL DEFAULT FALSE)'
        )

        with conn.cursor() as cursor:
            cursor.executemany(
                'INSERT INTO tasks (title, done) VALUES (%s, %s)',
                SEED_TASKS
            )


def init_schema_with_retry():
    while not schema_ready.is_set():
        try:
            init_schema()
            schema_ready.set()
            logger.info('Database is ready')
        except psycopg.Error as error:
            log_db_error('Database setup (retrying in 5s)', error)
            time.sleep(5)


def database_ready():
    if not schema_ready.is_set():
        return False

    try:
        query('SELECT 1')
        return True
    except psycopg.Error as error:
        log_db_error('Readiness check', error)
        return False


def parse_task_id(path):
    if not path.startswith('/api/tasks/'):
        return None

    try:
        task_id = int(path.rsplit('/', 1)[-1])
    except ValueError:
        return None

    return task_id if 0 < task_id < 2 ** 63 else None


class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        logger.info('%s %s', self.address_string(), fmt % args)

    def send_bytes(self, code, body, content_type='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def respond(self, code, obj):
        self.send_bytes(code, json.dumps(obj).encode('utf-8'))

    def db_unavailable(self, action, error):
        log_db_error(action, error)
        self.respond(503, {'error': 'Database unavailable'})

    def read_json(self):
        try:
            size = int(self.headers.get('Content-Length', '0'))

            if not 0 < size <= 4096:
                return None

            obj = json.loads(self.rfile.read(size))

            return obj if isinstance(obj, dict) else None

        except ValueError:
            return None

    def do_GET(self):
        path = urlparse(self.path).path
        now = datetime.now(timezone.utc).isoformat()

        # Liveness never touches the database
        if path == '/healthcheck':
            return self.respond(200, {'status': 'healthy', 'timestamp': now})

        if path == '/readyz':
            if database_ready():
                return self.respond(200, {'status': 'ready', 'timestamp': now})

            return self.respond(503, {'status': 'not ready', 'timestamp': now})

        if path == '/api/tasks':
            try:
                tasks = query('SELECT id, title, done FROM tasks ORDER BY id')
            except psycopg.Error as error:
                return self.db_unavailable('List tasks', error)

            return self.respond(200, {'tasks': tasks})

        if path not in FILES:
            return self.respond(404, {'error': 'Not found'})

        filename, content_type = FILES[path]

        return self.send_bytes(200, (ROOT / filename).read_bytes(), content_type)

    def do_POST(self):
        if urlparse(self.path).path != '/api/tasks':
            return self.respond(404, {'error': 'Not found'})

        obj = self.read_json()
        title = obj.get('title') if obj else None

        if (
            not isinstance(title, str)
            or not title.strip()
            or len(title.strip()) > 120
            or '\x00' in title
        ):
            return self.respond(400, {'error': 'Title must contain 1–120 characters'})

        try:
            task = query(
                'INSERT INTO tasks (title) VALUES (%s) RETURNING id, title, done',
                (title.strip(),)
            )[0]
        except UnicodeError:
            return self.respond(400, {'error': 'Title has invalid characters'})
        except psycopg.Error as error:
            return self.db_unavailable('Create task', error)

        logger.info('Created task id=%s', task['id'])

        return self.respond(201, task)

    def do_PATCH(self):
        task_id = parse_task_id(urlparse(self.path).path)

        if task_id is None:
            return self.respond(404, {'error': 'Not found'})

        obj = self.read_json()

        if not obj or not isinstance(obj.get('done'), bool):
            return self.respond(400, {'error': 'done must be boolean'})

        try:
            rows = query(
                'UPDATE tasks SET done = %s WHERE id = %s RETURNING id, title, done',
                (obj['done'], task_id)
            )
        except psycopg.Error as error:
            return self.db_unavailable('Update task', error)

        if not rows:
            return self.respond(404, {'error': 'Task not found'})

        return self.respond(200, rows[0])

    def do_DELETE(self):
        task_id = parse_task_id(urlparse(self.path).path)

        if task_id is None:
            return self.respond(404, {'error': 'Not found'})

        try:
            rows = query('DELETE FROM tasks WHERE id = %s RETURNING id', (task_id,))
        except psycopg.Error as error:
            return self.db_unavailable('Delete task', error)

        if not rows:
            return self.respond(404, {'error': 'Task not found'})

        return self.respond(200, {'deleted': task_id})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '8080'))

    # Stop promptly when Docker or Kubernetes sends SIGTERM
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    # Connect in the background, so the app starts even if the database is down
    threading.Thread(target=init_schema_with_retry, daemon=True).start()

    server = ThreadingHTTPServer(('0.0.0.0', port), Handler)

    logger.info('DevOps Task Board listening on port %s', port)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
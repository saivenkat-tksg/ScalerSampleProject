FROM python:3.12-slim

# Send logs straight to stdout/stderr and skip .pyc files
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install libraries first, so Docker can cache this layer
COPY devops-task-board/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY devops-task-board/ ./

# Numeric non-root user, so Kubernetes runAsNonRoot can verify it
USER 10001:10001

EXPOSE 8080

CMD ["python", "app.py"]
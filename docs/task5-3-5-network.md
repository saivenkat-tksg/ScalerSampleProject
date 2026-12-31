# Task 5, checks 3-5: network policies (output copied from the terminal)

## 3. Allowed: request from the tools namespace
PS> kubectl run client -n tools --rm -i --restart=Never --image=curlimages/curl -- curl -sS -m 5 http://task-board.task-board.svc.cluster.local/healthcheck
{"status": "healthy", "timestamp": "2026-12-31T12:02:34.141307+00:00"}

## 4. Blocked: request from the default namespace
PS> kubectl run client -n default --rm -i --restart=Never --image=curlimages/curl -- curl -sS -m 5 http://task-board.task-board.svc.cluster.local/healthcheck
curl: (28) Connection timed out after 5002 milliseconds

## 5. Egress: application Pod to an external address
PS> kubectl exec -n task-board deploy/task-board -- python -c "import socket; socket.create_connection(('1.1.1.1', 443), 5)"
TimeoutError: timed out
command terminated with exit code 1

# Task 5, check 7: readiness (output from the terminal)

PS> kubectl delete networkpolicy allow-database -n task-board
networkpolicy.networking.k8s.io "allow-database" deleted from task-board namespace

PS> kubectl get pods -n task-board
NAME                         READY   STATUS    RESTARTS   AGE
task-board-c654bd4d9-9nlb6   0/1     Running   0          2m
task-board-c654bd4d9-jqc4t   0/1     Running   0          109s

PS> kubectl logs -n task-board deploy/task-board --tail=5
2026-12-31 12:10:18,796 ERROR Readiness check failed: ConnectionTimeout: connection timeout expired
2026-12-31 12:10:18,797 INFO 10.0.1.110 "GET /readyz HTTP/1.1" 503 -
2026-12-31 12:10:21,590 INFO 10.0.1.110 "GET /healthcheck HTTP/1.1" 200 -

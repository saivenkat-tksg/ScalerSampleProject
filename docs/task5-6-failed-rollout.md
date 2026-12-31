# Task 5, check 6: failed rollout (output copied from the terminal)

PS> (Get-Content k8s\config.yaml) -replace 'DB_HOST: .*', 'DB_HOST: wrong-host.invalid' | kubectl apply -f -
configmap/task-board-config configured
PS> kubectl rollout restart deployment/task-board -n task-board
deployment.apps/task-board restarted
PS> kubectl get pods -n task-board
NAME                          READY   STATUS    RESTARTS   AGE
task-board-586fc566cb-rjlzj   1/1     Running   0          6m31s
task-board-586fc566cb-tb86m   1/1     Running   0          6m43s
task-board-6b78c66b9f-8q685   0/1     Running   0          23s

The new Pod is not ready and the old Pods keep serving (task5-6-old-pods-serving.png).

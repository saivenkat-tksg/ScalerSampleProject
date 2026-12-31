# Task 3.1: the problem with in-memory storage

Image: srivenkatasaiachari/devops-task-board:v1, 2 replicas, no database.

1. A task added to Pod 1 ("Only on Pod 1") appeared on Pod 1 but not on Pod 2.
   Evidence: task3-add-to-pod1.png, task3-different-pods.png
2. After kubectl rollout restart, the added task was gone.
   Evidence: task3-restart.png, task3-new-pods.png, task3-data-lost.png

Why: each Pod keeps the task list in its own process memory. Pods do not share
memory, and a restart replaces the process, so the list starts again from the
three built-in tasks.

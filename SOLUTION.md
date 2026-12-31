# DevOps Task Board on Amazon EKS

## Architecture

```mermaid
flowchart TB
  subgraph VPC["AWS VPC 10.0.0.0/16 (ap-south-1, 2 AZs)"]
    subgraph PUB["Public subnet"]
      NAT[NAT gateway]
    end
    subgraph PRIV["Private subnets: EKS worker nodes"]
      subgraph tools["Namespace: tools"]
        C[Test client / load Pod]
      end
      subgraph tb["Namespace: task-board"]
        S[Service ClusterIP :80]
        P["Pods :8080 (2 to 5, HPA)"]
      end
    end
    subgraph DB["Database subnets"]
      R[("RDS PostgreSQL :5432")]
    end
  end
  C --> S --> P --> R
  PRIV -. outbound only .-> NAT --> I((Internet))
```

Images: `srivenkatasaiachari/devops-task-board:v1` and `:v2` (Docker Hub, public).
Terraform state: S3, versioned, encrypted, private, with S3 native locking.

## Difference from the specification

Nodes are `c7i-flex.large` (2 vCPU, 4 GB) instead of `t3.medium`, because the
AWS Free plan account rejected `t3.medium`.

## Setup

Needs Terraform 1.10+, AWS CLI v2, kubectl and Docker. Commands are PowerShell.

1. Sign in: `aws login`
2. State bucket:
   `terraform -chdir=terraform/bootstrap init`
   `terraform -chdir=terraform/bootstrap apply`
3. In `terraform/versions.tf`, set the backend bucket to the `state_bucket` output.
4. Create `terraform/terraform.tfvars` containing `my_ip_cidr = "<your IP>/32"`.
5. Create the environment:
   `terraform -chdir=terraform init`
   `terraform -chdir=terraform apply`
6. Connect: `aws eks update-kubeconfig --region ap-south-1 --name task-board-eks`
7. Set `DB_HOST` in `k8s/config.yaml` to `terraform -chdir=terraform output -raw rds_endpoint`.
8. Deploy:

```powershell
kubectl apply -f k8s/namespaces.yaml
kubectl apply -f k8s/config.yaml
$u = terraform -chdir=terraform output -raw db_username
$p = terraform -chdir=terraform output -raw db_password
kubectl create secret generic task-board-db -n task-board "--from-literal=DB_USER=$u" "--from-literal=DB_PASSWORD=$p"
kubectl apply -f k8s/app.yaml
kubectl apply -f k8s/networkpolicy.yaml
```

9. Open the app: `kubectl port-forward -n task-board svc/task-board 8080:80`,
   then http://localhost:8080

## Verification and evidence (in `docs/`)

| Check | Result | Evidence |
|---|---|---|
| Nodes Ready, metrics | Pass | task2-nodes.png |
| RDS reachable from cluster only | Pass | task2-database-cluster.png, task2-database-laptop.png |
| Remote state | Pass | task2-state-list.png, task2-state-s3.png, task2-state-folder.png |
| In-memory problem (v1) | Shown | task3-observations.md |
| Resources and logs | Pass | task4-validation.txt |
| 1 Persistence and 2 Consistency | Pass | task5-1-2-persistence-consistency.png |
| 3, 4, 5 Network and egress policy | Pass | task5-3-5-network.md |
| 6 Failed rollout and recovery | Pass | task5-6-failed-rollout.md, task5-6-old-pods-serving.png, task5-6-recovered.png |
| 7 Readiness without restarts | Pass | task5-7-readiness.md |
| 8 Autoscaling out and in | Pass | task5-8-scale-out.png, task5-8-scale-in.png |
| Teardown | Done | task6-*.png, task6-elastic-ips.txt |

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| Node group `CREATE_FAILED`, not eligible for Free Tier | Use a free-tier eligible instance type |
| `kubectl`: `executable aws not found` | Restart the terminal so AWS CLI is on PATH |
| Pods `0/1` | Check `kubectl logs`, `DB_HOST`, the Secret and the `allow-database` policy |
| `kubectl` cannot reach the API | Your IP changed: update `terraform.tfvars` and apply |
| Egress test says `Network is unreachable` | An IPv6 address was tried; test with an IPv4 address |

## Teardown

```powershell
terraform -chdir=terraform destroy
```

Confirm in the console that EKS, EC2, NAT gateway, Elastic IP and RDS are gone.
Delete the state bucket last: in S3, **Empty** it (removes all versions), then **Delete**.

## Answers

**What could go wrong without state locking?**
Two applies can read the same old state and change infrastructure at once. One
can overwrite the other's state, leaving duplicate or untracked resources or a
corrupted state. With locking, the second run cannot proceed until the first ends.

**Is base64 encryption? Who can read a Secret?**
No. It is encoding, and anyone can decode it. Anyone allowed to read Secrets in
the `task-board` namespace can read it, such as cluster admins. So can anyone
who can create Pods there, by mounting the Secret. The password is also in the
Terraform state, so access to the state bucket must be limited.

**What does the egress NetworkPolicy add beyond the RDS security group?**
The security group controls who can reach the database, and it allows every
worker node, so every Pod on them. The egress policy controls where the
application Pods can connect: only DNS and the database subnets. A compromised
application Pod cannot send data to the internet or reach other services.
# NT533 ECS EC2 Monitoring Mock Services

Four real HTTP services (Auth, Product, Order, Payment) for monitoring demonstration, sharing the same Python/FastAPI source but built as 4 GHCR images. The business behavior is **simulated**; metrics are real Prometheus metrics.

## Prerequisites
- A GitHub repository to receive this folder and an Actions runner enabled. The GitHub Container Registry packages must be set to **Public** for unauthenticated pulls by ECS. Publishing is handled by GitHub Actions (no local Docker Desktop).
- AWS CLI in PowerShell configured with required IAM privileges, ECS EC2 container instances in an ECS cluster.
- An existing ECS execution role called `ecsTaskExecutionRole` (change parameter if needed) with CloudWatch Logs permissions.

## Build / publish images
Commit folder `mock-api` and `.github/workflows/publish-mock-images.yml` to a GitHub repository. On push to `main`, GitHub Actions builds and publishes:
- `ghcr.io/<github-owner-lowercase>/nt533-auth:latest`
- `ghcr.io/<github-owner-lowercase>/nt533-product:latest`
- `ghcr.io/<github-owner-lowercase>/nt533-order:latest`
- `ghcr.io/<github-owner-lowercase>/nt533-payment:latest`

Make the new GHCR packages public before ECS pulls them. Use immutable SHA tags for reproducible deployments outside a quick lab.

## Register ECS task definitions
```powershell
aws logs create-log-group --log-group-name /ecs/nt533-mock --profile default --region us-east-1
.\scripts\register-tasks.ps1 -AwsProfile default -Region us-east-1 -ImageOwner HuynhHoaAn-UIT
```
This registers **4 Task Definitions** with EC2 compatibility, bridge networking, dynamically assigned host ports, 128 CPU units per container, 256 MiB task memory, environment variable `SERVICE_NAME`, and awslogs. `SERVICE_NAME` selects which business API it represents. It does **not** create ECS Services or EC2 instances.

## ECS Service setup
Create 4 ECS Services, one per Task Definition. Run each with desiredCount=1 and EC2 launch type. Without placement constraints, ECS might schedule multiple tasks on the same EC2; add task placement constraints, or a `spread` strategy across `instanceId`, if separate EC2 placement is needed. For guaranteed one service per specific instance, add a distinct instance attribute and `memberOf` constraint. For ALB routing, use a separate target group per service and proper security group rules for ephemeral host ports (bridge dynamic host ports). Consider `awsvpc` if you prefer predictable port/security group handling.

## Prometheus
Endpoints for each running task:
- `GET /health`
- `GET /metrics` (Prometheus metrics)
- `GET /simulate?delay_ms=100&fail_rate=0.1` (latency / error simulation)
- `POST /api/auth/login`, `GET /api/products`, `POST /api/orders`, `POST /api/payments`

Prometheus must scrape the current task endpoints (EC2 private IP + dynamic host port) through ECS-aware discovery or a generated `file_sd` config. **Do not hardcode task IP addresses:** redeployments can change the targets. An EC2 monitoring host must be able to access those ports over the VPC network; lock access to the monitoring security group. Node Exporter on ECS nodes and cAdvisor (or ECS/CloudWatch Container Insights) provide infrastructure/container metrics, separate from business metrics.

## Example PowerShell traffic
```powershell
1..100 | ForEach-Object { Invoke-RestMethod 'http://<SERVICE-ALB-DNS>/simulate?delay_ms=50&fail_rate=0.05' }
```

## Useful PromQL
```promql
sum by(service) (rate(nt533_http_requests_total[2m]))
sum by(service) (rate(nt533_http_requests_total{status=~"5.."}[2m]))
histogram_quantile(0.95, sum by(service,le) (rate(nt533_http_request_duration_seconds_bucket[5m])))
sum by(service) (increase(nt533_business_operations_total[5m]))
```

## Important scope
This package **does not** demonstrate real authentication, orders, or payment processing. It models those APIs for operations and monitoring demonstrations. No database is required.

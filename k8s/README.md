# Local Kubernetes deployment lab

This lab runs the existing authenticated FastAPI container in a local
kind cluster (Kubernetes running in Docker). No Azure services, paid model
calls, public ingress or real credentials are required.

Prerequisites: Docker, kind and kubectl. From the repository root:

```bash
kind create cluster --name energy-agent
docker build -t langgraph-energy-agent:local .
kind load docker-image langgraph-energy-agent:local --name energy-agent
```

Generate your own random API key and create a Kubernetes Secret. For bash:

```bash
key="$(openssl rand -hex 32)"
kubectl create secret generic energy-agent-secret --from-literal=ENERGY_AGENT_API_KEY="$key"
kubectl apply -f k8s/local.yaml
kubectl rollout status deployment/energy-agent --timeout=180s
kubectl get deployments,pods,services
kubectl port-forward svc/energy-agent 18000:8000
```

In a second terminal:
```bash
curl -fsS http://127.0.0.1:18000/health
curl -i -X POST http://127.0.0.1:18000/ask -H 'Content-Type: application/json' -d '{"question":"test"}'
```
Expect HTTP 200 on health and 401 on unauthenticated ask. The CI additionally
checks authenticated invalid input (422); none of these requests invoke an LLM.

The manifest includes a single replica, ClusterIP service, resource requests
and limits, health probes, and Secret-based application authentication.
This is a local deployment exercise, not AKS or enterprise production readiness.
The health endpoint verifies process liveness only; it does not demonstrate
RAG readiness or model connectivity. No persistent index, rate limiting,
external access or real OpenAI key is configured.

Clean up with `kind delete cluster --name energy-agent`. Never commit secrets.

## PowerShell operations and replica scaling drill

On a Windows PowerShell 7 or Linux PowerShell runner with kubectl installed, after the local kind lab is running:

```powershell
pwsh -File scripts/k8s-operations.ps1
pwsh -File scripts/k8s-operations.ps1 -ScaleTest
```

The script verifies the local kind context, lists workloads and optionally scales the deployment from one to two ready replicas and restores one replica in a finally block. The smoke-test workflow exercises this script. No model calls are made. This demonstrates infrastructure scaling and readiness only: it is not an autoscaling or throughput benchmark or proof of high availability. Do not scale live inference against shared local Chroma storage; durable data and telemetry need separate architecture.

For local diagnosis inspect `kubectl get pods`, `kubectl describe deployment energy-agent` and `kubectl rollout status deployment/energy-agent`. Use container logs in a trusted environment only; avoid sharing keys, prompts or user data.

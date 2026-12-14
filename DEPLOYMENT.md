# AI Token Tracker — Container, Kubernetes, and Monitoring Guide

## 1. Run with Docker (App only)
```powershell
docker compose up -d --build
```
- App UI: http://localhost:8000
- Health probe: http://localhost:8000/health
- Prometheus metrics: http://localhost:8000/metrics

## 2. Run with Docker (App + Prometheus + Grafana)
```powershell
docker compose --profile monitoring up -d --build
```
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (`admin` / `admin`, Prometheus datasource pre-configured)

## 3. Run with Podman (same files, daemonless)
```powershell
podman compose up -d --build
# Or with monitoring:
podman compose --profile monitoring up -d --build
```

## 4. Deploy to Kubernetes (`kind`)
1. Build and load the image into `kind`:
   ```powershell
   # Docker:
   docker build -t ai-token-tracker:1.0 .
   kind load docker-image ai-token-tracker:1.0

   # Or Podman:
   podman build -t ai-token-tracker:1.0 .
   podman save -o ai-token-tracker.tar localhost/ai-token-tracker:1.0
   kind load image-archive ai-token-tracker.tar
   ```
2. Apply app manifests:
   ```powershell
   kubectl apply -f k8s/
   kubectl get pods,svc,pvc
   kubectl port-forward svc/ai-token-tracker 8000:80
   ```

## 5. Install Prometheus & Grafana in Kubernetes (Helm)
```powershell
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack --namespace monitoring --create-namespace
kubectl apply -f k8s/monitoring/
```

Access Prometheus & Grafana:
```powershell
# Prometheus (http://localhost:9090)
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090

# Grafana password + UI (http://localhost:3000)
$pw = kubectl -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}"
[System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($pw))
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
```

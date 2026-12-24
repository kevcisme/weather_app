# Kubernetes deployment

The API and dashboard run in the `weather` namespace. The dashboard is on port 30060 of any node, for example <http://192.168.86.11:30060>.

```bash
deploy/k8s/deploy.sh
```

It needs a clean git tree, Docker, the `homelab` kubectl context, and SSH access to bossserver and the worker nodes. It builds both images, loads them onto each worker, and rolls them out. The API gets the read-only database login.

To go back to the previous version: `kubectl --context homelab -n weather rollout undo deployment/dashboard` (or `deployment/api`).

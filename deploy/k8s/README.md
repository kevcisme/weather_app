# Kubernetes

The API and dashboard run in the `weather` namespace. The dashboard is on port 30060 of any node, for example <http://192.168.86.11:30060>.

New versions arrive by themselves; see [the CI/CD notes](../README.md). After changing a file in this folder, run:

```bash
deploy/k8s/apply.sh
```

It needs the `homelab` kubectl context and SSH access to bossserver, which holds the database password.

"""Points each Deployment at the newest image CI has pushed. Runs in the cluster as a CronJob.

TARGETS is "deployment=registry/repository:tag ...". Uses only the standard library.
"""
import json
import os
import re
import ssl
import sys
import urllib.request

SA = "/var/run/secrets/kubernetes.io/serviceaccount"
MANIFESTS = ("application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, "
             "application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json")


def registry_digest(host: str, repo: str, tag: str) -> str:
    with urllib.request.urlopen(f"https://{host}/token?scope=repository:{repo}:pull", timeout=20) as r:
        token = json.load(r)["token"]
    request = urllib.request.Request(f"https://{host}/v2/{repo}/manifests/{tag}", method="HEAD",
                                     headers={"Authorization": f"Bearer {token}", "Accept": MANIFESTS})
    with urllib.request.urlopen(request, timeout=20) as r:
        digest = r.headers["Docker-Content-Digest"] or ""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError(f"unexpected digest {digest!r}")
    return digest


def kube(method: str, path: str, body: dict | None = None) -> dict:
    with open(f"{SA}/token") as f:
        headers = {"Authorization": f"Bearer {f.read()}", "Content-Type": "application/strategic-merge-patch+json"}
    host, port = os.environ["KUBERNETES_SERVICE_HOST"], os.environ["KUBERNETES_SERVICE_PORT"]
    request = urllib.request.Request(f"https://{host}:{port}{path}", method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=20, context=ssl.create_default_context(cafile=f"{SA}/ca.crt")) as r:
        return json.load(r)


def follow(namespace: str, name: str, ref: str) -> None:
    base, tag = ref.rsplit(":", 1)
    host, repo = base.split("/", 1)
    wanted = f"{base}@{registry_digest(host, repo, tag)}"
    path = f"/apis/apps/v1/namespaces/{namespace}/deployments/{name}"
    containers = kube("GET", path)["spec"]["template"]["spec"]["containers"]
    current = next(c["image"] for c in containers if c["name"] == name)
    if current == wanted:
        print(f"{name}: up to date")
        return
    patch = {"spec": {"template": {"spec": {"containers": [{"name": name, "image": wanted}]}}}}
    kube("PATCH", path, patch)
    print(f"{name}: {current} -> {wanted}")


def main() -> int:
    with open(f"{SA}/namespace") as f:
        namespace = f.read().strip()
    failed = False
    for target in os.environ["TARGETS"].split():
        name, ref = target.split("=", 1)
        try:
            follow(namespace, name, ref)
        except Exception as e:  # one broken image must not hold up the other
            print(f"{name}: {e!r}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

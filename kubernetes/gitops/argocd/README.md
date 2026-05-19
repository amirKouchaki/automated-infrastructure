# Argo CD GitOps Project

Self-managed Argo CD installation and platform orchestration manifests.

- `chart/` installs Argo CD itself.
- `chart/values.yaml` contains only Argo CD Helm values.
- `bootstrap/argocd.yaml` is the raw Application manifest that lets Argo CD manage this chart.
- `bootstrap/platform-applicationset.yaml` is the raw ApplicationSet manifest for the other GitOps projects.

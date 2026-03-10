# Kubespray Static Vars Source

Files under this directory are operator-managed static Kubespray vars used by:

- `make prepare-kubespray-install`

Expected baseline directories:

- `all/`
- `k8s_cluster/`

Dynamic mirror/offline links are not hardcoded here; they are injected from:

- `config/kubespray-config.yml`

Do not edit generated runtime files under `generated/kubespray/install`.

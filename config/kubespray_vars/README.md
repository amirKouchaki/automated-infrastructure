# Kubespray Static Vars Source

Files under this directory are operator-managed static Kubespray vars used by:

- `make prepare-kubespray-install`

Expected baseline directories:

- `all/`
- `k8s_cluster/`

Dynamic mirror/offline links are not hardcoded here; they are injected from:

- `config/kubespray-config.yml`

How to pass other variables:

- Static values: put them directly in `config/kubespray_vars/{all,k8s_cluster}/<file>.yml`.
- Dynamic endpoint-derived values: define them in `config/kubespray-config.yml` using `endpoint:<service>.<endpoint>`.
- Literal dynamic values are also supported in `config/kubespray-config.yml` (including `${ENV_VAR:-fallback}` interpolation).
- Current dynamic support is intentionally limited to:
  - `offline.yml`
  - `containerd.yml` (`containerd_registries_mirrors`)

Do not edit generated runtime files under `generated/kubespray/install`.

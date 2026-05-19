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
- Dynamic endpoint-derived values: define them in `config/kubespray-config.yml` using `@{endpoint:<service>.<endpoint>.host}` or `@{endpoint:<service>.<endpoint>.url}` tokens.
- Dynamic VM IP values: define them in `config/kubespray-config.yml` using `@{vm:<name>.ip}` tokens.
- Dynamic VLAN values: define them in `config/kubespray-config.yml` using `@{vlan:<name>.tag}`, `@{vlan:<name>.subnet}`, or related VLAN tokens.
- Literal dynamic values are also supported in `config/kubespray-config.yml` (including `${ENV_VAR:-fallback}` interpolation).
- In `group_vars_overrides`, keys are treated as folders until the first `.yml`/`.yaml` key, then nested keys are treated as variable paths for that file.
- `@{...}` tokens can be embedded inside larger strings; all non-token text is passed through as-is.

Do not edit generated runtime files under `generated/kubespray/install`.

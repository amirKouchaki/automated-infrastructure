# 12 - Kubespray Install Prep

## Purpose

`prepare-kubespray-install` builds a runnable Kubespray inventory tree at:

- `generated/kubespray/install`

It composes this tree from:

1. Kubespray sample inventory (`<kubespray_submodule_path>/inventory/sample`)
2. Static operator-owned vars (`config/kubespray_vars/{all,k8s_cluster}/**`)
3. Dynamic endpoint-to-var mappings (`config/kubespray-config.yml`)

## Source of Truth

- Cluster node topology: `config/vms.yaml` (`k8s_cluster`, `k8s_control_plane`, `k8s_worker`)
- Static Kubespray vars: `config/kubespray_vars/{all,k8s_cluster}/**`
- Dynamic mirror/offline mapping: `config/kubespray-config.yml`

Generated output is ephemeral and fully rebuilt each run.

## Mapping Schema

`config/kubespray-config.yml`

```yaml
kubespray_config:
  group_vars_overrides:
    all:
      offline.yml:
        files_repo: "@{endpoint:nexus.kubespray-files.url}"
        ubuntu_repo: "@{endpoint:nexus.apt.url}"
        docker_image_repo: "@{endpoint:nexus.docker.host}"
        quay_image_repo: "@{endpoint:nexus.quay.host}"
        kube_image_repo: "@{endpoint:nexus.k8s.host}"
        github_image_repo: "@{endpoint:nexus.ghcr.host}"
      containerd.yml:
        containerd_registries_mirrors:
          - prefix: docker.io
            mirrors:
              - host: "@{endpoint:nexus.docker.url}"
                capabilities: ["pull", "resolve"]
                skip_verify: false
          - prefix: quay.io
            mirrors:
              - host: "@{endpoint:nexus.quay.url}"
                capabilities: ["pull", "resolve"]
                skip_verify: false
          - prefix: registry.k8s.io
            mirrors:
              - host: "@{endpoint:nexus.k8s.url}"
                capabilities: ["pull", "resolve"]
                skip_verify: false
          - prefix: ghcr.io
            mirrors:
              - host: "@{endpoint:nexus.ghcr.url}"
                capabilities: ["pull", "resolve"]
                skip_verify: false
    k8s_cluster:
      k8s-net-cilium.yml:
        cilium_install_extra_flags: "--repository @{endpoint:nexus.kubespray-files.http_url}/helm.cilium.io/"
```

Rules:

- Dynamic transforms follow the shared config flow documented in `config/README.md`: env interpolation, YAML parse/merge, transform index build, recursive token replacement, then validation.
- `config/kubespray-config.yml` is part of that main config bundle, so `@{...}` works here as whole values or embedded inside larger strings.
- `config/kubespray_vars/**` is static source material copied by Kubespray prep and is not dynamically transformed.
- Endpoint transform forms:
  - `@{endpoint:<service>.<endpoint>.host}` (host only)
  - `@{endpoint:<service>.<endpoint>.url}` (`https://` URL)
  - `@{endpoint:<service>.<endpoint>.https_url}` (`https://` URL)
  - `@{endpoint:<service>.<endpoint>.http_url}` (`http://` URL)
- VM transform forms:
  - `@{vm:<name>.ip}` (VM IPv4 address)
- VLAN transform forms:
  - `@{vlan:<name>.tag}` (VLAN tag number)
  - `@{vlan:<name>.subnet}` (VLAN subnet CIDR)
  - `@{vlan:<name>.gateway}` (VLAN gateway IP)
  - `@{vlan:<name>.gateway_cidr}` (VLAN gateway CIDR)
- Literal values are used as-is; env interpolation `${...}` works before validation.
- Endpoint refs must resolve to one enabled public endpoint.
- Override keys are interpreted as folders until the first key ending in `.yml` or `.yaml`, which is treated as the target file.
- Target file must exist in `config/kubespray_vars/<group>/<file>`.
- Supported groups: `all`, `k8s_cluster`.
- `@{...}` tokens can be embedded inside larger strings; all non-token text is preserved.
- For every mapped file, generated output is written into sidecar file `group_vars/<group>/<optional-folders>/99-generated-<file-stem>.yml`; base files remain untouched.

## Command

```bash
make prepare-kubespray-install
```

This command:

1. Loads and validates config.
2. Rebuilds `generated/kubespray/install`.
3. Generates `generated/kubespray/install/hosts.yaml`.
4. Overlays static files from `config/kubespray_vars/{all,k8s_cluster}/**`.
5. Applies mapped overrides into generated `group_vars` files.
6. Writes debug context to `generated/kubespray/install/context.json`.

## Generated `hosts.yaml` Shape

- `kube_control_plane`: hosts from ansible group `k8s_control_plane`
- `kube_node`: hosts from ansible group `k8s_worker`
- `etcd`: same as control plane (stacked etcd)
- `k8s_cluster.children`: `kube_control_plane`, `kube_node`
- `calico_rr.hosts`: empty by default

Host vars include:

- `ansible_host`
- `ansible_user`
- `ip`
- `access_ip`
- `etcd_member_name` (control-plane hosts only)

## Minimal Static Files

Expected static directories:

- `config/kubespray_vars/all/`
- `config/kubespray_vars/k8s_cluster/`

Minimal starter example:

- `config/kubespray_vars/all/offline.yml`
- `config/kubespray_vars/k8s_cluster/k8s-cluster.yml`

## Failure Modes

- Missing `k8s_control_plane` or `k8s_worker` nodes.
- Unknown/disabled endpoint ref in mapping.
- Mapped endpoint without `public_fqdn`.
- Target mapped file missing in `config/kubespray_vars`.
- Invalid YAML in target file after static overlay.

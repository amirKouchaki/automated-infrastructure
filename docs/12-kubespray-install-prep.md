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
        files_repo: nexus.kubespray-files
        ubuntu_repo: nexus.apt
        docker_image_repo: nexus.docker
        quay_image_repo: nexus.quay
        kube_image_repo: nexus.k8s
        github_image_repo: nexus.ghcr
      containerd.yml:
        containerd_registries_mirrors:
          docker.io: nexus.docker
          quay.io: nexus.quay
          registry.k8s.io: nexus.k8s
          ghcr.io: nexus.ghcr
```

Rules:

- Endpoint refs are `<service>.<endpoint>`.
- Endpoint must resolve to one enabled public endpoint.
- Target file must exist in `config/kubespray_vars/<group>/<file>`.
- Supported groups: `all`, `k8s_cluster`.
- `offline.yml` mapped values are rendered as URLs: `https://<public_fqdn>`.
- `containerd.yml` maps `containerd_registries_mirrors` from registry-prefix keys to endpoint refs and renders Kubespray mirror entries with `host=https://<public_fqdn>`, `capabilities=["pull","resolve"]`, `skip_verify=false`.
- For every mapped file, generated output is written into sidecar file `group_vars/<group>/99-generated-<file-stem>.yml`; base files remain untouched.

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

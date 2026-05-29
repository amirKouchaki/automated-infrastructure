# Config Layout

Configuration is split by concern, Laravel-style.

- `app.yaml`: global app/runtime settings, DNS zones, and required environment variable names
- `kubespray-config.yml`: mapped endpoint overrides for Kubespray `group_vars` files
- `proxy-access.yml`: declarative proxy access policies (who can reach which public endpoints)
- `endpoints.yaml`: central routable endpoint catalog, edge definitions, and backend definitions
- `defaults.yaml`: shared defaults for VM provisioning
- `proxmox.yaml`: Proxmox connection settings
- `networking.yaml`: bridge/VLAN/network model
- `routeros.yaml`: RouterOS VM and RouterOS provider baseline settings
- `vmid.yaml`: deterministic VMID rules
- `vms.yaml`: VM inventory and per-VM attributes (`is_core` decides phase 03 vs 04)

VM notes:

- `host_offset` sets the last octet in VLAN subnet (`192.168.<tag>.<host_offset>`).
- `disk_profiles` is required per VM and must include `efi`, `main`, and `cloudinit`.
- Each `disk_profiles.*` value references a key under `defaults.disks` (profile names), not a raw Proxmox storage ID.
  - No disk profile names are hardcoded; any profile key under `defaults.disks` is valid.
  - `vm_drives` and `vm-drives` are both accepted and normalized to `vm-drives`.
  - `defaults.disks.<profile>.storage_pool` carries the actual Proxmox storage name (for example `vm-drives`).
- `extra_disks` is optional per VM and is a map keyed by SCSI slot. Each value needs `name`, `size`, `profile`, and `serial`; disks are attached as raw SCSI devices and are not mounted by cloud-init. Terraform validates allowed slots.
- Routable service endpoints must be declared in `endpoints.yaml`; VM-embedded `services` entries are rejected.

Runtime secret and environment values are read from `.env` (gitignored).

Kubespray static vars source:

- `config/kubespray_vars/all/`
- `config/kubespray_vars/k8s_cluster/`

Common environment-driven settings:

- `PUBLIC_DOMAIN` (base public domain, for example `example.com`)
- `HELM_PUBLIC_DOMAIN` (base Helm public domain, for example `helm.example.com`)
- `DNS_ZONES` (comma-separated DNS zones, for example `example.com,helm.example.com,homelab.arpa`)
- `BOOTSTRAP_DNS_SERVERS` (optional operator override for core VM cloud-init public DNS resolvers; fallback is defined only in `defaults.bootstrap_dns_servers`)
- `NEXUS_APT_DISTRIBUTION` (APT distribution codename, for example `noble`)
- `K8S_INGRESS_VIP_HOST_OFFSET` (last octet for the Kubernetes ingress VIP; valid range `101..254`)

Client mirror policy:

- `defaults.yaml` `defaults.client_apt_mirror_uri`: APT mirror URI used by client bootstrap; typically `@{endpoint:nexus.apt.url}`.
- `defaults.yaml` `defaults.client_docker_mirror_uri`: Docker registry mirror URI used by client bootstrap; typically `@{endpoint:nexus.docker.url}`.
- `defaults.yaml` `defaults.client_pip_index_url`: pip index URL used by client bootstrap; typically `@{endpoint:nexus.pip.url}/simple`.
- These values are explicit config fields and may use endpoint transform tokens.

Core DNS policy:

- During `make core-vms`, render injects per-VM DNS override for core hosts in `reverse_proxy` group so they use bind9 DNS.
- Other core hosts keep `BOOTSTRAP_DNS_SERVERS`.
- No Ansible playbook mutates host resolver DNS afterward.

Proxy access model:

- `proxy-access.yml` `proxy_access.defaults.internal_profile`: fallback profile for `internal` service endpoints.
- `proxy-access.yml` `proxy_access.defaults.dmz_profile`: global profile for all `dmz` service endpoints.
- `proxy-access.yml` `proxy_access.defaults.wireguard_always_allow`: append WireGuard admin subnet to internal route allow-lists when enabled.
- `proxy-access.yml` `proxy_access.profiles.<profile>.allow_endpoints`:
  - `[]` means deny-all.
  - `["*"]` means full-access.
  - explicit endpoint refs use `<service>.<endpoint>` from public routes in `endpoints.yaml`.
- `proxy-access.yml` `proxy_access.bindings[]` maps a profile to subjects for internal endpoints only:
  - `match.vms` (VM names)
  - `match.groups` (ansible groups)
  - `match.vlans` (VLAN names)
- Binding precedence:
  - for internal endpoints: `vms` > `groups` > `vlans` > defaults.
  - same-precedence ties: last binding in file wins.

Minimal effective `proxy-access.yml` starter:

```yaml
proxy_access:
  defaults:
    internal_profile: deny-all
    dmz_profile: full-access
    wireguard_always_allow: true

  profiles:
    deny-all:
      allow_endpoints: []
    full-access:
      allow_endpoints: ["*"]
    mirrors-only:
      allow_endpoints:
        - nexus.apt
        - nexus.docker

  bindings:
    - profile: full-access
      match:
        groups: [core]
    - profile: mirrors-only
      match:
        vlans: [k8s, media, storage]
```

Nexus repository model:

- `app.yaml` `nexus.apt_proxy`: managed APT proxy repository contract.
- `app.yaml` `nexus.pip_proxy`: managed PyPI/pip proxy repository contract.
  - The matching enabled Nexus endpoint must be `nexus.pip` and use `params.traefik.add_prefix: /repository/<repository_name>`.
- `app.yaml` `nexus.docker_proxies`: managed Docker proxy list contract.
- `app.yaml` `nexus.helm_proxies`: managed Helm proxy list contract.
  - `name` is the public endpoint ref suffix (`nexus.<name>`).
  - `repository_name` defaults to `helm-proxy-<name>` when omitted.
  - A matching enabled Nexus endpoint must use `params.traefik.add_prefix: /repository/<repository_name>`.
- `app.yaml` `nexus.raw_hosted_repositories`: managed raw hosted repository names (kebab-case).

GitOps project model:

- `app.yaml` `gitlab.gitops.project_group_id` selects the GitLab group where GitOps projects are created.
- `app.yaml` `gitlab.gitops.bootstrap.revision` selects the Git revision used by the bootstrap self-management Application.
- `app.yaml` `gitlab.gitops.bootstrap.argocd_project_name` selects which declared GitOps project contains the self-managed Argo CD chart.
- `app.yaml` `gitlab.gitops.bootstrap.argocd_chart_path` selects the chart path inside that project.
- `app.yaml` `gitlab.gitops.bootstrap.argocd_application_manifest_path` selects the raw Application manifest path inside that project.
- `app.yaml` `gitlab.gitops.bootstrap.platform_applicationset_manifest_path` selects the raw ApplicationSet manifest path inside that project.
- `app.yaml` `gitlab.gitops.bootstrap.argocd_repo_creds_secret_name` selects the Argo CD repo-creds Secret name.
- `app.yaml` `gitlab.gitops.bootstrap.prometheus_crds_repository_url` selects the Helm repository URL used for Prometheus Operator CRDs; typically `@{endpoint:nexus.prometheus-community.url}`.
- `app.yaml` `gitlab.gitops.bootstrap.traefik_crds_repository_url` selects the Helm repository URL used for Traefik CRDs; typically `@{endpoint:nexus.traefik.url}`.
- `app.yaml` `gitlab.gitops.projects` is the explicit ordered list of GitOps project names.
- `app.yaml` `gitlab.gitops.source_path` is still validated as the local source root, and each listed project must have a matching child directory.
- `make gitops-sync` reads this declaration directly from `app.yaml` and pushes local project contents to GitLab `main`.
- Placeholder directories are intentionally ignored unless they are listed in `gitlab.gitops.projects`.
- Current projects are declared directly under `platform-gitops`.

Kubespray offline files model:

- `app.yaml` `kubespray.offline.submodule_path`: repository-relative path to Kubespray checkout.
- `app.yaml` `kubespray.offline.files_list_relative_path`: path inside Kubespray checkout to `files.list`.
- `app.yaml` `kubespray.offline.files_endpoint_name`: Nexus endpoint name from `endpoints.yaml` used for file uploads/downloads.
- `app.yaml` `kubespray.offline.target_arch`: target artifact architecture used when generating `files.list` (currently fixed to `amd64`).
- In `endpoints.yaml`, that endpoint must be an enabled Nexus route with:
  - `public_fqdn`
  - `target_port`
  - `params.traefik.add_prefix` in form `/repository/<raw-repo-name>`
- `<raw-repo-name>` in endpoint `add_prefix` must exist in `nexus.raw_hosted_repositories`.

Config transform model:

- Main bundle files support explicit `@{rule:reference.property}` transforms anywhere inside string values.
- Transform flow:
  1. Load only the required top-level config bundle files listed above.
  2. Render `${ENV_VAR:-fallback}` placeholders in each file.
  3. Parse YAML and deep-merge the files into one config object.
  4. Build transform rule indexes from that merged config object.
  5. Recursively replace every `@{...}` token in every string in that merged object.
  6. Validate and normalize the final transformed config.
  7. Generators consume only the transformed/normalized config.
- This means `@{...}` works in `app.yaml`, `kubespray-config.yml`, `proxy-access.yml`, `endpoints.yaml`, `defaults.yaml`, `proxmox.yaml`, `networking.yaml`, `routeros.yaml`, `vmid.yaml`, and `vms.yaml`.
- This does not mean every file under `config/` is transformed. `config/kubespray_vars/**` is static source material copied by Kubespray prep and is not dynamically transformed.
- Tokens can be whole string values or embedded inside larger strings.
- Current endpoint properties:
  - `@{endpoint:<service>.<endpoint>.host}` -> public endpoint host only
  - `@{endpoint:<service>.<endpoint>.url}` -> `https://<public_fqdn>`
  - `@{endpoint:<service>.<endpoint>.https_url}` -> `https://<public_fqdn>`
  - `@{endpoint:<service>.<endpoint>.http_url}` -> `http://<public_fqdn>`
  - `@{endpoint:<service>.<endpoint>.traefik_service}` -> `params.traefik.service`
  - `@{endpoint:<service>.<endpoint>.traefik_service_url}` -> `params.traefik.service_url`
  - `@{endpoint:<service>.<endpoint>.traefik_add_prefix}` -> `params.traefik.add_prefix`
- Current VM properties:
  - `@{vm:<name>.ip}` -> VM IPv4 address
- Current VM group properties:
  - `@{vm_group:<ansible_group>.name}` -> the only VM in the normalized Ansible group
  - `@{vm_group:<ansible_group>.ip}` -> that VM's IPv4 address
  - Group refs normalize hyphens and underscores the same way Ansible groups do.
- Current VLAN properties:
  - `@{vlan:<name>.name}` -> VLAN name
  - `@{vlan:<name>.tag}` -> VLAN tag number
  - `@{vlan:<name>.id}` -> VLAN tag number
  - `@{vlan:<name>.subnet}` -> VLAN subnet CIDR
  - `@{vlan:<name>.cidr}` -> VLAN subnet CIDR
  - `@{vlan:<name>.gateway}` -> VLAN gateway IP
  - `@{vlan:<name>.gateway_cidr}` -> VLAN gateway CIDR
  - `@{vlan:<name>.interface_name}` -> RouterOS VLAN interface name
  - `@{vlan:<name>.group}` -> VLAN-derived Ansible group name
- Transform rules build their own indexes using explicit selector projections. Selectors return flat rows with the matched raw value, source path, and only the fields the rule requested.

Kubespray install prep mapping model:

- `kubespray-config.yml` `kubespray_config.group_vars_overrides.<group>.<folder>...<file>.{vars} = <value>`
- Supported groups: `all`, `k8s_cluster`.
- Values are already transformed by the shared config transform engine before Kubespray sidecars are generated.
- Folder keys are read until a key ending in `.yml` or `.yaml`; that key is treated as the target file.
- All dynamic overrides are written as generated sidecar files `group_vars/<group>/<optional-folders>/99-generated-<file-stem>.yml`; base source files are not rewritten.
- Dynamic override target files must exist in `config/kubespray_vars/<group>/`.

Scope note:

- `defaults.yaml` is for infrastructure/provisioning defaults only.
- Service-specific runtime paths (for example Docker compose root paths) belong in the owning Ansible role defaults, not global config.

RouterOS bootstrap note:

- `routeros.initial_host_ip` is optional and should be set only for first-time bootstrap after manual DHCP discovery.
- Normal steady-state operations use `routeros.static_host_ip`.
- `routeros.provider_scheme` / `routeros.provider_port` control Terraform RouterOS REST transport.
- `routeros.external_vpn.*` controls L2TP policy routing and Iran CIDR source file.
- `routeros.external_vpn.routing_enabled` toggles policy routing, VPN egress NAT, and VPN egress forwarding for the external L2TP VPN.
- `routeros.external_vpn.iran_cidrs_file` must be repository-relative (for example `terraform/02-router-config/iran_ips.txt`).
- `routeros.admin_vpn.*` controls admin WireGuard access, peer keys, and generated client profile location.
- `routeros.admin_vpn.forward_allow_any` toggles broad admin-vpn forwarding across managed networks.
- Admin WireGuard client DNS is fixed to the `bind9` VM IP (no admin-vpn DNS override setting).
- Admin WireGuard endpoint host is fixed to `routeros.static_host_ip` and listen port is fixed to `51820`.
- Default admin WireGuard addressing is `10.80.0.1/24` (router) and `10.80.0.2/32` (peer).
- `routeros.admin_vpn.config_output_path` must stay under `generated/` and must be repository-relative.
- Do not source filesystem paths from environment variables.

Networking policy note:

- `networking.internet_enabled_vlans` is the authoritative VLAN allow-list for internet egress.

Endpoint catalog note:

- Routes are declared in `endpoints.yaml`.
- `endpoint_edges` define VM Traefik edges where client traffic enters.
- `endpoint_backends` define VM backends, VIP backends, or Traefik internal services.
- `endpoints.<service>.routes.<route>` keeps stable refs like `nexus.apt` and `traefik.dashboard`.
- Edge `access_zone` (`internal` or `dmz`) drives proxy-access type checks and public DNS target selection.
- Public FQDNs resolve to the edge VM IP.
- VM local FQDNs resolve to the backend VM IP; VIP local FQDNs resolve to the derived VIP.
- Kubernetes ingress is modeled as a VIP backend behind a VM Traefik edge, not as a public endpoint gateway.
- Render emits `services`, `traefik_routes`, and `all_services` for the route catalog.
- Render injects `allowed_source_cidrs` only when an endpoint requires source filtering.
- Render also generates `dns_records` and `bind9_zones` for Bind9.
- Render generates policy debug/contract vars:
  - `proxy_access_effective_vm_profile`
  - `proxy_access_endpoint_source_cidrs`
- Bind9 zones come from `DNS_ZONES` env (through `config/app.yaml` `dns.zones`) and are passed via generated vars/playbook.

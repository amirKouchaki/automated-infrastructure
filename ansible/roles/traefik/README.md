# Role - traefik

## Responsibilities

- Deploy Traefik via Docker Compose v2 on reverse proxy hosts.
- Generate dynamic route files for Traefik from endpoint rows.
- Write dynamic config under `/opt/traefik/_data/dynamic`.
- Keep role behavior generic and avoid app-specific presets.

## Does NOT Manage

- Application runtime config inside upstream services (Nexus/Nextcloud/etc.).
- DNS source-of-truth (still generated from `config/vms.yaml` and consumed by Bind9 role).
- Cloud DNS provider records.
- Role-specific hardcoded app modes.

## Inputs

- `services` list passed from play/group vars (endpoint rows)
- Optional `traefik_routes` list to override what this role consumes
- ACME DNS challenge inputs:
  - `traefik_acme_dns_challenge_provider` (default `arvancloud`)
  - `traefik_acme_dns_challenge_resolvers` (resolver list used for ACME DNS lookups)
  - `traefik_acme_renew_before_days` (default `60`; rendered as `certificatesDuration = days * 72` hours)
  - `traefik_arvancloud_api_key` (rendered to compose `.env` as `ARVANCLOUD_API_KEY`)
  - `traefik_arvancloud_email` (used as ACME account email and exported in `.env`)
- Traefik v3 entrypoint safety toggles:
  - `traefik_entrypoint_sanitize_path` (default `false`)
  - `traefik_entrypoint_encode_query_semicolons` (default `false`)
  - `traefik_entrypoint_encoded_characters.*` (all default `false`, rendered under `entryPoints.<name>.http.encodedCharacters`)
- Optional Traefik overrides via `services[].params.traefik` and/or `services[].endpoints[].params.traefik`:
  - `entry_points` (or `entrypoints`): list/string
  - `tls`: bool
  - `cert_resolver`: string
  - `service`: override Traefik router service reference (for example `api@internal`)
  - `service_url`: full backend URL override
  - `add_prefix`: optional URL path prefix injected before forwarding (for example `/repository/apt-arvan-proxy`)
- Optional policy field injected by render pipeline:
  - `allowed_source_cidrs`: list of source CIDRs allowed to use this public route.

Parameter merge behavior:
- Service-level `services[].params` is used as base.
- Endpoint-level `services[].endpoints[].params` overrides service-level values for that endpoint.

Default router name format:
- `service_name-endpoint_name` (unless `route_name` is provided)

Default backend URL when `service_url` is not set:
- `http://{{ local_fqdn }}:{{ target_port }}`
- Falls back to `vm_ip` only if `local_fqdn` is missing.
- `local_fqdn` is backend-only; it is not used for route host matching by default.
- If `params.traefik.service` is set (for example `api@internal`), no loadBalancer backend block is rendered.
- If `params.traefik.add_prefix` is set, Traefik renders an `addPrefix` middleware and attaches it to that route.
- If `allowed_source_cidrs` is non-empty, Traefik renders an `ipAllowList` middleware and attaches it to that route.

Default router entryPoints when not set:
- `['web']`

TLS block generation:
- `tls` is rendered when `params.traefik.tls` is true or when `cert_resolver` is provided.
- `tls.certResolver` is rendered only when `params.traefik.cert_resolver` is provided.

## Dynamic File Strategy

- Role renders one file per endpoint row.
- File naming:
  - `<service>-<endpoint>.yml`
- Endpoint-level values stay isolated to that endpoint file.
- A route file is rendered only when endpoint is enabled and `public_fqdn` exists.
- If endpoint is disabled or has no public route domain, no route file is rendered.
- If `public_target_vm` exists in generated endpoint data, route file is rendered only on that target host.

## Outputs

- `/opt/traefik/docker-compose.yml`
- `/opt/traefik/_data/configs/traefik-static.yml`
- `/opt/traefik/_data/dynamic/*.yml` (one file per endpoint)
- Running Traefik compose project

## Example Mapping

Input `services`:

```yaml
services:
  - vm_name: registry
    service_name: nexus
    endpoint_name: ui
    target_port: 8081
    local_fqdn: registry.homelab.arpa
    public_fqdn: registry.mumla.ir
    service_type: internal
    params:
      traefik:
        entry_points: [websecure]
        cert_resolver: arvan

  - vm_name: media-host
    service_name: minio
    endpoint_name: api
    target_port: 9000
    local_fqdn: minio.homelab.arpa
    public_fqdn: s3.mumla.ir
    service_type: dmz

  - vm_name: media-host
    service_name: minio
    endpoint_name: console
    target_port: 9001
    local_fqdn: minio-console.homelab.arpa
    public_fqdn: console-s3.mumla.ir
    service_type: dmz
    params:
      traefik:
        service_url: http://minio-console.homelab.arpa:9001
```

Generated file: `nexus-ui.yml`

```yaml
http:
  routers:
    nexus-ui:
      rule: "Host(`registry.mumla.ir`)"
      entryPoints:
        - "websecure"
      service: "nexus-ui"
      tls:
        certResolver: "arvan"

  services:
    nexus-ui:
      loadBalancer:
        servers:
          - url: "http://registry.homelab.arpa:8081"
```

Generated file: `minio-api.yml`

```yaml
http:
  routers:
    minio-api:
      rule: "Host(`s3.mumla.ir`)"
      entryPoints:
        - "web"
      service: "minio-api"

  services:
    minio-api:
      loadBalancer:
        servers:
          - url: "http://minio.homelab.arpa:9000"
```

Generated file: `minio-console.yml`

```yaml
http:
  routers:
    minio-console:
      rule: "Host(`console-s3.mumla.ir`)"
      entryPoints:
        - "web"
      service: "minio-console"

  services:
    minio-console:
      loadBalancer:
        servers:
          - url: "http://minio-console.homelab.arpa:9001"
```

### Internal/VPN Traefik Dashboard (Recommended Pattern)

Keep dashboard on internal scope (or VPN-only access) and route directly to Traefik internal service:

```yaml
services:
  - name: traefik
    enabled: true
    type: internal
    endpoints:
      - name: dashboard
        public_fqdn: traefik.mumla.ir
        params:
          traefik:
            entry_points: [websecure]
            tls: true
            cert_resolver: letsencrypt
            service: api@internal
```

Generated file (`traefik-dashboard.yml`):

```yaml
http:
  routers:
    traefik-dashboard:
      rule: "Host(`traefik.mumla.ir`)"
      entryPoints:
        - "websecure"
      service: "api@internal"
      tls:
        certResolver: "letsencrypt"
```

Notes:
- No `local_fqdn` / `target_port` needed for this pattern.
- No local DNS record is created for endpoints that only use internal service routing.
- Exposure is controlled by endpoint type + access policy (`internal` is recommended for admin surfaces).

## Idempotency Notes

- Templates and file writes are deterministic.
- Compose deployment converges on reruns.
- Static config changes notify a handler that restarts the Traefik container.
- Generated routes are derived from `services` + role variables.
- Existing dynamic files are not pruned by this role; only current endpoint files are applied/updated.
- Role does not enforce validation guards; it applies provided configuration as-is.

## Related Components

- `ansible/playbooks/03-reverse-proxies.yml`
- `docs/05-dns-design.md`
- `docs/08-conventions.md`
- `generated/ansible/group_vars_all.yml`

## Secrets Required

- None by default.
- If ACME is enabled, both `traefik_arvancloud_api_key` and `traefik_arvancloud_email` are required.

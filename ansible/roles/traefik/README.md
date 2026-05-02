# Role - traefik

## Responsibilities

- Deploy Traefik via Docker Compose v2 on reverse proxy hosts.
- Generate dynamic route files for Traefik from route rows passed by the caller.
- Write dynamic config under the role base path.
- Keep role behavior generic and avoid app-specific presets.

## Does NOT Manage

- Application runtime config inside upstream services (Nexus/Nextcloud/etc.).
- DNS records.
- Cloud DNS provider records.
- Role-specific hardcoded app modes.

## Inputs

- `traefik_routes` list passed by the playbook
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
- Optional Traefik overrides via `traefik_routes[].params.traefik`:
  - `entry_points` (or `entrypoints`): list/string
  - `tls`: bool
  - `cert_resolver`: string
  - `service`: override Traefik router service reference (for example `api@internal`)
  - `service_url`: full backend URL override
  - `add_prefix`: optional URL path prefix injected before forwarding (for example `/repository/apt-arvan-proxy`)
- Optional policy field:
  - `allowed_source_cidrs`: list of source CIDRs allowed to use this public route.

Default router name format:
- `service_name-endpoint_name` (unless `route_name` is provided)

Default backend URL when `service_url` is not set:
- `http://{{ local_fqdn }}:{{ target_port }}`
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

- Role renders one file per route row.
- File naming:
  - `<service>-<endpoint>.yml`
- Route-level values stay isolated to that route file.
- A route file is rendered only when a route is enabled and `public_fqdn` exists.
- If a route is disabled or has no public route domain, no route file is rendered.

## Outputs

- `<traefik_base_path>/docker-compose.yml`
- `<traefik_base_path>/_data/configs/traefik-static.yml`
- `<traefik_base_path>/_data/dynamic/*.yml` (one file per route)
- Running Traefik compose project

## Example Routes

Input `traefik_routes`:

```yaml
traefik_routes:
  - service_name: nexus
    endpoint_name: ui
    target_port: 8081
    local_fqdn: registry.internal.example
    public_fqdn: registry.example.com
    params:
      traefik:
        entry_points: [websecure]
        cert_resolver: arvan

  - service_name: minio
    endpoint_name: api
    target_port: 9000
    local_fqdn: minio.internal.example
    public_fqdn: s3.example.com

  - service_name: minio
    endpoint_name: console
    target_port: 9001
    local_fqdn: minio-console.internal.example
    public_fqdn: console-s3.example.com
    params:
      traefik:
        service_url: http://minio-console.internal.example:9001
```

Generated file: `nexus-ui.yml`

```yaml
http:
  routers:
    nexus-ui:
      rule: "Host(`registry.example.com`)"
      entryPoints:
        - "websecure"
      service: "nexus-ui"
      tls:
        certResolver: "arvan"

  services:
    nexus-ui:
      loadBalancer:
        servers:
          - url: "http://registry.internal.example:8081"
```

Generated file: `minio-api.yml`

```yaml
http:
  routers:
    minio-api:
      rule: "Host(`s3.example.com`)"
      entryPoints:
        - "web"
      service: "minio-api"

  services:
    minio-api:
      loadBalancer:
        servers:
          - url: "http://minio.internal.example:9000"
```

Generated file: `minio-console.yml`

```yaml
http:
  routers:
    minio-console:
      rule: "Host(`console-s3.example.com`)"
      entryPoints:
        - "web"
      service: "minio-console"

  services:
    minio-console:
      loadBalancer:
        servers:
          - url: "http://minio-console.internal.example:9001"
```

### Internal/VPN Traefik Dashboard (Recommended Pattern)

Keep dashboard on internal scope (or VPN-only access) and route directly to Traefik internal service:

```yaml
traefik_routes:
  - service_name: traefik
    enabled: true
    endpoint_name: dashboard
    public_fqdn: traefik.example.com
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
      rule: "Host(`traefik.example.com`)"
      entryPoints:
        - "websecure"
      service: "api@internal"
      tls:
        certResolver: "letsencrypt"
```

Notes:
- No `local_fqdn` / `target_port` needed for this pattern.
- No backend URL is required for routes that use internal service routing.
- Exposure should be controlled by the caller's route selection and access policy.

## Idempotency Notes

- Templates and file writes are deterministic.
- Compose deployment converges on reruns.
- Static config changes notify a handler that restarts the Traefik container.
- Routes are derived from `traefik_routes` + role variables.
- Existing dynamic files are not pruned by this role; only current endpoint files are applied/updated.
- Role does not enforce validation guards; it applies provided configuration as-is.

## Related Components

- `ansible/playbooks/03-reverse-proxies.yml`

## Secrets Required

- None by default.
- If ACME is enabled, both `traefik_arvancloud_api_key` and `traefik_arvancloud_email` are required.

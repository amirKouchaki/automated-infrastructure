# Role - reverse_proxy

## Responsibilities

- Define a dedicated role boundary for Traefik-based reverse proxy deployment.

## Does NOT Manage

- Traefik internals, routing rules, certificates, middleware, or service mappings at baseline.

## Inputs

- `reverse_proxy_enabled`
- User-provided existing Traefik role/templates

## Outputs

- Scaffold marker only in baseline

## Idempotency Notes

- Current scaffold is a no-op unless explicitly enabled, where it fails fast intentionally.

## Related Components

- `ansible/playbooks/03-reverse-proxies.yml`
- `docs/05-dns-design.md`

## Secrets Required

- To be confirmed when Traefik implementation is provided.

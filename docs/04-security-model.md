# 04 - Security Model

## Secrets

- Terraform credentials are supplied via environment variables (`.env` or shell env).
- `ansible/vault/*.txt` is reserved for Ansible role/application secrets only.
- WireGuard admin key material is supplied via `.env` variables and is not committed.
- Secrets are never committed as plain text.

## Access

- Admin VPN (WireGuard) is expected to provide full reachability.
- Router firewall enforces segment-aware egress and default deny for unmatched forward traffic.
- Non-Iran TCP policy-routing uses dedicated `external-vpn` table and explicit mangle exclusions to prevent unintended marking.
- Admin VPN traffic is explicitly excluded from external-vpn policy-routing marks.
- Inter-VLAN allow matrix remains explicit and user-approved (not inferred).

## Least-Assumption Principle

Business-specific policy details (firewall matrix, DNS records, Traefik internals, Nexus model) require explicit user confirmation before implementation.

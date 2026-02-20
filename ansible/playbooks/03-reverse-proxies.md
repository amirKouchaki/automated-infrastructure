# Playbook 03 - Reverse Proxies

## Target Groups

- `reverse_proxy`

## Roles Invoked

- `reverse_proxy`

## Variables Required

- `reverse_proxy_enabled`
- User-provided Traefik role specifics/templates

## What It Changes

- Baseline scaffold only (no proxy deployment by default)

## What It Does Not Change

- Traefik routing rules, TLS, middleware, and service mapping

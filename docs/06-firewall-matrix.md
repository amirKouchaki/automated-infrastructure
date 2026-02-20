# 06 - Firewall Matrix

## Baseline Implemented Policy (Router Bootstrap)

- Accept established/related traffic
- Drop invalid traffic
- Allow VLAN-to-WAN forwarding for bootstrap internet access
- Default drop forward chain

## Deferred Matrix

Final inter-VLAN allow/deny matrix is intentionally deferred and must be user-approved before implementation.

## TODO (User Input Required)

- Exact source VLAN -> destination VLAN/service allow-list
- Any exceptions for management, observability, backup, and service discovery

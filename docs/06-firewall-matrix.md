# 06 - Firewall Matrix

## Baseline Implemented Policy (Router Bootstrap)

- Accept established/related traffic
- Drop invalid traffic
- Allow internet egress only from `internet_enabled_vlans`
- Allow all managed VLAN segments to communicate with each other
- Allow WireGuard handshake on WAN for admin VPN
- Allow admin-vpn ingress for router management
- Optional admin-vpn managed-network forwarding (`routeros.admin_vpn.forward_allow_any`)
- Default drop forward chain for anything outside the broad managed-VLAN, VPN, and egress allows
- RouterOS rule comments are descriptive text without numeric/prefix tags.

## Policy Routing Baseline

- L2TP client `external-vpn` is configured without replacing main default route.
- Routing table `external-vpn` is used only for marked traffic.
- Mangle exclusions run before mark:
  - admin-vpn source subnet
  - private address space
  - managed VLAN subnets
  - Iran CIDR list
- Private/managed/Iran exclusions are constrained to packets entering from `internet-enabled-segments` interfaces.
- All non-Iran, non-private destination traffic from `internet-enabled-segments` is marked for `external-vpn` routing.
- NAT is split by egress path:
  - WAN NAT only for `internet-enabled-segments`
  - `external-vpn` NAT for approved segment egress using that interface

## Deferred Matrix

Restrictive inter-VLAN policy is intentionally deferred.

## TODO (User Input Required)

- Later block broad inter-VLAN traffic by default.
- Replace it with explicit source VLAN -> destination server/service allow rules.
- Include required exceptions for DNS, reverse proxy backends, GitLab SSH, management, observability, backup, and service discovery.

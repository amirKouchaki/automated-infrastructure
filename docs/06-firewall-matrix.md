# 06 - Firewall Matrix

## Baseline Implemented Policy (Router Bootstrap)

- Accept established/related traffic
- Drop invalid traffic
- Allow internet egress only from `internet_enabled_vlans`
- Allow inter-VLAN traffic only when explicitly present in `inter_vlan_allow_matrix`
- Allow non-`infra` VLANs to reach bind9 on TCP/UDP 53
- Allow only policy-approved source CIDRs to reach internal ingress on TCP 443
- Allow internal ingress to infra Nexus backend ports derived from enabled Nexus service endpoints (for example `8081`, `5001`)
- Allow WireGuard handshake on WAN for admin VPN
- Allow admin-vpn ingress for router management
- Optional admin-vpn managed-network forwarding (`routeros.admin_vpn.forward_allow_any`)
- Default drop forward chain (enforces deny-by-default for non-allowed inter-VLAN and egress flows)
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

Final inter-VLAN allow/deny matrix is intentionally deferred and must be user-approved before implementation.

## TODO (User Input Required)

- Exact source VLAN -> destination VLAN/service allow-list
- Inter-VLAN matrix entries should use VLAN names (for example `src_vlan_name: internal-ingress`)
- Any exceptions for management, observability, backup, and service discovery

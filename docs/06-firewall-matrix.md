# 06 - Firewall Matrix

## Baseline Implemented Policy (Router Bootstrap)

- Accept established/related traffic
- Drop invalid traffic
- Allow internet egress only from `internet_enabled_vlans`
- Deny WAN egress from non-approved managed VLAN segments
- Deny `external-vpn` egress from non-approved managed VLAN segments
- Allow WireGuard handshake on WAN for admin VPN
- Allow admin-vpn ingress for router management and managed-network forwarding
- Default drop forward chain
- RouterOS rule comments are descriptive text without numeric/prefix tags.

## Policy Routing Baseline

- L2TP client `external-vpn` is configured without replacing main default route.
- Routing table `external-vpn` is used only for marked traffic.
- Mangle exclusions run before mark:
  - admin-vpn source subnet
  - private address space
  - managed VLAN subnets
  - Iran CIDR list
- Iran CIDR apply size can be temporarily reduced with `routeros.external_vpn.iran_cidrs_apply_limit` for faster tests; set it back to `0` to restore full list behavior.
- TCP destination ports in `http_destination_ports` are marked for `external-vpn` routing.
- If `http_destination_ports` is empty, all TCP destination ports are marked.
- NAT is split by egress path:
  - WAN NAT only for `internet-enabled-segments`
  - `external-vpn` NAT for approved segment egress using that interface

## Deferred Matrix

Final inter-VLAN allow/deny matrix is intentionally deferred and must be user-approved before implementation.

## TODO (User Input Required)

- Exact source VLAN -> destination VLAN/service allow-list
- Inter-VLAN matrix entries should use VLAN names (for example `src_vlan_name: internal-ingress`)
- Any exceptions for management, observability, backup, and service discovery

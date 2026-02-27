# Terraform Phase 02 - Router Config

## Responsibilities

- Configure RouterOS interface names (WAN/LAN).
- Build LAN bridge and attach LAN interface.
- Enable bridge VLAN filtering and enforce tagged-only ingress on LAN trunk.
- Create VLAN interfaces (named exactly by VLAN name, e.g. `internal-ingress`) and assign gateway IPs.
- Apply static WAN IP baseline.
- Enforce internet egress only for configured `internet_enabled_vlans`.
- Keep `forward` chain deny-by-default with explicit allow rules only (including optional inter-VLAN allow-list).
- Allow all non-`infra` VLANs to reach bind9 over TCP/UDP 53.
- Allow only policy-approved source CIDRs to reach internal ingress over TCP 443.
- Allow `internal-ingress` VLAN to reach Nexus backend ports in `infra` derived from enabled Nexus service endpoints (for example `8081`, `5001`).
- Create L2TP client `external-vpn` for policy-routed traffic.
- Create admin WireGuard interface + peer for full internal admin access.
- Load Iran CIDRs into RouterOS address lists and exclude them from VPN policy routing.
- Exclude admin WireGuard source subnet from external-vpn policy routing.
- Policy-route non-Iran, non-private destination traffic from internet-enabled VLANs through `external-vpn` (protocol-agnostic).
- Render deterministic admin WireGuard client profile from Terraform template output.
- Apply deterministic NAT + firewall ordering with descriptive, consistent rule comments.

## Does NOT Manage

- Final inter-VLAN policy matrix (only optional allow-list scaffold exists).
- Application-specific L7 policies.

## Inputs

- RouterOS host connectivity parameters
- RouterOS provider transport parameters: `routeros_scheme` and `routeros_port` (REST endpoint)
- RouterOS admin credential from environment variable `ROUTEROS_PASSWORD` (mapped to `TF_VAR_routeros_password`), optional and may be empty
- VLAN definitions generated from `config/*.yaml` + `.env`
- `internet_enabled_vlans` list (VLAN names) for egress allow policy
- L2TP external VPN parameters: `l2tp_server`, `l2tp_user`, `l2tp_password`, `l2tp_shared_secret`
- WireGuard admin VPN parameters:
  - `wireguard_admin_interface_cidr`
  - `wireguard_admin_client_cidr`
  - `wireguard_admin_server_private_key`
  - `wireguard_admin_server_public_key`
  - `wireguard_admin_client_private_key`
  - `wireguard_admin_client_public_key`
- WireGuard admin endpoint host is fixed to `routeros_host` (static WAN router IP)
- WireGuard listen port is fixed to `51820`
- WireGuard persistent keepalive is fixed to `25`
- WireGuard allowed IPs are all configured VLAN subnets
- Default admin WireGuard addressing is `10.80.0.1/24` (router) and `10.80.0.2/32` (peer)
- `bind9` VM IP is used as the WireGuard client DNS server (fixed behavior)
- `forward_allow_admin_vpn_any` toggles broad admin WireGuard forward acceptance rule
- `internal_ingress_allowed_source_cidrs` drives source allow-list for ingress TCP/443
- Iran CIDR list (`iran_cidrs`) generated from configured source file
- `http_destination_ports` remains in config for backward compatibility but is currently ignored by phase 02.
- Optional inter-VLAN allow-list matrix keyed by VLAN names (`src_vlan_name`, `dst_vlan_name`)
- Physical RouterOS NIC factory names are assumed to be `ether1` (WAN) and `ether2` (LAN)

## Outputs

- Configured RouterOS host used by provider
- WAN/LAN interface references
- VLAN interface names
- Internet-enabled VLAN policy list
- External VPN interface and routing table names
- Admin WireGuard interface name
- Admin WireGuard client profile output path

## Idempotency Notes

- Designed for convergent re-apply on stable RouterOS state.
- Firewall filter ordering is explicitly enforced through `routeros_move_items`.
- Mangle exclusions are ordered before route marking to avoid accidental packet marking.
- Private/managed/Iran mangle exclusions are scoped to `internet-enabled-segments` sources so unrelated private-destination traffic does not affect policy-routing counters.

## Related Components

- `terraform/01-router`
- `docs/06-firewall-matrix.md`

## Secrets Required

- `ROUTEROS_PASSWORD` if your RouterOS admin account has a password set; empty is allowed for initial/default setups
- `L2TP_PASSWORD` and `L2TP_SHARED_SECRET` for `external-vpn` client authentication
- `WIREGUARD_ADMIN_SERVER_PRIVATE_KEY` and `WIREGUARD_ADMIN_CLIENT_PRIVATE_KEY` for admin VPN profile generation

## Bootstrap Note

For first-time bootstrap, if static host is not yet reachable:

1. Manually discover the RouterOS DHCP IP (WinBox/MAC neighbor list).
2. Set `ROUTEROS_INITIAL_HOST_IP=<discovered-ip>` in `.env`.
3. Run phase 02 with `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true`.
4. After static WAN IP is configured, switch back to `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=false`.

WinBox note:

- WinBox reachability does not imply Terraform provider reachability.
- Terraform uses RouterOS REST over `routeros_scheme://<host>:<port>` (default `https://<host>:443`).

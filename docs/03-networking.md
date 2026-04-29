# 03 - Networking

## Proxmox Bridges

- `vmbr0`: WAN (attached to physical NIC)
- `vmbr1`: LAN (VLAN-aware, no physical NIC)

## RouterOS Facts

- Initial reachable DHCP IP is not fixed; discover it manually (for example via WinBox/MAC neighbor list) during first bootstrap.
- Static WAN IP to configure: `192.168.1.202/24`
- WAN gateway: `192.168.1.1`
- Interface names: `ether1 -> WAN`, `ether2 -> LAN`
- LAN uses bridge; VLAN interfaces are created on bridge
- Bridge VLAN filtering is enabled on `bridge-lan`.
- `bridge-lan` itself enforces tagged-only ingress (`frame-types=admit-only-vlan-tagged`, ingress filtering enabled).
- `LAN` bridge port is trunk/tagged-only (`frame-types=admit-only-vlan-tagged`, ingress filtering enabled).
- Bridge VLAN table is populated per configured VLAN with tagged members: `bridge-lan` (CPU) and `LAN` (trunk).
- RouterOS VLAN interface naming uses exact VLAN names (for example `internal-ingress`, `standalone-apps`).
- Terraform RouterOS provider uses REST transport (`ROUTEROS_PROVIDER_SCHEME` + `ROUTEROS_PROVIDER_PORT`), not WinBox protocol.

## Internet Egress Policy Topology

- Internet access is enforced by VLAN-name allow-list: `networking.internet_enabled_vlans`.
- RouterOS builds interface list `internet-enabled-segments` from that allow-list.
- L2TP client interface `external-vpn` is used for selective policy routing.
- `routeros.external_vpn.routing_enabled` controls whether traffic is actively steered to `external-vpn`; when false, the policy mangle rules, VPN egress NAT, and VPN egress forward allow remain managed but disabled in RouterOS.
- Iran destination ranges are loaded from repository-local file (`routeros.external_vpn.iran_cidrs_file`, default `terraform/02-router-config/iran_ips.txt`) into RouterOS address-list.
- Policy routing mark applies to non-Iran, non-private destinations (all protocols) when:
  - source is in internet-enabled VLAN interfaces
  - destination is not in managed VLAN subnets
  - destination is not in private address space
  - destination is not in Iran CIDR list
- Exclusion rules for private/managed/Iran destinations are scoped to `internet-enabled-segments` sources only to avoid matching unrelated private-destination transit traffic.
- Private destination exclusion uses RFC1918 ranges only (`10/8`, `172.16/12`, `192.168/16`).
- Marked traffic uses routing table `external-vpn`; other traffic follows main routing (WAN default route).
- Forward allow exceptions supporting DNS + mirror access:
  - non-`infra` VLANs -> bind9 (`TCP/UDP 53`)
  - policy-approved source CIDRs -> internal ingress (`TCP 443`)
  - internal ingress -> infra (Nexus endpoint TCP ports derived from `config/vms.yaml`, for example `8081`, `5001`)
- Source CIDRs for internal ingress are rendered from `config/proxy-access.yml` internal policy bindings.

## Admin VPN Topology

- WireGuard interface `admin-vpn` is configured on RouterOS for administrative access.
- WireGuard endpoint is router static WAN IP (`routeros.static_host_ip`) on UDP `51820`.
- Admin VPN peer is provisioned from fixed key material supplied in `.env` (no rotating keys on re-apply).
- Admin VPN client DNS is fixed to `bind9` VM IP.
- Admin VPN source subnet is explicitly excluded from external-vpn mangle marking.
- Admin VPN broad forwarding is toggleable via `routeros.admin_vpn.forward_allow_any`.

## VLAN/Subnet Model

- `k8s` tag `10` -> `192.168.10.0/24` gateway `192.168.10.1`
- `dmz` tag `20` -> `192.168.20.0/24` gateway `192.168.20.1`
- `infra` tag `30` -> `192.168.30.0/24` gateway `192.168.30.1`
- `media` tag `40` -> `192.168.40.0/24` gateway `192.168.40.1`
- `storage` tag `50` -> `192.168.50.0/24` gateway `192.168.50.1`
- `standalone-apps` tag `60` -> `192.168.60.0/24` gateway `192.168.60.1`
- `internal-ingress` tag `70` -> `192.168.70.0/24` gateway `192.168.70.1`

## Allocation Rules

- VM addresses are static only.
- If computed from octet, VM IP = `192.168.<tag>.<ip_last_octet>`.
- `.1` is reserved for VLAN gateway.

## Policy Routing Test Procedure

1. Apply router config:
   - `make router-config`
2. Reset mangle counters on RouterOS:
   - `/ip firewall mangle reset-counters-all`
3. From a VM in an internet-enabled VLAN, run:
   - `ping -4 -c 3 1.1.1.1`
   - `curl -4 --connect-timeout 10 https://ifconfig.me`
4. Check mangle counters on RouterOS:
   - `Exclude Iran destinations from external-vpn policy` should increase only for Iran-destination traffic.
   - `Exclude private destinations from external-vpn policy` should increase for RFC1918 destinations only.
   - `Mark non-Iran egress for routing via external-vpn` should increase for non-Iran public destinations.
5. Validate VPN egress path:
   - `/ip firewall nat print stats where comment~\"external-vpn\"`
   - `Masquerade approved segment egress out external-vpn` should increment for marked non-Iran traffic.

Notes:
- Use `-4` during tests; this policy is IPv4 (`/ip firewall mangle`).
- If `curl https://netflix.com` still appears unmarked, verify DNS result family from VM:
  - `getent ahostsv4 netflix.com`

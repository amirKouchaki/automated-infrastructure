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
- RouterOS VLAN interface naming uses exact VLAN names (for example `internal-ingress`, `standalone-apps`).
- Terraform RouterOS provider uses REST transport (`ROUTEROS_PROVIDER_SCHEME` + `ROUTEROS_PROVIDER_PORT`), not WinBox protocol.

## Internet Egress Policy Topology

- Internet access is enforced by VLAN-name allow-list: `networking.internet_enabled_vlans`.
- RouterOS builds interface list `internet-enabled-segments` from that allow-list.
- L2TP client interface `external-vpn` is used for selective policy routing.
- Iran destination ranges are loaded from repository-local file (`routeros.external_vpn.iran_cidrs_file`, default `terraform/02-router-config/iran_ips.txt`) into RouterOS address-list.
- Test acceleration is controlled in config via `routeros.external_vpn.iran_cidrs_apply_limit`:
  - `0` means full file (default/steady-state)
  - `N > 0` applies only first `N` normalized CIDRs for faster test iterations
- Policy routing mark applies to configured TCP destination ports (`http_destination_ports`; empty by default, meaning all TCP ports) when:
  - source is in internet-enabled VLAN interfaces
  - destination is not in managed VLAN subnets
  - destination is not in private address space
  - destination is not in Iran CIDR list
- If `http_destination_ports` is empty, all TCP destination ports are marked.
- Marked traffic uses routing table `external-vpn`; other traffic follows main routing (WAN default route).

## Admin VPN Topology

- WireGuard interface `admin-vpn` is configured on RouterOS for administrative access.
- WireGuard endpoint is router static WAN IP (`routeros.static_host_ip`) on UDP `51820`.
- Admin VPN peer is provisioned from fixed key material supplied in `.env` (no rotating keys on re-apply).
- Admin VPN client DNS is fixed to `bind9` VM IP.
- Admin VPN source subnet is explicitly excluded from external-vpn mangle marking.
- Admin VPN forwarding is allowed to managed internal networks for full reachability.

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

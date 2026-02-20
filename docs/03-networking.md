# 03 - Networking

## Proxmox Bridges

- `vmbr0`: WAN (attached to physical NIC)
- `vmbr1`: LAN (VLAN-aware, no physical NIC)

## RouterOS Facts

- Initial reachable DHCP IP for first access: `192.168.1.9`
- Static WAN IP to configure: `192.168.1.202/24`
- WAN gateway: `192.168.1.1`
- Interface names: `ether1 -> WAN`, `ether2 -> LAN`
- LAN uses bridge; VLAN interfaces are created on bridge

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

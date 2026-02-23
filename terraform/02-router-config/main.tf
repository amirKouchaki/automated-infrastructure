resource "routeros_interface_ethernet" "wan" {
  # RouterOS provider identifies physical NICs by immutable factory/default names.
  factory_name = "ether1"
  name         = var.wan_interface_name
}

resource "routeros_interface_ethernet" "lan" {
  factory_name = "ether2"
  name         = var.lan_interface_name
}

resource "routeros_interface_bridge" "lan" {
  name              = var.lan_bridge_name
  vlan_filtering    = true
  ingress_filtering = true
  frame_types       = "admit-only-vlan-tagged"
}

resource "routeros_interface_bridge_port" "lan_port" {
  bridge            = routeros_interface_bridge.lan.name
  interface         = routeros_interface_ethernet.lan.name
  ingress_filtering = true
  frame_types       = "admit-only-vlan-tagged"
}

resource "routeros_interface_vlan" "vlans" {
  for_each = var.vlan_definitions

  # Use human-readable segment names directly (for example: "internal-ingress").
  name      = each.value.interface_name
  interface = routeros_interface_bridge.lan.name
  vlan_id   = each.value.tag
}

# Register VLAN membership on LAN trunk and bridge CPU port.
# Tagged traffic is expected from Proxmox (vmbr1 VLAN-aware trunk).
resource "routeros_interface_bridge_vlan" "managed_vlans" {
  for_each = var.vlan_definitions

  bridge   = routeros_interface_bridge.lan.name
  vlan_ids = [tostring(each.value.tag)]
  tagged = [
    routeros_interface_bridge.lan.name,
    routeros_interface_ethernet.lan.name,
  ]
}

resource "routeros_interface_list" "internet_enabled_segments" {
  name    = "internet-enabled-segments"
  comment = "VLAN segments explicitly allowed to access internet egress"
}

resource "routeros_interface_list" "non_infra_segments" {
  name    = "non-infra-segments"
  comment = "All managed VLAN segments except infra"
}

resource "routeros_interface_list_member" "non_infra_segments" {
  for_each = setsubtract(
    toset(keys(var.vlan_definitions)),
    toset(["infra"]),
  )

  interface = routeros_interface_vlan.vlans[each.value].name
  list      = routeros_interface_list.non_infra_segments.name
}

resource "routeros_interface_list" "non_infra_non_ingress_segments" {
  name    = "non-infra-non-ingress-segments"
  comment = "All managed VLAN segments except infra and internal-ingress"
}

resource "routeros_interface_list_member" "non_infra_non_ingress_segments" {
  for_each = setsubtract(
    toset(keys(var.vlan_definitions)),
    toset(["infra", "internal-ingress"]),
  )

  interface = routeros_interface_vlan.vlans[each.value].name
  list      = routeros_interface_list.non_infra_non_ingress_segments.name
}

resource "routeros_interface_list_member" "internet_enabled_segments" {
  for_each  = toset(var.internet_enabled_vlans)
  interface = routeros_interface_vlan.vlans[each.value].name
  list      = routeros_interface_list.internet_enabled_segments.name
}

resource "routeros_ip_address" "vlan_gateways" {
  for_each = var.vlan_definitions

  address   = each.value.gateway_cidr
  interface = routeros_interface_vlan.vlans[each.key].name
  comment   = "Gateway for ${each.value.name}"
}

resource "routeros_ip_address" "wan_static" {
  address   = var.wan_static_cidr
  interface = routeros_interface_ethernet.wan.name
  comment   = "Static WAN IP for Terraform provider stability"
}

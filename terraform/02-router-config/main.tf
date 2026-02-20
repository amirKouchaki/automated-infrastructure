resource "routeros_interface_ethernet" "wan" {
  numbers = "0"
  name    = var.wan_interface_name
}

resource "routeros_interface_ethernet" "lan" {
  numbers = "1"
  name    = var.lan_interface_name
}

resource "routeros_interface_bridge" "lan" {
  name = var.lan_bridge_name
}

resource "routeros_interface_bridge_port" "lan_port" {
  bridge    = routeros_interface_bridge.lan.name
  interface = routeros_interface_ethernet.lan.name
}

resource "routeros_interface_vlan" "vlans" {
  for_each = var.vlan_definitions

  name      = each.value.interface_name
  interface = routeros_interface_bridge.lan.name
  vlan_id   = each.value.tag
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

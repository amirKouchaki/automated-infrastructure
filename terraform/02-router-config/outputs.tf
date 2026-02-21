output "configured_routeros_host" {
  value = local.routeros_host
}

output "configured_routeros_hosturl" {
  value = local.routeros_hosturl
}

output "wan_interface" {
  value = routeros_interface_ethernet.wan.name
}

output "lan_bridge" {
  value = routeros_interface_bridge.lan.name
}

output "configured_vlan_interfaces" {
  value = {
    for key, vlan in routeros_interface_vlan.vlans :
    key => vlan.name
  }
}

output "internet_enabled_vlans" {
  value = var.internet_enabled_vlans
}

output "external_vpn_interface" {
  value = routeros_interface_l2tp_client.external_vpn.name
}

output "vpn_routing_table" {
  value = routeros_routing_table.external_vpn.name
}

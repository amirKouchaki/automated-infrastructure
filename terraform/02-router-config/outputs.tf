output "configured_routeros_host" {
  value = local.routeros_host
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

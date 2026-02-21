locals {
  wireguard_admin_client_config = templatefile("${path.module}/templates/admin-vpn.conf.tftpl", {
    client_private_key           = var.wireguard_admin_client_private_key
    client_cidr                  = var.wireguard_admin_client_cidr
    dns_server                   = var.wireguard_admin_dns_server
    server_public_key            = var.wireguard_admin_server_public_key
    endpoint_host                = var.routeros_host
    listen_port                  = local.wireguard_admin_listen_port
    allowed_ips                  = var.wireguard_admin_client_allowed_ips
    persistent_keepalive_seconds = local.wireguard_admin_persistent_keepalive
  })
}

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

output "wireguard_admin_interface" {
  value = routeros_interface_wireguard.admin_vpn.name
}

output "wireguard_admin_client_config_path" {
  value = var.wireguard_admin_config_output_path
}

output "wireguard_admin_client_config" {
  value     = local.wireguard_admin_client_config
  sensitive = true
}

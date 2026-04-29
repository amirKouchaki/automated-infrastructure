resource "routeros_interface_l2tp_client" "external_vpn" {
  name                   = var.external_vpn_interface_name
  connect_to             = var.l2tp_server
  user                   = var.l2tp_user
  password               = var.l2tp_password
  use_ipsec              = true
  ipsec_secret           = var.l2tp_shared_secret
  add_default_route      = false
  default_route_distance = 1
  disabled               = false
}

resource "routeros_firewall_addr_list" "iran_cidrs" {
  for_each = toset(var.iran_cidrs)

  list    = local.iran_address_list_name
  address = each.value
}

resource "routeros_firewall_addr_list" "managed_vlan_subnets" {
  for_each = var.vlan_definitions

  list    = local.managed_vlan_subnets_list_name
  address = each.value.subnet
}

resource "routeros_firewall_addr_list" "private_address_space" {
  for_each = toset(local.private_address_ranges)

  list    = local.private_address_space_list_name
  address = each.value
}

resource "routeros_firewall_addr_list" "admin_vpn_subnet" {
  list    = local.admin_vpn_subnet_list_name
  address = var.wireguard_admin_interface_subnet
}

# Exclude admin-vpn sourced traffic from VPN marking.
resource "routeros_ip_firewall_mangle" "prerouting_exclude_admin_vpn_source" {
  chain            = "prerouting"
  action           = "accept"
  src_address_list = local.admin_vpn_subnet_list_name
  place_before     = routeros_ip_firewall_mangle.prerouting_exclude_private.id
  disabled         = !local.external_vpn_routing_enabled
  comment          = "Exclude admin-vpn sourced traffic from external-vpn policy"
}

# Exclude private destinations from VPN marking.
resource "routeros_ip_firewall_mangle" "prerouting_exclude_private" {
  chain             = "prerouting"
  action            = "accept"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  dst_address_list  = local.private_address_space_list_name
  place_before      = routeros_ip_firewall_mangle.prerouting_exclude_managed_vlans.id
  disabled          = !local.external_vpn_routing_enabled
  comment           = "Exclude private destinations from external-vpn policy"
}

# Exclude managed inter-VLAN destinations from VPN marking.
resource "routeros_ip_firewall_mangle" "prerouting_exclude_managed_vlans" {
  chain             = "prerouting"
  action            = "accept"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  dst_address_list  = local.managed_vlan_subnets_list_name
  place_before      = routeros_ip_firewall_mangle.prerouting_exclude_iran.id
  disabled          = !local.external_vpn_routing_enabled
  comment           = "Exclude managed VLAN destinations from external-vpn policy"
}

# Exclude Iran destinations from VPN marking.
resource "routeros_ip_firewall_mangle" "prerouting_exclude_iran" {
  chain             = "prerouting"
  action            = "accept"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  dst_address_list  = local.iran_address_list_name
  place_before      = routeros_ip_firewall_mangle.prerouting_mark_non_iran_external_vpn.id
  disabled          = !local.external_vpn_routing_enabled
  comment           = "Exclude Iran destinations from external-vpn policy"
}

# Mark eligible non-Iran egress from internet-enabled VLAN segments for VPN routing.
resource "routeros_ip_firewall_mangle" "prerouting_mark_non_iran_external_vpn" {
  chain             = "prerouting"
  action            = "mark-routing"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  new_routing_mark  = routeros_routing_table.external_vpn.name
  passthrough       = false
  disabled          = !local.external_vpn_routing_enabled
  comment           = "Mark non-Iran egress for routing via external-vpn"

  depends_on = [
    routeros_firewall_addr_list.admin_vpn_subnet,
    routeros_firewall_addr_list.iran_cidrs,
    routeros_firewall_addr_list.managed_vlan_subnets,
    routeros_firewall_addr_list.private_address_space,
  ]
}

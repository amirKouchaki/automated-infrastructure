# NAT only the approved internet-enabled VLAN segments out WAN.
resource "routeros_ip_firewall_nat" "masquerade_wan_enabled_segments" {
  chain             = "srcnat"
  action            = "masquerade"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  out_interface     = routeros_interface_ethernet.wan.name
  comment           = "Masquerade approved segment egress out WAN"
}

# NAT approved segment traffic that policy-routes out the external L2TP VPN interface.
resource "routeros_ip_firewall_nat" "masquerade_external_vpn_egress" {
  chain             = "srcnat"
  action            = "masquerade"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  out_interface     = routeros_interface_l2tp_client.external_vpn.name
  comment           = "Masquerade approved segment egress out external-vpn"
}

# Keep active sessions stable across both WAN and VPN egress paths.
resource "routeros_ip_firewall_filter" "forward_established_related" {
  chain            = "forward"
  action           = "accept"
  connection_state = "established,related"
  comment          = "Accept established/related forward traffic (WAN/external-vpn/admin-vpn)"
}

# Drop malformed packets early for cleaner and safer forwarding behavior.
resource "routeros_ip_firewall_filter" "forward_drop_invalid" {
  chain            = "forward"
  action           = "drop"
  connection_state = "invalid"
  comment          = "Drop invalid forward traffic"
}

# Allow WireGuard handshake on WAN.
resource "routeros_ip_firewall_filter" "input_allow_admin_vpn_handshake" {
  chain        = "input"
  action       = "accept"
  protocol     = "udp"
  dst_port     = tostring(local.wireguard_admin_listen_port)
  in_interface = routeros_interface_ethernet.wan.name
  comment      = "Allow admin-vpn WireGuard handshake on WAN"
}

# Allow router management traffic arriving from admin-vpn clients.
resource "routeros_ip_firewall_filter" "input_allow_admin_vpn_router_access" {
  chain        = "input"
  action       = "accept"
  in_interface = routeros_interface_wireguard.admin_vpn.name
  comment      = "Allow admin-vpn access to router services"
}

# Allow full admin-vpn reachability across managed segments.
resource "routeros_ip_firewall_filter" "forward_allow_admin_vpn_any" {
  chain        = "forward"
  action       = "accept"
  in_interface = routeros_interface_wireguard.admin_vpn.name
  comment      = "Allow admin-vpn reachability to managed networks"
}

# User-approved segment-to-segment exceptions only.
resource "routeros_ip_firewall_filter" "forward_inter_vlan_allowlist" {
  for_each = {
    for rule in var.inter_vlan_allow_matrix :
    "${rule.src_vlan_name}-${rule.dst_vlan_name}" => rule
  }

  chain         = "forward"
  action        = "accept"
  in_interface  = var.vlan_definitions[each.value.src_vlan_name].interface_name
  out_interface = var.vlan_definitions[each.value.dst_vlan_name].interface_name
  comment       = "Allow user-approved segment flow (${each.value.comment})"
}

# Allow internet-enabled VLAN segments to use direct WAN egress.
resource "routeros_ip_firewall_filter" "forward_enabled_segments_to_wan" {
  chain             = "forward"
  action            = "accept"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  out_interface     = routeros_interface_ethernet.wan.name
  comment           = "Allow approved segment egress to WAN"
}

# Allow internet-enabled VLAN segments to use external-vpn egress.
resource "routeros_ip_firewall_filter" "forward_enabled_segments_to_external_vpn" {
  chain             = "forward"
  action            = "accept"
  in_interface_list = routeros_interface_list.internet_enabled_segments.name
  out_interface     = routeros_interface_l2tp_client.external_vpn.name
  comment           = "Allow approved segment egress to external-vpn"
}

# Deny all WAN egress from managed VLAN segments that are not approved.
resource "routeros_ip_firewall_filter" "forward_deny_other_segments_to_wan" {
  chain             = "forward"
  action            = "drop"
  in_interface_list = routeros_interface_list.managed_vlan_segments.name
  out_interface     = routeros_interface_ethernet.wan.name
  comment           = "Deny WAN egress from non-approved segments"
}

# Deny all external-vpn egress from managed VLAN segments that are not approved.
resource "routeros_ip_firewall_filter" "forward_deny_other_segments_to_external_vpn" {
  chain             = "forward"
  action            = "drop"
  in_interface_list = routeros_interface_list.managed_vlan_segments.name
  out_interface     = routeros_interface_l2tp_client.external_vpn.name
  comment           = "Deny external-vpn egress from non-approved segments"
}

# Explicit default deny for all other forward traffic.
resource "routeros_ip_firewall_filter" "forward_default_drop" {
  chain   = "forward"
  action  = "drop"
  comment = "Default deny all other forward traffic"
}

resource "routeros_move_items" "forward_filter_order" {
  resource_path = "/ip/firewall/filter"
  sequence = concat(
    [
      routeros_ip_firewall_filter.forward_established_related.id,
      routeros_ip_firewall_filter.forward_drop_invalid.id,
      routeros_ip_firewall_filter.forward_allow_admin_vpn_any.id,
    ],
    [
      for key in sort(keys(routeros_ip_firewall_filter.forward_inter_vlan_allowlist)) :
      routeros_ip_firewall_filter.forward_inter_vlan_allowlist[key].id
    ],
    [
      routeros_ip_firewall_filter.forward_enabled_segments_to_wan.id,
      routeros_ip_firewall_filter.forward_enabled_segments_to_external_vpn.id,
      routeros_ip_firewall_filter.forward_deny_other_segments_to_wan.id,
      routeros_ip_firewall_filter.forward_deny_other_segments_to_external_vpn.id,
      routeros_ip_firewall_filter.forward_default_drop.id,
    ],
  )
}

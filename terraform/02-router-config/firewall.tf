locals {
  internal_ingress_allowed_sources_list_name = "internal-ingress-allowed-sources"
}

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
  disabled          = !local.external_vpn_routing_enabled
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
  count = var.forward_allow_admin_vpn_any ? 1 : 0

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
  in_interface  = routeros_interface_vlan.vlans[each.value.src_vlan_name].name
  out_interface = routeros_interface_vlan.vlans[each.value.dst_vlan_name].name
  comment       = "Allow user-approved segment flow (${each.value.comment})"
}

# Allow all non-infra segments to query bind9 over UDP/53.
resource "routeros_ip_firewall_filter" "forward_non_infra_to_bind9_udp53" {
  chain             = "forward"
  action            = "accept"
  in_interface_list = routeros_interface_list.non_infra_segments.name
  out_interface     = routeros_interface_vlan.vlans["infra"].name
  protocol          = "udp"
  dst_port          = "53"
  dst_address       = var.wireguard_admin_dns_server
  comment           = "Allow non-infra segments to bind9 DNS (UDP/53)"
}

# Allow all non-infra segments to query bind9 over TCP/53.
resource "routeros_ip_firewall_filter" "forward_non_infra_to_bind9_tcp53" {
  chain             = "forward"
  action            = "accept"
  in_interface_list = routeros_interface_list.non_infra_segments.name
  out_interface     = routeros_interface_vlan.vlans["infra"].name
  protocol          = "tcp"
  dst_port          = "53"
  dst_address       = var.wireguard_admin_dns_server
  comment           = "Allow non-infra segments to bind9 DNS (TCP/53)"
}

resource "routeros_firewall_addr_list" "internal_ingress_allowed_sources" {
  for_each = toset(var.internal_ingress_allowed_source_cidrs)

  list    = local.internal_ingress_allowed_sources_list_name
  address = each.value
}

# Allow all non-infra/non-ingress segments to reach internal ingress over HTTPS.
resource "routeros_ip_firewall_filter" "forward_non_infra_to_internal_ingress_https" {
  depends_on = [routeros_firewall_addr_list.internal_ingress_allowed_sources]

  chain             = "forward"
  action            = "accept"
  in_interface_list = routeros_interface_list.non_infra_non_ingress_segments.name
  src_address_list  = local.internal_ingress_allowed_sources_list_name
  out_interface     = routeros_interface_vlan.vlans["internal-ingress"].name
  protocol          = "tcp"
  dst_port          = "443"
  comment           = "Allow policy-approved sources to internal ingress HTTPS"
}

# Allow internal-ingress reverse proxy traffic to nexus backends in infra.
resource "routeros_ip_firewall_filter" "forward_internal_ingress_to_nexus_infra_ports" {
  for_each = toset([for port in var.nexus_infra_tcp_ports : tostring(port)])

  chain         = "forward"
  action        = "accept"
  in_interface  = routeros_interface_vlan.vlans["internal-ingress"].name
  out_interface = routeros_interface_vlan.vlans["infra"].name
  protocol      = "tcp"
  dst_port      = each.value
  comment       = "Allow internal ingress to nexus infra port ${each.value}"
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
  disabled          = !local.external_vpn_routing_enabled
  comment           = "Allow approved segment egress to external-vpn"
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
    ],
    (
      var.forward_allow_admin_vpn_any
      ? [routeros_ip_firewall_filter.forward_allow_admin_vpn_any[0].id]
      : []
    ),
    [
      for key in sort(keys(routeros_ip_firewall_filter.forward_inter_vlan_allowlist)) :
      routeros_ip_firewall_filter.forward_inter_vlan_allowlist[key].id
    ],
    [
      routeros_ip_firewall_filter.forward_non_infra_to_bind9_udp53.id
    ],
    [
      routeros_ip_firewall_filter.forward_non_infra_to_bind9_tcp53.id
    ],
    [
      routeros_ip_firewall_filter.forward_non_infra_to_internal_ingress_https.id
    ],
    [
      for key in sort(keys(routeros_ip_firewall_filter.forward_internal_ingress_to_nexus_infra_ports)) :
      routeros_ip_firewall_filter.forward_internal_ingress_to_nexus_infra_ports[key].id
    ],
    [
      routeros_ip_firewall_filter.forward_enabled_segments_to_wan.id,
      routeros_ip_firewall_filter.forward_enabled_segments_to_external_vpn.id,
      routeros_ip_firewall_filter.forward_default_drop.id,
    ],
  )
}

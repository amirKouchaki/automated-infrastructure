resource "routeros_ip_firewall_nat" "masquerade_wan" {
  chain         = "srcnat"
  action        = "masquerade"
  out_interface = routeros_interface_ethernet.wan.name
  comment       = "Bootstrap NAT VLAN to WAN"
}

resource "routeros_ip_firewall_filter" "forward_established_related" {
  chain            = "forward"
  action           = "accept"
  connection_state = "established,related"
  comment          = "Allow established/related"
}

resource "routeros_ip_firewall_filter" "forward_drop_invalid" {
  chain            = "forward"
  action           = "drop"
  connection_state = "invalid"
  comment          = "Drop invalid"
}

resource "routeros_ip_firewall_filter" "forward_lan_to_wan" {
  chain         = "forward"
  action        = "accept"
  in_interface  = routeros_interface_bridge.lan.name
  out_interface = routeros_interface_ethernet.wan.name
  comment       = "Allow LAN/VLAN to WAN for bootstrap"
}

resource "routeros_ip_firewall_filter" "forward_inter_vlan_allowlist" {
  for_each = {
    for rule in var.inter_vlan_allow_matrix :
    "${rule.src_vlan_group}-${rule.dst_vlan_group}" => rule
  }

  chain         = "forward"
  action        = "accept"
  in_interface  = var.vlan_definitions[each.value.src_vlan_group].interface_name
  out_interface = var.vlan_definitions[each.value.dst_vlan_group].interface_name
  comment       = "User approved matrix rule: ${each.value.comment}"
}

resource "routeros_ip_firewall_filter" "forward_default_drop" {
  chain   = "forward"
  action  = "drop"
  comment = "Default drop forward"
}

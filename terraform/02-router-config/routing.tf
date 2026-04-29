locals {
  iran_address_list_name          = "iran-cidrs"
  managed_vlan_subnets_list_name  = "managed-vlan-subnets"
  private_address_space_list_name = "private-address-space"
  admin_vpn_subnet_list_name      = "admin-vpn-subnet"
  external_vpn_routing_enabled    = var.external_vpn_routing_enabled

  # Prevent accidental policy-routing of local/private destinations.
  # Keep this to RFC1918 ranges only. Do not include 100.64.0.0/10 here,
  # because some public services/CDNs (including ISP-local caches) can resolve in that space.
  private_address_ranges = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
  ]
}

resource "routeros_routing_table" "external_vpn" {
  name    = var.vpn_routing_table_name
  fib     = true
  comment = "Policy routing table for non-Iran egress through external L2TP VPN"
}

resource "routeros_ip_route" "external_vpn_default" {
  dst_address   = "0.0.0.0/0"
  gateway       = routeros_interface_l2tp_client.external_vpn.name
  routing_table = routeros_routing_table.external_vpn.name
  comment       = "Default route for marked traffic via external-vpn"
}

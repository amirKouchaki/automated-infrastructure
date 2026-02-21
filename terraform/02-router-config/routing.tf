locals {
  iran_address_list_name          = "iran-cidrs"
  managed_vlan_subnets_list_name  = "managed-vlan-subnets"
  private_address_space_list_name = "private-address-space"
  admin_vpn_subnet_list_name      = "admin-vpn-subnet"
  http_destination_ports_csv      = join(",", [for port in var.http_destination_ports : tostring(port)])

  # Prevent accidental policy-routing of local/private destinations.
  private_address_ranges = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
  ]
}

resource "routeros_routing_table" "external_vpn" {
  name    = var.vpn_routing_table_name
  fib     = true
  comment = "Policy routing table for selective TCP egress through external L2TP VPN"
}

resource "routeros_ip_route" "external_vpn_default" {
  dst_address   = "0.0.0.0/0"
  gateway       = routeros_interface_l2tp_client.external_vpn.name
  routing_table = routeros_routing_table.external_vpn.name
  comment       = "Default route for marked traffic via external-vpn"
}

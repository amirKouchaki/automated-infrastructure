locals {
  wireguard_admin_listen_port          = 51820
  wireguard_admin_persistent_keepalive = 25
}

resource "routeros_interface_wireguard" "admin_vpn" {
  name        = var.wireguard_admin_interface_name
  listen_port = local.wireguard_admin_listen_port
  private_key = var.wireguard_admin_server_private_key
}

resource "routeros_ip_address" "admin_vpn_gateway" {
  address   = var.wireguard_admin_interface_cidr
  interface = routeros_interface_wireguard.admin_vpn.name
  comment   = "Gateway for admin WireGuard VPN"
}

resource "routeros_interface_wireguard_peer" "admin_client" {
  interface       = routeros_interface_wireguard.admin_vpn.name
  public_key      = var.wireguard_admin_client_public_key
  allowed_address = [var.wireguard_admin_client_cidr]
  comment         = "Admin WireGuard peer (${var.wireguard_admin_peer_name})"
}

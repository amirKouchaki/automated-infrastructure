variable "routeros_host" {
  type = string
}

variable "routeros_initial_host" {
  type     = string
  default  = null
  nullable = true
}

variable "routeros_scheme" {
  type    = string
  default = "https"
}

variable "routeros_port" {
  type    = number
  default = 443
}

variable "use_initial_host_for_bootstrap" {
  type    = bool
  default = false
}

variable "routeros_username" {
  type = string
}

variable "routeros_password" {
  type      = string
  default   = ""
  sensitive = true
}

variable "routeros_insecure" {
  type = bool
}

variable "external_vpn_interface_name" {
  type    = string
  default = "external-vpn"
}

variable "external_vpn_routing_enabled" {
  type    = bool
  default = true
}

variable "vpn_routing_table_name" {
  type    = string
  default = "external-vpn"
}

variable "l2tp_server" {
  type = string
}

variable "l2tp_user" {
  type = string
}

variable "l2tp_password" {
  type      = string
  sensitive = true
}

variable "l2tp_shared_secret" {
  type      = string
  sensitive = true
}

variable "iran_cidrs" {
  type = list(string)

  validation {
    condition     = length(var.iran_cidrs) > 0
    error_message = "iran_cidrs must contain at least one CIDR/address entry."
  }
}

variable "http_destination_ports" {
  type    = list(number)
  default = []

  validation {
    condition = alltrue([
      for port in var.http_destination_ports : port >= 1 && port <= 65535
    ])
    error_message = "http_destination_ports values must be in range 1..65535."
  }
}

variable "wireguard_admin_interface_name" {
  type    = string
  default = "admin-vpn"
}

variable "wireguard_admin_interface_cidr" {
  type = string
}

variable "wireguard_admin_interface_subnet" {
  type = string
}

variable "wireguard_admin_peer_name" {
  type = string
}

variable "wireguard_admin_client_cidr" {
  type = string
}

variable "wireguard_admin_server_private_key" {
  type      = string
  sensitive = true
}

variable "wireguard_admin_server_public_key" {
  type = string
}

variable "wireguard_admin_client_private_key" {
  type      = string
  sensitive = true
}

variable "wireguard_admin_client_public_key" {
  type = string
}

variable "wireguard_admin_dns_server" {
  type = string
}

variable "wireguard_admin_client_allowed_ips" {
  type = list(string)

  validation {
    condition     = length(var.wireguard_admin_client_allowed_ips) > 0
    error_message = "wireguard_admin_client_allowed_ips must contain at least one CIDR."
  }
}

variable "wireguard_admin_config_output_path" {
  type = string
}

variable "forward_allow_admin_vpn_any" {
  type    = bool
  default = true
}

variable "wan_interface_name" {
  type    = string
  default = "WAN"
}

variable "lan_interface_name" {
  type    = string
  default = "LAN"
}

variable "lan_bridge_name" {
  type    = string
  default = "bridge-lan"
}

variable "wan_static_cidr" {
  type    = string
  default = "192.168.1.202/24"
}

variable "wan_gateway" {
  type    = string
  default = "192.168.1.1"
}

variable "vlan_definitions" {
  type = map(object({
    name           = string
    tag            = number
    subnet         = string
    gateway        = string
    gateway_cidr   = string
    interface_name = string
  }))
}

variable "internet_enabled_vlans" {
  type = list(string)

  validation {
    condition     = length(var.internet_enabled_vlans) > 0
    error_message = "internet_enabled_vlans must include at least one VLAN name."
  }

  validation {
    condition = alltrue([
      for name in toset(var.internet_enabled_vlans) : contains(keys(var.vlan_definitions), name)
    ])
    error_message = "internet_enabled_vlans must reference existing keys in vlan_definitions."
  }
}

variable "inter_vlan_allow_matrix" {
  type = list(object({
    src_vlan_name = string
    dst_vlan_name = string
    comment       = string
  }))
  default = []

  validation {
    condition = alltrue([
      for rule in var.inter_vlan_allow_matrix :
      contains(keys(var.vlan_definitions), rule.src_vlan_name) && contains(keys(var.vlan_definitions), rule.dst_vlan_name)
    ])
    error_message = "inter_vlan_allow_matrix entries must reference existing vlan_definitions keys."
  }
}

variable "internal_ingress_allowed_source_cidrs" {
  type    = list(string)
  default = []

  validation {
    condition = alltrue([
      for cidr in var.internal_ingress_allowed_source_cidrs : can(cidrhost(cidr, 0))
    ])
    error_message = "internal_ingress_allowed_source_cidrs must contain valid CIDR values."
  }
}

variable "nexus_infra_tcp_ports" {
  type    = list(number)
  default = [8081]

  validation {
    condition     = length(var.nexus_infra_tcp_ports) > 0
    error_message = "nexus_infra_tcp_ports must contain at least one TCP port."
  }

  validation {
    condition = alltrue([
      for port in var.nexus_infra_tcp_ports : port >= 1 && port <= 65535
    ])
    error_message = "nexus_infra_tcp_ports values must be in range 1..65535."
  }
}

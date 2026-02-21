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

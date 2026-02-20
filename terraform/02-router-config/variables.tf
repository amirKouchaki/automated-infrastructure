variable "routeros_host" {
  type = string
}

variable "routeros_initial_host" {
  type = string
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
  sensitive = true
}

variable "routeros_insecure" {
  type = bool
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

variable "inter_vlan_allow_matrix" {
  type = list(object({
    src_vlan_group = string
    dst_vlan_group = string
    comment        = string
  }))
  default = []
}

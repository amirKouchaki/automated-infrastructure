variable "proxmox_api_url" {
  type = string
}

variable "proxmox_user" {
  type = string
}

variable "proxmox_insecure" {
  type = bool
}

variable "proxmox_credential_source" {
  type = string
  validation {
    condition     = var.proxmox_credential_source == "environment"
    error_message = "proxmox_credential_source must be environment."
  }
}

variable "proxmox_api_token_id" {
  type      = string
  default   = null
  nullable  = true
  sensitive = true
}

variable "proxmox_api_token_secret" {
  type      = string
  default   = null
  nullable  = true
  sensitive = true
}

variable "target_node" {
  type = string
}

variable "app_name" {
  type = string
}

variable "chr_template" {
  type = string
}

variable "router_name" {
  type    = string
  default = "routeros"
}

variable "router_description" {
  type    = string
  default = "RouterOS CHR VM"
}

variable "router_cpu" {
  type    = number
  default = 1
}

variable "router_memory" {
  type    = number
  default = 512
}

variable "router_disk_storage" {
  type = string
}

variable "router_disk_size" {
  type    = string
  default = "256M"
}

variable "router_vmid" {
  type = number
}

variable "wan_bridge" {
  type = string
}

variable "lan_bridge" {
  type = string
}

variable "wan_gateway" {
  type = string
}

variable "router_initial_host_ip" {
  type     = string
  default  = null
  nullable = true
}

variable "router_static_host_ip" {
  type = string
}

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

variable "linux_template" {
  type = string
}

variable "network_bridge" {
  type = string
}

variable "sudo_user" {
  type = string
}

variable "sudo_user_password" {
  type      = string
  sensitive = true
}

variable "ssh_keys" {
  type = list(string)
}

variable "disk_profiles" {
  type = map(object({
    storage_pool = string
    is_ssd       = bool
  }))
}

variable "default_dns_servers" {
  type = list(string)
}

variable "bind9_dns_server" {
  type = string
}

variable "vms" {
  type = list(object({
    name                   = string
    is_core                = bool
    description            = string
    vlan_name              = string
    vlan_group             = string
    vlan_tag               = number
    vmid_offset            = number
    vmid                   = number
    ip                     = string
    gateway                = string
    cpu                    = number
    memory                 = number
    memory_min             = optional(number)
    main_disk_size         = number
    efi_disk_profile       = string
    main_disk_profile      = string
    cloudinit_disk_profile = string
    extra_disks = optional(map(object({
      name    = string
      size    = number
      profile = string
      serial  = string
    })), {})
    dns_servers    = optional(list(string))
    ansible_groups = list(string)
    vm_tags        = list(string)
  }))
}

variable "vm_id" {
  type        = number
  description = "The id of the VM inside proxmox instance"

  validation {
    condition     = var.vm_id >= 100 && var.vm_id <= 999999999
    error_message = "vm_id must be between 100 and 999999999, or null to auto-assign."
  }
}

variable "vm_name" {
  type        = string
  description = "The name of the VM inside proxmox instance"
  nullable    = false
}

variable "target_node" {
  type        = string
  description = "The proxmox node to install the VM on"
  nullable    = false
}

variable "description" {
  type        = string
  description = "Description for proxmox vm"
}

variable "cpu" {
  type        = number
  description = "Number of cpu cores for the vm"
  nullable    = false
  default     = 2
}

variable "memory" {
  type        = number
  description = "Megabytes of memory the vm should have"
  nullable    = false
  default     = 2048
}

variable "memory_min" {
  type        = number
  description = "Megabytes of memory Proxmox may balloon down to. Defaults to half of memory."
  nullable    = true
  default     = null

  validation {
    condition     = var.memory_min == null || (var.memory_min > 0 && var.memory_min <= var.memory)
    error_message = "memory_min must be greater than 0 and less than or equal to memory."
  }
}

variable "clone_template_name" {
  type        = string
  description = "Name of the template used to create init compatible VMs from"
  nullable    = false
}

variable "dns_servers" {
  type        = list(string)
  description = "IPs of DNS servers for VM"
  default     = ["1.1.1.1", "8.8.8.8"]
}

variable "ip" {
  type        = string
  description = "IP of the VM, e.g., 192.168.10.10/24"
  nullable    = false
}

variable "gateway" {
  type        = string
  description = "Gateway IP for the VM"
  nullable    = false
}

variable "sudo_user" {
  type        = string
  description = "Name of the main sudo user"
  nullable    = false
  default     = "homelab"
}

variable "sudo_user_password" {
  type        = string
  description = "Password of the main sudo user"
  nullable    = false
  sensitive   = true
}

variable "sudo_user_sshkeys" {
  type        = list(string)
  description = "SSH keys for the main sudo user"
}

variable "efi_storage" {
  type        = string
  description = "Name of the storage to save EFI disk to, in proxmox"
  nullable    = false
}

variable "main_disk_storage" {
  type        = string
  description = "Name of the storage to save data disk to, in proxmox"
  nullable    = false
}

variable "main_disk_size" {
  type        = number
  description = "Size of VMs disk (gigabytes)"
  nullable    = false
  default     = 32
}

variable "main_disk_is_ssd" {
  type        = bool
  description = "Whether or not you are using ssd for your storage pools"
  nullable    = false
  default     = false
}

variable "extra_disks" {
  type = map(object({
    name    = string
    storage = string
    size    = number
    is_ssd  = bool
    serial  = string
  }))
  description = "Additional raw SCSI disks attached after the main disk. These disks are not formatted or mounted by cloud-init."
  default     = {}

  validation {
    condition = alltrue([
      for slot in keys(var.extra_disks) :
      can(regex("^scsi([1-9]|[12][0-9]|30)$", slot))
    ])
    error_message = "extra_disks keys must be SCSI slots scsi1 through scsi30."
  }

  validation {
    condition = alltrue([
      for disk in values(var.extra_disks) :
      disk.size > 0 && disk.name != "" && disk.storage != "" && length(disk.serial) <= 20 && can(regex("^[A-Za-z0-9_-]+$", disk.serial))
    ])
    error_message = "Each extra disk must have a non-empty name/storage, positive size, and serial of at most 20 characters containing only letters, numbers, hyphen, and underscore."
  }
}

variable "cloudinit_storage" {
  type        = string
  description = "Name of the storage to save cloudinit disk to, in proxmox"
  nullable    = false
}

variable "network_bridge_name" {
  type        = string
  description = "Network bridge from proxmox instance to attach to the VM"
  nullable    = false
  default     = "vmbr1"
}

variable "network_vlan_tag" {
  type        = number
  description = "VLAN tag for the VM"
  default     = null
}

variable "vm_tags" {
  type        = list(string)
  description = "Proxmox tags assigned to the VM"
  default     = []
}

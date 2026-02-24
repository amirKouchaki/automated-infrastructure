variable "vm_id" {
  description = "Unique VM ID in the Proxmox cluster."
  type        = number
  nullable    = false
}

variable "vm_name" {
  description = "Name of the router virtual machine."
  type        = string
  nullable    = false
}

variable "target_node" {
  description = "Proxmox node on which to create the VM."
  type        = string
  nullable    = false
}

variable "description" {
  description = "Description or notes for the VM."
  type        = string
  default     = ""
  nullable    = true
}

variable "cpu" {
  description = "Number of CPU cores allocated to the VM."
  type        = number
  default     = 1
  nullable    = false
}

variable "memory" {
  description = "Memory allocation in MB for the VM."
  type        = number
  default     = 512
  nullable    = false
}

variable "chr_template" {
  description = "Template name or ID to clone the VM from."
  type        = string
  nullable    = false
}

variable "disk_storage" {
  description = "Storage pool name for the VM disk (e.g., local-lvm)."
  type        = string
  nullable    = false
}

variable "disk_size" {
  description = "Disk size for the VM, including units (e.g., '256M')."
  type        = string
  default     = "256M"
  nullable    = false
}

variable "wan_bridge" {
  description = "Bridge interface for WAN network (e.g., vmbr0)."
  type        = string
  default     = "vmbr0"
  nullable    = false
}

variable "lan_bridge" {
  description = "Bridge interface for LAN network (e.g., vmbr1)."
  type        = string
  default     = "vmbr1"
  nullable    = false
}

variable "vm_tags" {
  description = "Proxmox tags assigned to the router VM."
  type        = list(string)
  default     = []
}

module "routeros_vm" {
  source = "../modules/proxmox_routeros_vm"

  vm_id        = var.router_vmid
  vm_name      = var.router_name
  target_node  = var.target_node
  description  = var.router_description
  cpu          = var.router_cpu
  memory       = var.router_memory
  chr_template = var.chr_template
  disk_storage = var.router_disk_storage
  disk_size    = var.router_disk_size
  wan_bridge   = var.wan_bridge
  lan_bridge   = var.lan_bridge
  vm_tags      = sort(distinct([var.app_name, "router", "mikrotik"]))
}

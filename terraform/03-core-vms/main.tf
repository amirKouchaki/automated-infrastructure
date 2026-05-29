locals {
  vm_map = {
    for vm in var.vms : vm.name => vm
  }
}

module "linux_vm" {
  for_each = local.vm_map

  source = "../modules/proxmox_cloudinit_linux_vm"

  vm_id               = each.value.vmid
  vm_name             = each.value.name
  target_node         = var.target_node
  description         = each.value.description
  cpu                 = each.value.cpu
  memory              = each.value.memory
  memory_min          = try(each.value.memory_min, null)
  clone_template_name = var.linux_template
  dns_servers         = coalescelist(try(each.value.dns_servers, []), var.default_dns_servers)
  ip                  = "${each.value.ip}/24"
  gateway             = each.value.gateway
  sudo_user           = var.sudo_user
  sudo_user_password  = var.sudo_user_password
  sudo_user_sshkeys   = var.ssh_keys
  efi_storage         = var.disk_profiles[each.value.efi_disk_profile].storage_pool
  main_disk_storage   = var.disk_profiles[each.value.main_disk_profile].storage_pool
  main_disk_size      = each.value.main_disk_size
  main_disk_is_ssd    = var.disk_profiles[each.value.main_disk_profile].is_ssd
  extra_disks = {
    for slot, disk in each.value.extra_disks : slot => {
      name    = disk.name
      storage = var.disk_profiles[disk.profile].storage_pool
      size    = disk.size
      is_ssd  = var.disk_profiles[disk.profile].is_ssd
      serial  = disk.serial
    }
  }
  cloudinit_storage   = var.disk_profiles[each.value.cloudinit_disk_profile].storage_pool
  network_bridge_name = var.network_bridge
  network_vlan_tag    = each.value.vlan_tag
  vm_tags             = each.value.vm_tags
}

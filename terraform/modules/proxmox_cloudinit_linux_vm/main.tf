terraform {
  required_providers {
    proxmox = {
      source = "Telmate/proxmox"
    }
  }
}

resource "proxmox_vm_qemu" "linux_vm" {
  vmid        = var.vm_id
  name        = var.vm_name
  target_node = var.target_node
  description = var.description
  tags        = length(var.vm_tags) > 0 ? join(";", var.vm_tags) : null
  machine     = "q35"
  agent       = 1
  cpu {
    cores   = var.cpu
    sockets = 1
    type    = "host"
  }
  memory           = var.memory
  balloon          = coalesce(var.memory_min, floor(var.memory / 2))
  boot             = "order=scsi0"
  clone            = var.clone_template_name
  full_clone       = true
  scsihw           = "virtio-scsi-single"
  automatic_reboot = true

  os_type = "cloud-init"

  ciupgrade  = true
  nameserver = join(",", var.dns_servers)
  ipconfig0  = "ip=${var.ip},gw=${var.gateway},ip6=dhcp"
  skip_ipv6  = true
  ciuser     = var.sudo_user
  cipassword = var.sudo_user_password
  sshkeys    = join("\n", var.sudo_user_sshkeys)

  serial {
    id = 0
  }


  bios = "ovmf"
  efidisk {
    storage = var.efi_storage
  }

  disk {
    type    = "cloudinit"
    slot    = "ide1"
    storage = var.cloudinit_storage
  }

  disk {
    type       = "disk"
    slot       = "scsi0"
    storage    = var.main_disk_storage
    size       = format("%dG", var.main_disk_size)
    format     = "raw"
    iothread   = true
    emulatessd = var.main_disk_is_ssd
    discard    = var.main_disk_is_ssd
  }

  dynamic "disk" {
    for_each = var.extra_disks
    content {
      type       = "disk"
      slot       = disk.key
      storage    = disk.value.storage
      size       = format("%dG", disk.value.size)
      format     = "raw"
      serial     = disk.value.serial
      iothread   = true
      emulatessd = disk.value.is_ssd
      discard    = disk.value.is_ssd
    }
  }

  network {
    id       = 0
    bridge   = var.network_bridge_name
    model    = "virtio"
    firewall = true
    tag      = var.network_vlan_tag
  }

  # lifecycle {
  #   ignore_changes = [tags]
  # }
}

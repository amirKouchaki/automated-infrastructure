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
  tablet      = false
  cpu {
    cores   = var.cpu
    sockets = 1
    type    = "x86-64-v3"
  }
  memory           = var.memory
  boot             = "order=scsi0"
  clone            = var.chr_template
  full_clone       = true
  scsihw           = "virtio-scsi-single"
  automatic_reboot = true

  os_type = "other"

  serial {
    id = 0
  }

  disks {
    scsi {
      scsi0 {
        disk {
          storage = var.disk_storage
          size    = var.disk_size
        }
      }
    }
  }

  network {
    id       = 0
    bridge   = var.wan_bridge
    model    = "virtio"
    firewall = true
  }
  network {
    id       = 1
    bridge   = var.lan_bridge
    model    = "virtio"
    firewall = true
  }


}

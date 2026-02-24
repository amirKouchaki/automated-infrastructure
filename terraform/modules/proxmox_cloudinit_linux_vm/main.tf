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
  balloon          = var.memory / 2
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

  disks {
    scsi {
      scsi0 {
        disk {
          storage    = var.main_disk_storage
          size       = var.main_disk_size
          iothread   = true
          emulatessd = var.main_disk_is_ssd
          discard    = var.main_disk_is_ssd
        }
      }
    }
    ide {
      ide1 {
        cloudinit {
          storage = var.cloudinit_storage
        }
      }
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

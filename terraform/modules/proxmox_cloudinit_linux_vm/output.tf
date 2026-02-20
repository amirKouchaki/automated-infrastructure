output "vm_id" {
  description = "The numeric Proxmox VM ID assigned to the VM"
  value       = proxmox_vm_qemu.linux_vm.vmid
}

output "vm_name" {
  description = "The name of the VM in Proxmox"
  value       = proxmox_vm_qemu.linux_vm.name
}

output "node" {
  description = "The Proxmox node the VM is running on"
  value       = proxmox_vm_qemu.linux_vm.target_node
}

output "vm_state" {
  description = "The power state of the VM (running, stopped, etc)"
  value       = proxmox_vm_qemu.linux_vm.vm_state
}




output "ip_address" {
  description = "The VM's primary IP address (from cloud-init)"
  value       = var.ip
}

output "gateway" {
  description = "The default gateway for the VM"
  value       = var.gateway
}

output "dns_servers" {
  description = "List of DNS servers configured for the VM"
  value       = var.dns_servers
}

output "ssh_connection" {
  description = "Convenient SSH command for the VM"
  value       = "ssh ${proxmox_vm_qemu.linux_vm.ciuser}@${var.ip}"
}




output "cpu" {
  description = "CPU configuration for the VM."
  value       = "${var.cpu} cores"
}

output "memory" {
  description = "RAM allocated to the VM (MB)."
  value       = var.memory
}
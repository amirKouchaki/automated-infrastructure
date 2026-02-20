output "segmented_vm_ips" {
  value = {
    for name, mod in module.linux_vm :
    name => mod.ip_address
  }
}

output "segmented_vm_vmids" {
  value = {
    for name, mod in module.linux_vm :
    name => mod.vm_id
  }
}

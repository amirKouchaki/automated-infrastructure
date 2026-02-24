output "nexus_phase_status" {
  value = "enabled"
}

output "registry_fqdn" {
  value = var.registry_fqdn
}

output "apt_fqdn" {
  value = var.apt_fqdn
}

output "docker_fqdn" {
  value = var.docker_fqdn
}

output "apt_proxy_repository_name" {
  value = var.apt_proxy_repository_name
}

output "docker_proxy_repository_names" {
  value = [
    for proxy in var.docker_proxies :
    "docker_proxy_${proxy.name}"
  ]
}

output "docker_proxy_http_ports" {
  value = {
    for proxy in var.docker_proxies :
    "docker_proxy_${proxy.name}" => proxy.http_port
  }
}

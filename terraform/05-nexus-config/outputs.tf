output "nexus_phase_status" {
  value = "enabled"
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

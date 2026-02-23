output "nexus_phase_status" {
  value = local.nexus_status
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

output "docker_proxy_repository_name" {
  value = var.docker_proxy_repository_name
}

output "docker_group_repository_name" {
  value = var.docker_group_repository_name
}

output "docker_group_http_port" {
  value = var.docker_group_http_port
}

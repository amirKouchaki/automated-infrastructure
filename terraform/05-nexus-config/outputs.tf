output "nexus_phase_status" {
  value = "enabled"
}

output "apt_proxy_repository_name" {
  value = var.apt_proxy_repository_name
}

output "pip_proxy_repository_name" {
  value = var.pip_proxy_repository_name
}

output "raw_hosted_repository_names" {
  value = [
    for repo_name in var.raw_hosted_repositories :
    repo_name
  ]
}

output "docker_proxy_repository_names" {
  value = [
    for proxy in var.docker_proxies :
    "docker-proxy-${proxy.name}"
  ]
}

output "docker_proxy_http_ports" {
  value = {
    for proxy in var.docker_proxies :
    "docker-proxy-${proxy.name}" => proxy.http_port
  }
}

output "helm_proxy_repository_names" {
  value = [
    for proxy in var.helm_proxies :
    proxy.repository_name
  ]
}

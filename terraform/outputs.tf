output "web_url" {
  description = "URL where the Flask app is reachable on the host."
  value       = "http://localhost:${var.web_port}"
}

output "database_url" {
  description = "Database URL injected into the Flask container."
  value       = local.database_url
  sensitive   = true
}

output "network" {
  description = "Docker network the containers are joined to."
  value       = docker_network.pathforge.name
}

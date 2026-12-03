output "droplet_ip" {
  description = "Public IPv4 of the application host."
  value       = digitalocean_droplet.app.ipv4_address
}

output "ssh_command" {
  description = "Convenience SSH command."
  value       = "ssh root@${digitalocean_droplet.app.ipv4_address}"
}

output "firewall_id" {
  description = "Firewall identifier."
  value       = digitalocean_firewall.soulsync.id
}

output "next_steps" {
  description = "Manual steps that remain after apply."
  value       = <<-EOT
    1. Point DNS at ${digitalocean_droplet.app.ipv4_address} if manage_dns = false.
    2. Issue TLS certs: docker run --rm -v certbot:/etc/letsencrypt certbot/certbot certonly ...
    3. Copy deploy/env/${var.environment}.env and backend/.env.${var.environment} onto the host.
    4. docker compose --env-file deploy/env/${var.environment}.env -f docker-compose.prod.yml up -d --build
    5. Run the smoke test in docs/DEPLOYMENT.md.
  EOT
}

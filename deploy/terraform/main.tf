# ---------------------------------------------------------------------------
# SoulSync infrastructure as code (DigitalOcean reference implementation).
#
# Creates: a project, a firewall, a droplet with cloud-init that installs
# Docker, and optional DNS records. Postgres (Supabase) is managed separately.
#
#   cd deploy/terraform
#   cp terraform.tfvars.example terraform.tfvars   # fill in
#   terraform init && terraform plan -var-file=staging.tfvars
#   terraform apply
#
# State is local by default. For a team, configure a remote backend below.
# ---------------------------------------------------------------------------

terraform {
  required_version = ">= 1.6"

  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.43"
    }
  }

  # Uncomment and configure for shared state.
  # backend "s3" {
  #   bucket = "soulsync-tfstate"
  #   key    = "soulsync/terraform.tfstate"
  #   region = "us-east-1"
  # }
}

provider "digitalocean" {
  token = var.do_token
}

resource "digitalocean_project" "soulsync" {
  name        = "soulsync-${var.environment}"
  description = "SoulSync AI ${var.environment}"
  purpose     = "Web Application"
  environment = var.environment == "production" ? "Production" : "Staging"
}

resource "digitalocean_ssh_key" "deploy" {
  name       = "soulsync-${var.environment}"
  public_key = var.ssh_public_key
}

resource "digitalocean_firewall" "soulsync" {
  name = "soulsync-${var.environment}"

  droplet_ids = [digitalocean_droplet.app.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = var.admin_cidrs
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "80"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "443"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "icmp"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "tcp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "udp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}

resource "digitalocean_droplet" "app" {
  name     = "soulsync-${var.environment}"
  region   = var.region
  size     = var.droplet_size
  image    = "ubuntu-24-04-x64"
  ssh_keys = [digitalocean_ssh_key.deploy.fingerprint]
  tags     = ["soulsync", var.environment]

  user_data = <<-EOT
    #cloud-config
    package_update: true
    packages:
      - docker.io
      - docker-compose-v2
      - git
      - ufw
      - unattended-upgrades
    runcmd:
      - systemctl enable --now docker
      - usermod -aG docker root
      - ufw default deny incoming
      - ufw default allow outgoing
      - ufw allow 22/tcp
      - ufw allow 80/tcp
      - ufw allow 443/tcp
      - ufw --force enable
  EOT
}

resource "digitalocean_project_resources" "attach" {
  project = digitalocean_project.soulsync.id
  resources = [
    digitalocean_droplet.app.urn,
  ]
}

# Optional DNS. Set manage_dns = true and provide a zone you already own.
resource "digitalocean_record" "app" {
  count  = var.manage_dns ? 1 : 0
  domain = var.domain
  type   = "A"
  name   = var.dns_name
  value  = digitalocean_droplet.app.ipv4_address
  ttl    = 300
}

variable "do_token" {
  description = "DigitalOcean API token (use DO_PAT env var or a secret store)."
  type        = string
  sensitive   = true
}

variable "environment" {
  description = "Deployment environment: staging or production."
  type        = string

  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be staging or production."
  }
}

variable "region" {
  description = "DigitalOcean region slug."
  type        = string
  default     = "lon1"

  validation {
    condition     = contains(["lon1", "fra1", "ams3", "nyc3"], var.region)
    error_message = "Choose a region close to your users (lon1/fra1/ams3/nyc3)."
  }
}

variable "droplet_size" {
  description = "Droplet size slug. Needs >= 2 GB RAM for the emotion model."
  type        = string
  default     = "s-2vcpu-4gb"
}

variable "ssh_public_key" {
  description = "Public key for deploy access."
  type        = string
}

variable "admin_cidrs" {
  description = "CIDRs allowed to reach SSH."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "manage_dns" {
  description = "Create an A record for the app."
  type        = bool
  default     = false
}

variable "domain" {
  description = "Domain already managed in DigitalOcean (required when manage_dns)."
  type        = string
  default     = ""
}

variable "dns_name" {
  description = "Subdomain label; '@' for the apex."
  type        = string
  default     = "app"
}

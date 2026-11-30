variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "eu-central-1"
}

variable "project_name" {
  description = "Prefix used for resource names and tags"
  type        = string
  default     = "telemedicine"
}

variable "instance_type" {
  description = "EC2 instance type (t3.micro is Free Tier eligible in most regions)"
  type        = string
  default     = "t3.micro"
}

variable "ssh_public_key_path" {
  description = "Path to your SSH public key, uploaded to EC2 as a key pair"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "ssh_allowed_cidr" {
  description = "CIDR allowed to SSH into the server, e.g. 41.1.2.3/32 (your public IP)"
  type        = string

  validation {
    condition     = can(cidrhost(var.ssh_allowed_cidr, 0)) && var.ssh_allowed_cidr != "0.0.0.0/0"
    error_message = "Use a valid CIDR, and not 0.0.0.0/0 (SSH open to the whole internet)."
  }
}

variable "db_name" {
  description = "PostgreSQL database name (must match DB_NAME in .env)"
  type        = string
  default     = "telemedicine"
}

variable "db_username" {
  description = "PostgreSQL master username (must match DB_USER in .env)"
  type        = string
  default     = "telemed"
}

variable "db_password" {
  description = "PostgreSQL master password (must match DB_PASSWORD in .env). Letters, digits and underscore only, so it is safe inside the backend's connection URL."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[A-Za-z0-9_]{12,}$", var.db_password))
    error_message = "db_password must be at least 12 characters: letters, digits and underscore only."
  }
}

variable "db_instance_class" {
  description = "RDS instance class (db.t3.micro is Free Tier eligible)"
  type        = string
  default     = "db.t3.micro"
}

variable "db_allocated_storage" {
  description = "RDS storage in GB"
  type        = number
  default     = 20
}

variable "db_skip_final_snapshot" {
  description = "Skip the final snapshot when destroying the database. Set to false for real data."
  type        = bool
  default     = true
}

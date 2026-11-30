output "app_public_ip" {
  description = "Elastic IP of the app server"
  value       = aws_eip.app.public_ip
}

output "app_url" {
  description = "Open this after Ansible deploys the app"
  value       = "http://${aws_eip.app.public_ip}"
}

output "ssh_command" {
  description = "SSH into the server"
  value       = "ssh -i ${trimsuffix(var.ssh_public_key_path, ".pub")} ubuntu@${aws_eip.app.public_ip}"
}

output "rds_endpoint" {
  description = "PostgreSQL host (use as DB_HOST)"
  value       = aws_db_instance.postgres.address
}

output "rds_port" {
  value = aws_db_instance.postgres.port
}

output "s3_bucket" {
  description = "Backups bucket name"
  value       = aws_s3_bucket.backups.bucket
}

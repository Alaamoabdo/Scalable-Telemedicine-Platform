# بيكتب inventory جاهز لـ Ansible (الخطوة الجاية). مفيهوش أي باسورد.
resource "local_file" "ansible_inventory" {
  filename        = "${path.module}/../ansible/inventory.ini"
  file_permission = "0644"
  content = templatefile("${path.module}/inventory.tpl", {
    host       = aws_eip.app.public_ip
    ssh_key    = trimsuffix(var.ssh_public_key_path, ".pub")
    db_host    = aws_db_instance.postgres.address
    db_name    = var.db_name
    db_user    = var.db_username
    s3_bucket  = aws_s3_bucket.backups.bucket
    aws_region = var.aws_region
  })
}

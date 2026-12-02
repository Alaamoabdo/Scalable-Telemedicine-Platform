# مستخدم IAM للـ GitHub Actions بس: صلاحيته الوحيدة إنه يفتح/يقفل قواعد الـ Security Group بتاع السيرفر
# (عشان الـ workflow يفتح SSH لـ IP الـ runner وقت النشر). مفيش access key هنا عشان ماتتخزنش في الـ state.
resource "aws_iam_user" "cd" {
  name = "${var.project_name}-cd"
}

data "aws_iam_policy_document" "cd" {
  statement {
    actions   = ["ec2:AuthorizeSecurityGroupIngress", "ec2:RevokeSecurityGroupIngress"]
    resources = [aws_security_group.app.arn]
  }
}

resource "aws_iam_user_policy" "cd" {
  name   = "toggle-ssh-rule"
  user   = aws_iam_user.cd.name
  policy = data.aws_iam_policy_document.cd.json
}

output "app_security_group_id" {
  description = "Security Group of the app server (used by the CD workflow)"
  value       = aws_security_group.app.id
}

output "cd_iam_user" {
  description = "IAM user for GitHub Actions (create its access key manually)"
  value       = aws_iam_user.cd.name
}

output "documents_bucket" {
  value = aws_s3_bucket.documents.bucket
}

output "database_endpoint" {
  value = aws_db_instance.application.address
}

output "database_secret_arn" {
  value = aws_secretsmanager_secret.application.arn
}

output "api_s3_role_arn" {
  value = aws_iam_role.api_s3.arn
}

output "external_secrets_role_arn" {
  value = aws_iam_role.external_secrets.arn
}

output "operations_alarm_topic_arn" {
  value = aws_sns_topic.operations.arn
}

output "backend_ecr_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "frontend_ecr_url" {
  value = aws_ecr_repository.frontend.repository_url
}

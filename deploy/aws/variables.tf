variable "aws_region" {
  description = "AWS region containing the existing EKS VPC."
  type        = string
}

variable "project_name" {
  description = "Short lowercase prefix used for AWS resource names."
  type        = string
  default     = "knowledge-platform"
}

variable "vpc_id" {
  description = "Existing VPC ID used by EKS and the private RDS subnet group."
  type        = string
}

variable "private_subnet_ids" {
  description = "At least two private subnet IDs in different availability zones."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_ids) >= 2
    error_message = "RDS requires at least two private subnet IDs."
  }
}

variable "application_security_group_id" {
  description = "Security group attached to the EKS application nodes or pods."
  type        = string
}

variable "eks_oidc_provider_arn" {
  description = "IAM OIDC provider ARN for the EKS cluster."
  type        = string
}

variable "eks_oidc_provider_url" {
  description = "EKS OIDC issuer URL without the https:// prefix."
  type        = string
}

variable "database_name" {
  type    = string
  default = "knowledge"
}

variable "database_user" {
  type    = string
  default = "knowledge_app"
}

variable "database_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "database_multi_az" {
  description = "Enable RDS Multi-AZ for production availability."
  type        = bool
  default     = false
}

variable "openai_api_key" {
  description = "OpenAI key written to Secrets Manager; set via TF_VAR_openai_api_key, never a .tfvars file."
  type        = string
  sensitive   = true
  default     = ""
}

variable "jwt_secret" {
  description = "JWT signing secret; set via TF_VAR_jwt_secret, never a .tfvars file."
  type        = string
  sensitive   = true
}

variable "redis_password" {
  description = "Redis password; set via TF_VAR_redis_password, never a .tfvars file."
  type        = string
  sensitive   = true
}

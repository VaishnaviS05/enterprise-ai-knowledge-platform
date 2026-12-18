# AWS deployment preparation

This Terraform configuration prepares an existing EKS VPC for the platform. It
does not create an EKS cluster or deploy workloads. No AWS credentials were
used to provision resources as part of this change.

## Resources

- Private, encrypted PostgreSQL 16 RDS with backups, CloudWatch logs, and
  deletion protection.
- A private S3 document bucket with KMS encryption, versioning, public-access
  blocks, and lifecycle cleanup of old object versions.
- Immutable ECR repositories with image scanning for the backend and frontend.
- An IAM role for the `knowledge-api` Kubernetes service account, scoped to the
  document bucket and using EKS OIDC federation.
- A separate IAM role scoped to read the application secret, for the External
  Secrets Operator.
- An AWS Secrets Manager secret for runtime credentials.
- CloudWatch alarms for database CPU/storage, routed to an SNS topic.

## Prerequisites

1. An existing EKS cluster and VPC with at least two private subnets.
2. The EKS node/pod security group ID and cluster OIDC provider ARN/issuer URL.
3. Terraform 1.6+, AWS CLI, Docker, `kubectl`, and a configured AWS profile.
4. An encrypted remote Terraform backend with locking. Terraform state contains
   the generated database password and supplied secrets; do not use or commit
   local state.
5. Install the AWS Load Balancer Controller and External Secrets Operator in
   EKS. Configure an `ExternalSecret` to populate the
   `knowledge-platform-secrets` Kubernetes Secret from Secrets Manager.

## Plan before applying

Set sensitive values through the environment or an approved secret manager;
never put them in `.tfvars`, command-line arguments, logs, or source control.
Set a long random JWT key and Redis password. OpenAI can remain empty while
`AI_ENABLED=false`.

```powershell
$env:AWS_PROFILE = "your-authorized-profile"
$env:TF_VAR_aws_region = "us-east-1"
$env:TF_VAR_vpc_id = "vpc-REPLACE"
$env:TF_VAR_private_subnet_ids = '["subnet-REPLACE1","subnet-REPLACE2"]'
$env:TF_VAR_application_security_group_id = "sg-REPLACE"
$env:TF_VAR_eks_oidc_provider_arn = "arn:aws:iam::ACCOUNT:oidc-provider/..."
$env:TF_VAR_eks_oidc_provider_url = "oidc.eks.us-east-1.amazonaws.com/id/..."
$env:TF_VAR_jwt_secret = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:TF_VAR_redis_password = python -c "import secrets; print(secrets.token_urlsafe(32))"
terraform -chdir=deploy/aws init
terraform -chdir=deploy/aws validate
terraform -chdir=deploy/aws plan
```

Review the plan, estimated monthly costs, subnet routes, security-group rules,
and data-retention requirements with your AWS administrator before applying.
Do not run `terraform apply` until the organization has approved the resources
and backup/restore plan. The default RDS size and single-AZ setting are
development-oriented; production availability and sizing must be reviewed.

After an approved apply, update `kubernetes/configmap.yaml` with the RDS
endpoint and S3 bucket output, set the EKS role ARN on
`kubernetes/serviceaccount.yaml`, populate Kubernetes secrets using the
External Secrets Operator (set the role from `external_secrets_role_arn` in
`kubernetes/external-secrets.yaml`), build and push immutable images to ECR, then apply
the migration Job before the API and frontend workloads. Configure the Ingress
with a valid ACM certificate ARN and DNS name. Use the RDS endpoint, not the
in-cluster PostgreSQL StatefulSet, for production.

The current Kubernetes manifests include in-cluster PostgreSQL and ChromaDB
StatefulSets for non-production clusters. For AWS production, use the encrypted
RDS instance and retain ChromaDB's single-replica EBS-backed StatefulSet unless
a separately operated vector service is selected. Chroma backups and restore
tests are required before production.

The current ChromaDB release is affected by published security advisories and
does not yet have a fixed version available. Keep it private, apply the
[Kubernetes data network policies](../../kubernetes/data-network-policies.yaml)
with a NetworkPolicy-capable CNI, and do not deploy it to production until a
fixed release or an approved alternative has been validated.

Subscribe an operations email or paging system to `operations_alarm_topic_arn`.
Enable EKS control-plane logging, Container Insights, and a log forwarder for
application/container logs; those cluster add-ons are not created by this
existing-VPC infrastructure module.

---
paths: ["terraform/**/*"]
---

# Terraform Conventions

These rules apply automatically when editing any file under `terraform/`.

## Naming

- Resources: `<type>_<purpose>_<env>` (e.g. `aws_s3_bucket_assets_prod`)
- Variables: snake_case, descriptive (e.g. `database_instance_class`)
- Outputs: snake_case, prefixed with resource type (e.g. `rds_endpoint`)

## Module Structure

```
terraform/
├── modules/
│   ├── networking/
│   ├── compute/
│   └── storage/
├── environments/
│   ├── staging/
│   └── production/
└── shared/
```

## State & Secrets

- Remote state in S3 with DynamoDB locking — never use local state
- Secrets via AWS Secrets Manager or SSM Parameter Store — never hardcoded in `.tf` files
- Use `sensitive = true` on all output values that contain secrets

## Plan Before Apply

Always run `terraform plan` and review output before `terraform apply`.
Tag all resources with `Environment`, `Team`, and `ManagedBy = terraform`.

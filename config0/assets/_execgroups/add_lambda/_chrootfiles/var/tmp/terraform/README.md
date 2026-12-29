# Lambda function from an S3 package

Upload the deployment zip to S3 before calling `add_lambda`. The module
publishes the function, creates its execution role and attaches an IAM policy.
It requires OpenTofu or Terraform `>= 1.5.0` and `hashicorp/aws ~> 6.0`.

## Example

```hcl
module "lambda_function" {
  source = "./path/to/module"

  lambda_name = "my-function"
  s3_bucket   = "my-deployment-bucket"
  s3_key      = "releases/my-function.zip"

  handler          = "app.handler"
  memory_size      = 256
  lambda_timeout   = 60
  manage_log_group = true

  lambda_env_vars = {
    ENV_NAME  = "production"
    LOG_LEVEL = "INFO"
  }
}
```

## Inputs

| Name | Type | Default | Purpose |
|------|------|---------|---------|
| `lambda_name` | `string` | Required | Function name and prefix for the role and policy names |
| `s3_bucket` | `string` | Required | Bucket containing the deployment zip |
| `s3_key` | `string` | Required | Object key of the zip |
| `aws_default_region` | `string` | `eu-west-1` | Function region |
| `handler` | `string` | `app.handler` | Function entry point |
| `runtime` | `string` | `python3.15` | Lambda runtime |
| `memory_size` | `number` | `128` | Memory in MB. The `aws_lambda` workflow passes `256` by default. |
| `lambda_timeout` | `number` | `900` | Invocation timeout in seconds |
| `lambda_layers` | `string` | `null` | Comma-separated layer ARNs |
| `lambda_env_vars` | `map(string)` | `{}` | Function environment variables |
| `manage_log_group` | `bool` | `false` | Create a separate CloudWatch log group with the prefix `/aws/lambda/<lambda_name>-` instead of using the Lambda default |
| `cloud_tags` | `map(string)` | `{}` | Default tags for AWS resources that support tagging |
| `product` | `string` | `lambda` | Value of the `Product` tag, even if `cloud_tags` supplies one |
| `assume_policy` | `string` | Lambda trust policy | JSON policy allowing `lambda.amazonaws.com` to assume the role |
| `policy_template_hash` | `string` | CloudWatch Logs policy | Base64-encoded JSON policy template |

The default policy allows `logs:CreateLogGroup`, `logs:CreateLogStream` and
`logs:PutLogEvents` on `arn:aws:logs:*:*:*`. A custom template replaces that
policy. The module decodes it and substitutes `${aws_default_region}` and
`${aws_account_id}` with the deployment region and account ID.

## Outputs

| Name | Value |
|------|-------|
| `function_name`, `arn` | Function name and ARN |
| `invoke_arn` | Invocation ARN for API Gateway |
| `role` | Execution role ARN |
| `s3_bucket`, `s3_key` | Deployment package location |
| `memory_size`, `timeout` | Memory in MB and invocation timeout in seconds |
| `runtime`, `handler` | Runtime and entry point |
| `layers` | Attached layer ARNs |

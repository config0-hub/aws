# ECS service on Fargate

`aws_ecs_service` creates an ECS cluster and one service. By default, one task
runs `public.ecr.aws/docker/library/nginx:stable`. Tasks have no public IP
address. The subnets must let tasks reach the image registry, CloudWatch Logs
and `ssmmessages`. The workflow creates no load balancer.

ECS Exec is enabled. The task role opens the session channels. The execution
role uses `AmazonECSTaskExecutionRolePolicy` to pull images and write logs.
The resource record includes `ecs_cluster` and `ecs_service` for `ecs_access`.

## Required arguments

| Name | Purpose |
|------|---------|
| `ecs_cluster` | Cluster name. Allow room for the `-execution` role suffix by using at most 54 characters. |
| `subnet_ids` | Subnet IDs for the tasks |
| `sg_id` | Security group ID or comma-separated IDs |

## Optional arguments

| Name | Purpose | Default |
|------|---------|---------|
| `ecs_service` | Service, task family and container name | Value of `ecs_cluster` |
| `cpu` | Fargate CPU units per task | `256` |
| `memory` | Memory per task in MiB | `512` |
| `desired_count` | Number of tasks to keep running | `1` |
| `aws_default_region` | AWS region | `eu-west-1` |

## Dependencies

- Subworkflow: `config0-hub:::config0_core::tf_executor`
- Execgroup: `config0-hub:::aws::ecs_service`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>

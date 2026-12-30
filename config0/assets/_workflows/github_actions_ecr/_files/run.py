"""Prepare one ECR repository before creating its GitHub Actions push role."""

import re

from config0_publisher.terraform import TFConstructor

# GitHub issues either both numeric IDs or neither. Never accept pull_request.
SUBJECT = re.compile(
    r"repo:[a-zA-Z0-9-]+(@[1-9][0-9]*)?/[a-zA-Z0-9._-]+(?(1)@[1-9][0-9]*)"
    r":(ref:refs/(heads|tags)/[a-zA-Z0-9._/-]+|environment:[a-zA-Z0-9._% /-]+)"
)


def run(wf):
    aws_default_region = wf.required("aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    ecr_repo = wf.required("ecr_repo", types="str", tags="tfvar,db")
    role_name = wf.required("role_name", types="str", tags="tfvar,db")
    github_subjects = wf.required("github_subjects", types="list", tags="tfvar")

    wf.add_subworkflow("config0-hub:::aws_storage::aws_ecr_repo")
    wf.add_execgroup("config0-hub:::aws::github-actions-ecr", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")
    wf.verify_variables()

    if not github_subjects or not all(isinstance(s, str) and SUBJECT.fullmatch(s) for s in github_subjects):
        raise ValueError("github_subjects requires exact GitHub branch, tag or environment subjects")
    if not re.fullmatch(r"[a-z0-9]+(?:(?:[./]|_{1,2}|-+)[a-z0-9]+)*", ecr_repo) or not 2 <= len(ecr_repo) <= 256:
        raise ValueError("ecr_repo must name one ECR repository")
    if not re.fullmatch(r"[A-Za-z0-9+=,.@_-]{1,64}", role_name):
        raise ValueError("role_name must be an IAM role name")

    wf.workflows.aws_ecr_repo.insert(display=True, arguments={
        "ecr_repo": ecr_repo, "aws_default_region": aws_default_region,
    })
    tf = TFConstructor(workflow=wf, provider="aws", execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name=role_name, resource_type="iam_role")
    tf.include(keys=["role_arn", "repository_uri"])
    tf.output(keys=["role_arn", "repository_uri", "registry", "region"])
    wf.workflows.tf_executor.insert(display=True, **tf.get())

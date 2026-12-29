"""Prepare one ECR repository before creating its GitHub Actions push role."""

import re

from config0_publisher.terraform import TFConstructor

# GitHub issues either both numeric IDs or neither. Never accept pull_request.
SUBJECT = re.compile(
    r"repo:[a-zA-Z0-9-]+(@[1-9][0-9]*)?/[a-zA-Z0-9._-]+(?(1)@[1-9][0-9]*)"
    r":(ref:refs/(heads|tags)/[a-zA-Z0-9._/-]+|environment:[a-zA-Z0-9._% /-]+)"
)


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    workflow.parse.add_required(key="ecr_repo", types="str", tags="tfvar,db")
    workflow.parse.add_required(key="role_name", types="str", tags="tfvar,db")
    workflow.parse.add_required(key="github_subjects", types="list", tags="tfvar")
    workflow.add_subworkflow("config0-hub:::aws_storage::aws_ecr_repo")
    workflow.add_execgroup("config0-hub:::aws::github-actions-ecr", "tf_execgroup")
    workflow.add_subworkflow("config0-hub:::config0_core::tf_executor")
    workflow.init_variables()
    workflow.init_subworkflows()
    workflow.init_execgroups()
    workflow.verify_variables()

    if not workflow.github_subjects or not all(isinstance(s, str) and SUBJECT.fullmatch(s) for s in workflow.github_subjects):
        raise ValueError("github_subjects requires exact GitHub branch, tag or environment subjects")
    if not re.fullmatch(r"[a-z0-9]+(?:(?:[./]|_{1,2}|-+)[a-z0-9]+)*", workflow.ecr_repo) or not 2 <= len(workflow.ecr_repo) <= 256:
        raise ValueError("ecr_repo must name one ECR repository")
    if not re.fullmatch(r"[A-Za-z0-9+=,.@_-]{1,64}", workflow.role_name):
        raise ValueError("role_name must be an IAM role name")

    workflow.aws_ecr_repo.insert(display=True, arguments={
        "ecr_repo": workflow.ecr_repo, "aws_default_region": workflow.aws_default_region,
    })
    tf = TFConstructor(workflow=workflow, provider="aws", execgroup_name=workflow.tf_execgroup.name,
                       resource_name=workflow.role_name, resource_type="iam_role")
    tf.include(keys=["role_arn", "repository_uri"])
    tf.output(keys=["role_arn", "repository_uri", "registry", "region"])
    workflow.tf_executor.insert(display=True, **tf.get())
    return workflow.get_results()

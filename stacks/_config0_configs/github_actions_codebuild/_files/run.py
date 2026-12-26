"""Run GitHub Actions jobs on CodeBuild with an authorized GitHub App connection."""

from config0_publisher.terraform import TFConstructor


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    stack.parse.add_required(key="codebuild_name", types="str", tags="tfvar,db")
    stack.parse.add_required(key="github_repository", types="str", tags="tfvar,db")
    stack.parse.add_required(key="connection_arn", types="str", tags="tfvar,db")
    stack.add_execgroup("config0-hub:::aws::github-actions-codebuild", "tf_execgroup")
    stack.add_substack("config0-hub:::config0_core::tf_executor")
    stack.init_variables()
    stack.init_execgroups()
    stack.init_substacks()
    stack.verify_variables()

    tf = TFConstructor(stack=stack, provider="aws", execgroup_name=stack.tf_execgroup.name,
                       resource_name=stack.codebuild_name, resource_type="github_actions_codebuild")
    tf.output(keys=["project_arn", "runs_on", "log_group"])
    stack.tf_executor.insert(display=True, **tf.get())
    return stack.get_results()

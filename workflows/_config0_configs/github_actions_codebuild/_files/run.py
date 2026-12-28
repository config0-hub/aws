"""Run GitHub Actions jobs on CodeBuild with an authorized GitHub App connection."""

from config0_publisher.terraform import TFConstructor


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    workflow.parse.add_required(key="codebuild_name", types="str", tags="tfvar,db")
    workflow.parse.add_required(key="github_repository", types="str", tags="tfvar,db")
    workflow.parse.add_required(key="connection_arn", types="str", tags="tfvar,db")
    workflow.add_execgroup("config0-hub:::aws::github-actions-codebuild", "tf_execgroup")
    workflow.add_subworkflow("config0-hub:::config0_core::tf_executor")
    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()
    workflow.verify_variables()

    tf = TFConstructor(workflow=workflow, provider="aws", execgroup_name=workflow.tf_execgroup.name,
                       resource_name=workflow.codebuild_name, resource_type="github_actions_codebuild")
    tf.output(keys=["project_arn", "runs_on", "log_group"])
    workflow.tf_executor.insert(display=True, **tf.get())
    return workflow.get_results()

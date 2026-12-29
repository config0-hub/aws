"""Create the GitHub Actions provider once in the account's own run_definition."""

from config0_publisher.terraform import TFConstructor


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    workflow.add_execgroup("config0-hub:::aws::github-actions-oidc", "tf_execgroup")
    workflow.add_subworkflow("config0-hub:::config0_core::tf_executor")
    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    tf = TFConstructor(workflow=workflow, provider="aws", execgroup_name=workflow.tf_execgroup.name,
                       resource_name="token.actions.githubusercontent.com", resource_type="oidc_provider")
    tf.include(keys=["provider_arn"])
    tf.output(keys=["provider_arn"])
    workflow.tf_executor.insert(display=True, **tf.get())
    return workflow.get_results()

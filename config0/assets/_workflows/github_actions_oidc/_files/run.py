"""Create the GitHub Actions provider once in the account's own run_definition."""

from config0_publisher.terraform import TFConstructor


def run(wf):
    wf.required("aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")

    wf.add_execgroup("config0-hub:::aws::github-actions-oidc", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    tf = TFConstructor(workflow=wf, provider="aws", execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name="token.actions.githubusercontent.com", resource_type="oidc_provider")
    tf.include(keys=["provider_arn"])
    tf.output(keys=["provider_arn"])
    wf.workflows.tf_executor.insert(display=True, **tf.get())

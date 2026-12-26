"""Create the GitHub Actions provider once in the account's own run_definition."""

from config0_publisher.terraform import TFConstructor


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    stack.add_execgroup("config0-hub:::aws::github-actions-oidc", "tf_execgroup")
    stack.add_substack("config0-hub:::config0_core::tf_executor")
    stack.init_variables()
    stack.init_execgroups()
    stack.init_substacks()

    tf = TFConstructor(stack=stack, provider="aws", execgroup_name=stack.tf_execgroup.name,
                       resource_name="token.actions.githubusercontent.com", resource_type="oidc_provider")
    tf.include(keys=["provider_arn"])
    tf.output(keys=["provider_arn"])
    stack.tf_executor.insert(display=True, **tf.get())
    return stack.get_results()

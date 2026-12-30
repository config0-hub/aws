"""Run GitHub Actions jobs on CodeBuild with an authorized GitHub App connection."""

from config0_publisher.terraform import TFConstructor


def run(wf):
    wf.required("aws_default_region", types="str", tags="tfvar,db,resource,tf_exec_env")
    codebuild_name = wf.required("codebuild_name", types="str", tags="tfvar,db")
    wf.required("github_repository", types="str", tags="tfvar,db")
    wf.required("connection_arn", types="str", tags="tfvar,db")

    wf.add_execgroup("config0-hub:::aws::github-actions-codebuild", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")
    wf.verify_variables()

    tf = TFConstructor(workflow=wf, provider="aws", execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name=codebuild_name, resource_type="github_actions_codebuild")
    tf.output(keys=["project_arn", "runs_on", "log_group"])
    wf.workflows.tf_executor.insert(display=True, **tf.get())

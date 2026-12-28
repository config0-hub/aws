"""Prepare, autocorrect, repair and recheck one file as part of building the app."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 72000
    workflow.parse.add_required(key="task", types="str")
    workflow.parse.add_optional(key="builder_instructions", types="str", tags="build")
    workflow.parse.add_required(key="build_command", types="str", tags="build")
    workflow.parse.add_required(key="scenarios", types="str", tags="build")
    workflow.parse.add_required(key="adapter", types="str", choices=["claude", "pi"], tags="models")
    workflow.parse.add_required(key="model", types="str", tags="models")
    workflow.parse.add_required(key="key_set_name", types="str", tags="models")
    workflow.parse.add_required(key="tester_adapter", types="str", choices=["claude", "pi"], tags="build")
    workflow.parse.add_required(key="tester_model", types="str", tags="build")
    workflow.parse.add_required(key="tester_key_set_name", types="str", tags="build")
    workflow.parse.add_required(key="hostname", types="str")
    workflow.parse.add_required(key="artifact_prefix", types="str")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.parse.add_required(key="repository_credential_set_name", types="str")
    workflow.parse.add_required(key="branch", types="str")
    workflow.add_script("config0-hub:::aws::ai-code-check", "checker")
    workflow.add_subworkflow("config0-hub:::aws::checked_build")
    workflow.init_variables()
    workflow.init_scripts()
    workflow.init_subworkflows()

    server = workflow.get_resource(resource_type="server", hostname=workflow.hostname,
                                   must_be_one=True, overlay_tfstate=False)[0]
    for mode, description in (("prepare", "Prepare post.mjs from the post limit in Zeeter.txt"),
                              ("correct", "Format post.mjs and report remaining type errors")):
        workflow.checker.run(display=True, timeout=600, human_description=description,
                             env_vars={"AI_CHECK_PATH": json.dumps(["preparation", "zeeter", mode]), "AI_MODE": mode,
                                       "AI_INSTANCE": server["instance_id"], "AI_BRANCH": workflow.branch,
                                       "AI_REPOSITORY": workflow.repository_url, "AI_SET_NAME": workflow.repository_credential_set_name})
    workflow.checked_build.insert(display=True, arguments={
        "hostname": workflow.hostname, "artifact_prefix": workflow.artifact_prefix, "branch": workflow.branch,
        "repository_url": workflow.repository_url, "repository_credential_set_name": workflow.repository_credential_set_name,
        **workflow.get_tagged_vars(tag="models"), "task": workflow.task + "\nRepair the supplied validator first. "
        "Test canPublish at the limit and one character beyond it, then use it for creation and edits. "
        "Rerun strict type checks and tests after each repair.", "check_mode": "types",
        **workflow.get_tagged_vars(tag="build"),
    }, human_description="Repair the file, build the app and recheck types and tests")
    return workflow.get_results()

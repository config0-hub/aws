"""Prepare, autocorrect, repair and recheck one file as part of building the app."""

import json


def run(wf):
    wf.run_timeout = 72000
    task = wf.required("task", types="str")
    wf.optional("builder_instructions", types="str", tags="build")
    wf.required("build_command", types="str", tags="build")
    wf.required("scenarios", types="str", tags="build")
    wf.required("adapter", types="str", choices=["claude", "pi"], tags="models")
    wf.required("model", types="str", tags="models")
    wf.required("key_set_name", types="str", tags="models")
    wf.required("tester_adapter", types="str", choices=["claude", "pi"], tags="build")
    wf.required("tester_model", types="str", tags="build")
    wf.required("tester_key_set_name", types="str", tags="build")
    hostname = wf.required("hostname", types="str")
    artifact_prefix = wf.required("artifact_prefix", types="str")
    repository_url = wf.required("repository_url", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    branch = wf.required("branch", types="str")

    wf.add_script("config0-hub:::aws::ai-code-check", "checker")
    wf.add_subworkflow("config0-hub:::aws::checked_build")

    server = wf.get_resource(resource_type="server", hostname=hostname,
                             must_be_one=True, overlay_tfstate=False)[0]
    for mode, description in (("prepare", "Prepare post.mjs from the post limit in Zeeter.txt"),
                              ("correct", "Format post.mjs and report remaining type errors")):
        wf.scripts.checker.run(display=True, timeout=600, human_description=description,
                               env_vars={"AI_CHECK_PATH": json.dumps(["preparation", "zeeter", mode]), "AI_MODE": mode,
                                         "AI_INSTANCE": server["instance_id"], "AI_BRANCH": branch,
                                         "AI_REPOSITORY": repository_url, "AI_SET_NAME": repository_credential_set_name})
    wf.workflows.checked_build.insert(display=True, arguments={
        "hostname": hostname, "artifact_prefix": artifact_prefix, "branch": branch,
        "repository_url": repository_url, "repository_credential_set_name": repository_credential_set_name,
        **wf.get_tagged_vars(tag="models"), "task": task + "\nRepair the supplied validator first. "
        "Test canPublish at the limit and one character beyond it, then use it for creation and edits. "
        "Rerun strict type checks and tests after each repair.", "check_mode": "types",
        **wf.get_tagged_vars(tag="build"),
    }, human_description="Repair the file, build the app and recheck types and tests")

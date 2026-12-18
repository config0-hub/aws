"""Prepare, autocorrect, repair and recheck one file as part of building the app."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
    stack.parse.add_optional(key="builder_instructions", types="str", tags="build")
    stack.parse.add_required(key="build_command", types="str", tags="build")
    stack.parse.add_required(key="scenarios", types="str", tags="build")
    stack.parse.add_required(key="adapter", types="str", choices=["claude", "pi"], tags="models")
    stack.parse.add_required(key="model", types="str", tags="models")
    stack.parse.add_required(key="key_set_name", types="str", tags="models")
    stack.parse.add_required(key="review_adapter", types="str", choices=["claude", "pi"], tags="models")
    stack.parse.add_required(key="review_model", types="str", tags="models")
    stack.parse.add_required(key="review_key_set_name", types="str", tags="models")
    stack.parse.add_required(key="tester_adapter", types="str", choices=["claude", "pi"], tags="build")
    stack.parse.add_required(key="tester_model", types="str", tags="build")
    stack.parse.add_required(key="tester_key_set_name", types="str", tags="build")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.parse.add_required(key="run_timeout", types="int")
    stack.add_script("config0-hub:::aws::ai-code-check", "checker")
    stack.add_script("config0-hub:::aws::require-ai-checks", "gate")
    stack.add_substack("config0-hub:::aws::checked_build")
    stack.init_variables()
    stack.init_scripts()
    stack.init_substacks()

    server = stack.get_resource(resource_type="server", hostname=stack.hostname,
                                must_be_one=True, overlay_tfstate=False)[0]
    for mode, description in (("prepare", "Prepare post.mjs from the post limit in Zeeter.txt"),
                              ("correct", "Format post.mjs and report remaining type errors")):
        stack.checker.run(display=True, timeout=600, human_description=description,
                          env_vars={"AI_CHECK_PATH": json.dumps(["preparation", "zeeter", mode]), "AI_MODE": mode,
                                    "AI_INSTANCE": server["instance_id"], "AI_BRANCH": stack.branch,
                                    "AI_REPOSITORY": stack.repository_url, "AI_SET_NAME": stack.repository_credential_set_name})
    stack.checked_build.insert(display=True, arguments={
        "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix, "branch": stack.branch,
        "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name,
        **stack.get_tagged_vars(tag="models"), "task": stack.task, "check_mode": "types",
        **stack.get_tagged_vars(tag="build"),
    }, human_description="Repair the file, build the app and recheck types and tests")
    stack.gate.run(display=True, timeout=120, human_description="Require build, code and browser checks to pass on the accepted head",
                   env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps(["build", "code", "scenarios"])})
    return stack.get_results()

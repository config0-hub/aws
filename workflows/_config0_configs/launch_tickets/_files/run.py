"""Record the epic, add one Run Workflow per open ticket at once, then wait for each ticket's run."""

import copy
import json
import time

import yaml


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="epic_key", types="list")
    workflow.parse.add_required(key="ticket_key", types="list")
    workflow.parse.add_required(key="owner", types="str")
    workflow.parse.add_required(key="wait_seconds", types="int")
    workflow.parse.add_required(key="ticket_config", types="dict")
    workflow.parse.add_optional(key="parent_ticket", types="str", default="")
    workflow.parse.add_optional(key="parent_run_id", types="str", default="")
    workflow.add_script("config0-hub:::aws::record-ticket", "record_ticket")
    workflow.add_script("config0-hub:::aws::add-run-definition", "start_run_definition")
    workflow.init_variables()
    workflow.init_scripts()

    epic = workflow.run_store.get(workflow.epic_key)
    if not epic:
        raise ValueError(f"No epic was read from Linear at {workflow.epic_key}")
    workflows = workflow.ticket_config.get("workflows") or {}
    if len(workflows) != 1:
        raise ValueError(f"ticket_config must name exactly one workflow, the one that works a ticket. It names {len(workflows)}")
    (name,) = workflows

    workflow.record_ticket.run(display=True, timeout=60, human_description="Record the epic's ticket",
                               env_vars={"TICKET_REF": epic["identifier"], "PARENT_TICKET": workflow.parent_ticket,
                                         "PARENT_RUN_ID": workflow.parent_run_id})

    # One deadline for every add and every wait. A run id ends in its own random part, so a second
    # start of the epic gives each ticket a new Run Workflow name.
    deadline = int(time.time()) + workflow.wait_seconds
    suffix = workflow.run_id.rsplit("_", 1)[-1]
    workflow.set_parallel()
    for ticket in epic["tickets"]:
        config = copy.deepcopy(workflow.ticket_config)
        arguments = config["workflows"][name].setdefault("arguments", {})
        arguments.update(ticket_ref=ticket["identifier"], parent_ticket=epic["identifier"],
                         parent_run_id=workflow.run_id)
        request = {"owner": workflow.owner, "run_definition_name": f"{ticket['identifier']}-{suffix}".lower(),
                   "yml_content": yaml.safe_dump(config, sort_keys=False), "family": epic["identifier"]}
        workflow.start_run_definition.run(
            display=True, retries=1, timeout=600,
            human_description=f"Add the Run Workflow for {ticket['identifier']}",
            env_vars={"RUN_DEFINITION_PATH": json.dumps([*workflow.ticket_key, ticket["identifier"]]),
                      "RUN_DEFINITION_DEADLINE": str(deadline), "RUN_DEFINITION_REQUEST": json.dumps(request)})
    workflow.unset_parallel()

    # A wait on a run that already closed returns at once, so waiting one after another costs no time.
    for ticket in epic["tickets"]:
        workflow.add_run_wait_order(run_definition_path=[*workflow.ticket_key, ticket["identifier"]],
                                    run_definition_deadline=deadline,
                                    human_description=f"Wait for the run of {ticket['identifier']}")
    return workflow.get_results()

"""Record the epic, add one Run Workflow per open ticket at once, then wait for each ticket's run."""

import copy
import json
import time

import yaml


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="epic_key", types="list")
    stack.parse.add_required(key="ticket_key", types="list")
    stack.parse.add_required(key="owner", types="str")
    stack.parse.add_required(key="wait_seconds", types="int")
    stack.parse.add_required(key="ticket_config", types="dict")
    stack.parse.add_optional(key="parent_ticket", types="str", default="")
    stack.parse.add_optional(key="parent_run_id", types="str", default="")
    stack.add_script("config0-hub:::aws::record-ticket", "record_ticket")
    stack.add_script("config0-hub:::aws::add-run-definition", "start_run_definition")
    stack.init_variables()
    stack.init_scripts()

    epic = stack.run_store.get(stack.epic_key)
    if not epic:
        raise ValueError(f"No epic was read from Linear at {stack.epic_key}")
    stacks = stack.ticket_config.get("stacks") or {}
    if len(stacks) != 1:
        raise ValueError(f"ticket_config must name exactly one stack, the one that works a ticket. It names {len(stacks)}")
    (name,) = stacks

    stack.record_ticket.run(display=True, timeout=60, human_description="Record the epic's ticket",
                            env_vars={"TICKET_REF": epic["identifier"], "PARENT_TICKET": stack.parent_ticket,
                                      "PARENT_RUN_ID": stack.parent_run_id})

    # One deadline for every add and every wait. A run id ends in its own random part, so a second
    # start of the epic gives each ticket a new Run Workflow name.
    deadline = int(time.time()) + stack.wait_seconds
    suffix = stack.run_id.rsplit("_", 1)[-1]
    stack.set_parallel()
    for ticket in epic["tickets"]:
        config = copy.deepcopy(stack.ticket_config)
        arguments = config["stacks"][name].setdefault("arguments", {})
        arguments.update(ticket_ref=ticket["identifier"], parent_ticket=epic["identifier"],
                         parent_run_id=stack.run_id)
        request = {"owner": stack.owner, "run_definition_name": f"{ticket['identifier']}-{suffix}".lower(),
                   "yml_content": yaml.safe_dump(config, sort_keys=False), "family": epic["identifier"]}
        stack.start_run_definition.run(
            display=True, retries=1, timeout=600,
            human_description=f"Add the Run Workflow for {ticket['identifier']}",
            env_vars={"RUN_DEFINITION_PATH": json.dumps([*stack.ticket_key, ticket["identifier"]]),
                      "RUN_DEFINITION_DEADLINE": str(deadline), "RUN_DEFINITION_REQUEST": json.dumps(request)})
    stack.unset_parallel()

    # A wait on a run that already closed returns at once, so waiting one after another costs no time.
    for ticket in epic["tickets"]:
        stack.add_run_wait_order(run_definition_path=[*stack.ticket_key, ticket["identifier"]],
                                 run_definition_deadline=deadline,
                                 human_description=f"Wait for the run of {ticket['identifier']}")
    return stack.get_results()

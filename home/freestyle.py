"""The same job with no path: the agent also chooses what to do next.

It has the same planner, rules and devices as the workflow. The difference is that
checking, asking and retrying are things it may do, not things that always happen.
Like the planner, this is a simulation with invented odds.
"""

import random

from home import agents, devices, rules
from home.models import ProposalInput


def run(home_id: str, rng: random.Random) -> list[str]:
    """Returns the steps taken, in the order they were taken."""
    steps = ["read_home"]
    state = devices.read(home_id)

    steps.append("propose")
    plan = agents.propose_plan(ProposalInput(state, 3, []), rng)

    if rng.random() < 0.8:  # usually remembers the rules
        steps.append("check")
        problems = rules.check(plan).problems
        if problems and rng.random() < 0.8:
            steps.append("propose")
            plan = agents.propose_plan(ProposalInput(state, 3, problems), rng)
    if rng.random() < 0.8:  # usually asks
        steps.append("approval")

    steps.append("secure_home")
    for action in plan:
        try:
            devices.apply(home_id, action, rng)
        except devices.DeviceOffline:
            if rng.random() < 0.8:  # usually tries again
                try:
                    devices.apply(home_id, action, rng)
                except devices.DeviceOffline:
                    pass
    return steps

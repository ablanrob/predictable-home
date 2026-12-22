"""Steps that touch the world: devices, the model, the current house rules.

Temporal records each result in the run's history. After a crash the workflow
reads the recorded result instead of doing the step again.
"""

from temporalio import activity
from temporalio.exceptions import ApplicationError

from home import agents, devices, rules
from home.models import Action, ApplyInput, GateResult, ProposalInput


@activity.defn
def read_home(home_id: str) -> dict[str, str]:
    return devices.read(home_id)


@activity.defn
def propose_plan(ask: ProposalInput) -> list[Action]:
    plan = agents.propose_plan(ask)
    activity.logger.info("agent proposed a plan with %d actions", len(plan))
    return plan


@activity.defn
def check_plan(actions: list[Action]) -> GateResult:
    # Pure code, yet still an activity: if the rules change while a run waits for
    # approval, that run keeps the verdict it was given.
    return rules.check(actions)


@activity.defn
def verify_home(home_id: str) -> list[str]:
    return rules.check_home(devices.read(home_id))


@activity.defn
def default_plan() -> list[Action]:
    return rules.DEFAULT_PLAN


@activity.defn
def apply_action(order: ApplyInput) -> None:
    try:
        devices.apply(order.home_id, order.action)
    except (devices.DeviceBroken, ValueError) as err:
        raise ApplicationError(str(err), type=type(err).__name__, non_retryable=True) from err


ALL = [read_home, propose_plan, check_plan, default_plan, apply_action, verify_home]

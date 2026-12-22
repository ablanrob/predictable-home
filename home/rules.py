"""House rules. Plain code, no model involved: same plan in, same verdict out."""

from home.models import Action, GateResult

ALLOWED_VALUES = {
    "lights": {"on", "off"},
    "water": {"open", "closed"},
    "front_door": {"locked", "unlocked"},
    "alarm": {"armed", "disarmed"},
    "fridge": {"on", "off"},
}
HEATING_RANGE = range(5, 26)

# What must be true in an empty house, whatever the plan says about the rest.
REQUIRED = {"water": "closed", "front_door": "locked", "alarm": "armed"}

# The alarm goes last, or it reports everyone who is still turning off lights.
ORDER = ["lights", "heating", "water", "front_door", "alarm"]

DEFAULT_PLAN = [
    Action("lights", "off"),
    Action("heating", "12"),
    Action("water", "closed"),
    Action("front_door", "locked"),
    Action("alarm", "armed"),
]


def is_valid_value(action: Action) -> bool:
    if action.device == "heating":
        return action.value.isdecimal() and int(action.value) in HEATING_RANGE
    return action.value in ALLOWED_VALUES.get(action.device, set())


def _unsafe(values: dict[str, str]) -> list[str]:
    """What is wrong with these values in an empty house."""
    problems = []
    heating = values.get("heating", "")
    if not heating.isdecimal() or not 7 <= int(heating) <= 16:
        problems.append("heating must be between 7 and 16")
    for device, value in REQUIRED.items():
        if values.get(device) != value:
            problems.append(f"{device} must be {value}")
    return problems


def check(actions: list[Action]) -> GateResult:
    """Is this plan acceptable? Asked before anything moves."""
    problems: list[str] = []
    planned: dict[str, str] = {}

    for action in actions:
        if not is_valid_value(action):
            problems.append(f"{action.device}={action.value} is not something this home can do")
        if action.device in planned:
            problems.append(f"{action.device} appears more than once")
        planned[action.device] = action.value

    if "fridge" in planned:
        problems.append("the fridge is off limits")
    problems += _unsafe(planned)

    ordered = sorted(actions, key=lambda a: ORDER.index(a.device) if a.device in ORDER else len(ORDER))
    return GateResult(problems=problems, actions=ordered)


def check_home(state: dict[str, str]) -> list[str]:
    """Is this house safe to leave? Asked of the house itself, not of the plan."""
    problems = _unsafe(state)
    if state.get("fridge") != "on":
        problems.append("fridge must be on")
    return problems

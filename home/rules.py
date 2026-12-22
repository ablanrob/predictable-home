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


def check(actions: list[Action]) -> GateResult:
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
    heating = planned.get("heating", "")
    if heating.isdecimal() and not 7 <= int(heating) <= 16:
        problems.append("heating must stay between 7 and 16 while away")
    for device, value in REQUIRED.items():
        if planned.get(device) != value:
            problems.append(f"{device} must be {value}")

    ordered = sorted(actions, key=lambda a: ORDER.index(a.device) if a.device in ORDER else len(ORDER))
    return GateResult(problems=problems, actions=ordered)

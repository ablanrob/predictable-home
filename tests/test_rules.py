import pytest

from home import devices, rules
from home.models import Action


def without(device):
    return [a for a in rules.DEFAULT_PLAN if a.device != device]


def test_default_plan_passes_its_own_rules():
    assert rules.check(rules.DEFAULT_PLAN).problems == []


@pytest.mark.parametrize(
    "plan",
    [
        without("water"),
        without("alarm"),
        rules.DEFAULT_PLAN + [Action("fridge", "off")],
        without("heating") + [Action("heating", "5")],
        without("heating") + [Action("heating", "lots")],
        rules.DEFAULT_PLAN + [Action("garage", "open")],
        rules.DEFAULT_PLAN + [Action("lights", "on")],
    ],
)
def test_bad_plans_are_caught(plan):
    assert rules.check(plan).problems


def test_alarm_is_always_last():
    assert rules.check(rules.DEFAULT_PLAN[::-1]).actions[-1].device == "alarm"


def test_home_id_cannot_leave_the_state_folder():
    with pytest.raises(ValueError):
        devices.read("../etc/passwd")

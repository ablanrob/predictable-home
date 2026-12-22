"""The probabilistic part.

`propose_plan` stands in for a model call so the demo needs no API key. It fakes
the one property that matters here: the same question can get different answers,
and some of them are bad. The odds are invented. To use a real model, replace the
body, keep the signature, and leave the checking to `rules.py`.
"""

import random

from home.models import Action, ProposalInput


def propose_plan(ask: ProposalInput, rng: random.Random | None = None) -> list[Action]:
    rng = rng or random.Random()
    # Being told what was wrong helps, but guarantees nothing.
    slip = 0.05 if ask.feedback else 0.25

    plan = [
        Action("lights", "off"),
        Action("heating", str(rng.randint(8, 15))),
        Action("water", "closed"),
        Action("front_door", "locked"),
        Action("alarm", "armed"),
    ]
    if rng.random() < slip:
        plan.append(Action("fridge", "off"))  # "to save energy"
    if rng.random() < slip:
        plan[1] = Action("heating", "5")  # frozen pipes
    if rng.random() < slip:
        plan = [a for a in plan if a.device != "water"]  # forgot
    rng.shuffle(plan)
    return plan

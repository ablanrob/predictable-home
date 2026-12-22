"""Ask for the same thing many times, with and without the path, and count.

    uv run python -m home.compare
"""

import argparse
import asyncio
import logging
import random
import uuid

from temporalio.testing import WorkflowEnvironment

from home import devices, freestyle
from home.models import AwayRequest
from home.rules import check_home
from home.worker import TASK_QUEUE, make_worker
from home.workflows import AwayPath


def is_safe(state: dict[str, str]) -> bool:
    return not check_home(state)


def checked_the_plan_it_used(steps: list[str]) -> bool:
    if "default_plan" in steps:
        return True  # written and reviewed by a person
    last_proposal = len(steps) - 1 - steps[::-1].index("propose")
    return steps[last_proposal + 1] == "check"


async def on_the_path(client, home_id: str) -> tuple[list[str], bool]:
    request = AwayRequest(home_id, nights=1, seconds_per_night=3600)
    path = await client.start_workflow(AwayPath.run, request, id=home_id, task_queue=TASK_QUEUE)
    while (await path.query(AwayPath.status))["stage"] != "approval":
        await asyncio.sleep(0.05)
    await path.execute_update(AwayPath.decide, True)
    while (await path.query(AwayPath.status))["stage"] in ("secure_home", "verify"):
        await asyncio.sleep(0.05)
    state = devices.read(home_id)  # the house while everyone is out
    await path.signal(AwayPath.back_early)
    return (await path.result()).stages, is_safe(state)


async def main() -> None:
    # Devices fail on purpose here, and each retry would log a full traceback.
    logging.getLogger("temporalio").setLevel(logging.ERROR)

    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=50)
    runs = parser.parse_args().runs
    batch = uuid.uuid4().hex[:8]

    free = []
    for i in range(runs):
        home_id = f"free-{batch}-{i}"
        steps = freestyle.run(home_id, random.Random(i))
        free.append((steps, is_safe(devices.read(home_id))))

    async with await WorkflowEnvironment.start_local() as env, make_worker(env.client):
        paths = await asyncio.gather(
            *(on_the_path(env.client, f"path-{batch}-{i}") for i in range(runs))
        )

    print(f"{runs} identical requests           freestyle   path")
    for label, holds in (
        ("checked the plan it used", lambda steps, safe: checked_the_plan_it_used(steps)),
        ("asked before acting", lambda steps, safe: "approval" in steps),
        ("left the home safe", lambda steps, safe: safe),
    ):
        counts = [sum(holds(*run) for run in side) for side in (free, paths)]
        print(f"{label:<30} {counts[0]:>9}   {counts[1]:>4}")


if __name__ == "__main__":
    asyncio.run(main())

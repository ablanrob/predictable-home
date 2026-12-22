import asyncio
import uuid

import pytest
from temporalio.client import WorkflowUpdateFailedError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer

from home import agents, devices, rules
from home.models import Action, AwayRequest
from home.worker import TASK_QUEUE, make_worker
from home.workflows import MAX_PROPOSALS, AwayPath


@pytest.fixture
async def client():
    async with await WorkflowEnvironment.start_local() as env:
        yield env.client


@pytest.fixture(autouse=True)
def steady_home(tmp_path, monkeypatch):
    monkeypatch.setattr(devices, "STATE_DIR", tmp_path)
    monkeypatch.setattr(devices, "FLAKINESS", 0.0)


@pytest.fixture
def model(monkeypatch):
    """A scripted model that counts its calls."""

    class Model:
        calls = 0
        plan = list(rules.DEFAULT_PLAN)

        def __call__(self, ask):
            self.calls += 1
            return self.plan

    fake = Model()
    monkeypatch.setattr(agents, "propose_plan", fake)
    return fake


async def start(client, **changes):
    home_id = f"test-{uuid.uuid4().hex[:8]}"
    request = AwayRequest(home_id, nights=1, **{"seconds_per_night": 0.5, **changes})
    path = await client.start_workflow(AwayPath.run, request, id=home_id, task_queue=TASK_QUEUE)
    return home_id, path


async def reach(path, stage):
    async with asyncio.timeout(20):
        while (await path.query(AwayPath.status))["stage"] != stage:
            await asyncio.sleep(0.05)


async def test_happy_path(client, model):
    async with make_worker(client):
        home_id, path = await start(client)
        await reach(path, "approval")
        assert devices.read(home_id) == devices.INITIAL_STATE  # nothing moves before approval
        await path.execute_update(AwayPath.decide, True)
        result = await path.result()
    assert result.outcome == "completed"
    after = devices.read(home_id)
    assert after["heating"] == "21" and after["water"] == "open"
    assert after["alarm"] == "armed" and after["front_door"] == "locked"


async def test_bad_agent_cannot_leave_the_path(client, model):
    model.plan = [Action("fridge", "off")]
    async with make_worker(client):
        _, path = await start(client)
        await reach(path, "approval")
        status = await path.query(AwayPath.status)
        await path.execute_update(AwayPath.decide, False)
        result = await path.result()
    assert model.calls == MAX_PROPOSALS
    assert status["used_default_plan"] and "alarm -> armed" in status["plan"]
    assert result.outcome == "declined"


async def test_silence_changes_nothing(client, model):
    async with make_worker(client):
        home_id, path = await start(client, approval_timeout_seconds=0.5)
        assert (await path.result()).outcome == "expired"
    assert devices.read(home_id) == devices.INITIAL_STATE


async def test_worker_can_disappear_mid_path(client, model):
    async with make_worker(client):
        _, path = await start(client)
        await reach(path, "approval")
    # No worker is running here. A new one picks the run up from its history.
    async with make_worker(client):
        await path.execute_update(AwayPath.decide, True)
        assert (await path.result()).outcome == "completed"
    assert model.calls == 1  # the agent was not asked again


async def test_broken_device_undoes_the_rest(client, model):
    async with make_worker(client):
        home_id, path = await start(client)
        await reach(path, "approval")
        broken = {**devices.INITIAL_STATE, "water": "broken"}
        devices.write(home_id, broken)
        await path.execute_update(AwayPath.decide, True)
        assert (await path.result()).outcome == "rolled_back"
    assert devices.read(home_id) == broken


async def test_device_that_only_says_it_worked_is_caught(client, model):
    async with make_worker(client):
        home_id, path = await start(client)
        await reach(path, "approval")
        stuck = {**devices.INITIAL_STATE, "stuck": "water"}
        devices.write(home_id, stuck)
        await path.execute_update(AwayPath.decide, True)
        result = await path.result()
    assert result.outcome == "rolled_back"
    assert result.problems == ["water must be closed"]
    assert "away" not in result.stages  # nobody left a house that wasn't safe
    assert devices.read(home_id) == stuck


async def test_cannot_approve_twice(client, model):
    async with make_worker(client):
        _, path = await start(client, seconds_per_night=60)
        await reach(path, "approval")
        await path.execute_update(AwayPath.decide, True)
        with pytest.raises(WorkflowUpdateFailedError):
            await path.execute_update(AwayPath.decide, False)
        await path.signal(AwayPath.back_early)
        assert (await path.result()).outcome == "completed"


async def test_history_replays_on_todays_code(client, model):
    """Keep real histories around and this tells you if an edit breaks trips in progress."""
    async with make_worker(client):
        _, path = await start(client)
        await reach(path, "approval")
        await path.execute_update(AwayPath.decide, True)
        await path.result()
    await Replayer(workflows=[AwayPath]).replay_workflow(await path.fetch_history())

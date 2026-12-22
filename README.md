# predictable-home

A very small home platform with one path: **"we're going away"**. It exists to show
one idea: a path can contain an unpredictable step, such as a model, and still be
predictable, as long as a workflow decides what happens around that step.

The house and the model are simulated, so you need no devices and no API key.
Workflows run on [Temporal](https://temporal.io).

## The path

```mermaid
flowchart LR
    ask([We're going away]) --> read[Read the home]
    read --> propose{{Agent proposes a plan}}
    propose --> check[Check house rules]
    check -- broken rules, up to 3 tries --> propose
    check -- still broken --> fallback[Use the default plan]
    check -- fine --> approve[/Someone approves/]
    fallback --> approve
    approve -- no, or no answer --> stop([Nothing changed])
    approve -- yes --> secure[Secure the home]
    secure --> verify[Look at the house again]
    secure -- device broken --> undo[Undo] --> back([Rolled back])
    verify -- not safe --> undo
    verify -- safe --> away[Wait, for days] --> welcome[Restore comfort] --> done([Completed])
```

The hexagon is the only step where the same input can give a different answer.
Everything else is ordinary code.

The rules are used twice: on the plan before anything moves, and on the house before
the trip starts. The first check stops a bad idea. The second stops a good idea that
didn't happen.

| Part of a path | Here | File |
| --- | --- | --- |
| Input | home and number of nights | `home/models.py` |
| Interface | a small command line | `home/cli.py` |
| Capability | the workflow, its steps, rules and agent | `home/workflows.py` and friends |
| Output | `completed`, `declined`, `expired` or `rolled_back` | `home/models.py` |

## Run it

You need [uv](https://docs.astral.sh/uv/) and the
[Temporal CLI](https://docs.temporal.io/cli).

```sh
uv sync
temporal server start-dev           # terminal 1, UI at http://localhost:8233
uv run python -m home.worker        # terminal 2
```

In a third terminal:

```sh
uv run python -m home.cli away --nights 3 --fast   # a night lasts 5 seconds
uv run python -m home.cli status                   # read the plan
uv run python -m home.cli approve
uv run python -m home.cli devices                  # the house while you're out
uv run python -m home.cli result
```

## Things to try

**Pull the plug.** Start a trip and stop the worker while it waits for approval.
Start the worker again and approve. The trip continues with the same plan, and the
agent is not asked twice.

**Break something.** While the trip waits for approval, set `"water": "broken"` in
`.home/my-home.json`, then approve. The steps already taken are undone.

**Make a device lie.** Same moment, same file, but add `"stuck": "water"` instead. The
valve now accepts every command and never closes. Every step succeeds, and the path
still refuses to call the house safe.

**Remove the path.** `home/freestyle.py` does the same job with the same agent,
rules and devices, but there the agent chooses the next step. Compare them:

```sh
uv run python -m home.compare
```

It counts, over 50 identical requests, how often the plan was checked, someone was
asked, and the home was left safe. The odds of the agent slipping are invented, so
the freestyle numbers are an illustration, not a measurement. What matters is where
the guarantee comes from: on the path it doesn't depend on those odds.

## Use a real model

Replace the body of `propose_plan` in `home/agents.py` and keep its signature. Read
the API key from an environment variable. The workflow needs no changes, because the
rules never trusted the agent in the first place.

## Tests

```sh
uv run pytest
```

The first run downloads a Temporal development server.

## What this is not

It is a teaching example. It has no login, no real devices, and approval is open to
anyone who can reach the server.

## License

[MIT-0](LICENSE): use, copy and change it freely, no attribution needed. It comes with
no warranty and is meant for learning, not for running a real home.

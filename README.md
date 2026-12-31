# Evolve the harness, not the model: telecom alarms

Haiku reads a burst of invented telecom alarms and returns the root cause, affected site and next
action as JSON. The model stays fixed. Only `harness/` changes. All sites and alarms are made up.

Needs Python 3.9 or later and Claude Code, signed in. Nothing to install.

    python smoke.py                          3-case test, run this first
    python generate.py --seed 7 --level 1    rebuild the 30 cases exactly
    python check_solvable.py                 prove each case has one answer
    python run.py practice --trials 3        ask Haiku the practice cases
    python score.py results/<file>.jsonl     score a run
    python -m unittest discover -s tests     test the scorer and generator

## The experiment

    python evolve.py start     starting scores; makes the cases harder while practice is above 80%
    python evolve.py rounds    3 rounds: Opus edits the harness, code keeps or discards each edit
    python evolve.py finish    held-out before and after in one sitting, then the table
    python evolve.py checks    50 fresh cases, a one-shot rewrite with no feedback, Opus as a reference

`results/` keeps every reply, every harness version and the exact text Opus was sent.

`PREREGISTRATION.md` holds the success rules, committed before any model run.

## Status

Difficulty level 4 is used, because Haiku scored above 80% on levels 1 to 3. The starting harness
scored 75.6% on practice. The full results will be added once every check has run.

## Source

The idea comes from
[Don't Train the Model, Evolve the Harness](https://huggingface.co/spaces/joelniklaus/harness-optimization)
by Joel Niklaus. This is an independent, much smaller test of it.

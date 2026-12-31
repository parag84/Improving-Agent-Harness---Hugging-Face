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

`PREREGISTRATION.md` holds the success rules, committed before any model run.

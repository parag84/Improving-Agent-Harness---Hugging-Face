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
    python publish.py                        check results for private details, then commit and push

## The experiment

    python evolve.py start     starting scores; makes the cases harder while practice is above 80%
    python evolve.py rounds    3 rounds: Opus edits the harness, code keeps or discards each edit
    python evolve.py finish    held-out before and after in one sitting, then the table
    python evolve.py checks    50 fresh cases, a one-shot rewrite with no feedback, Opus as a reference

`results/` keeps every reply, every harness version and the exact text Opus was sent.

`PREREGISTRATION.md` holds the success rules, committed before any model run, and the later additions.

## Results

One rewrite of the instructions by Opus, guided by practice mistakes, took Haiku from 78.0% to 100.0%
on cases the loop never saw. The model did not change.

| Haiku | Starting harness | Final harness | Gain | Noise |
|---|---|---|---|---|
| Practice, 20 cases | 75.6% | 100.0% | +24.4 | 6.0 |
| Held-out, 10 cases | 78.0% | 100.0% | +22.0 | 4.0 |
| Fresh, 50 cases | 74.9% | 100.0% | +25.1 | 1.5 |

A rewrite by Opus with no feedback scored 78.7% on held-out. Opus itself, with the starting harness,
scored 93.3%. The full tables are in `results/before-after.md` and `results/checks.md`.

**Read this with care:**

- About 17 of the 22 held-out points come from the next action. The starting harness did not state the
  rules for choosing one. The loop learned them from practice answers, so this shows supplied knowledge
  more than better reasoning.
- One of the 3 planned rounds ran, because no practice mistakes were left after it.
- Levels 1 to 3 were too easy (91.7%, 85.0%, 87.2%), so level 4 was used.
- The success rules had additions after the first scores were seen, including the way noise is measured.
  `PREREGISTRATION.md` says what was known each time. The result is the same under the first version.
  `results/checks.md` calls them "rules fixed in advance", which leaves out those additions.
- All cases come from one generator. Nothing here shows results on a real network.

## Second, harder experiment

`experiment-2/` asks a harder question: can feedback recover working rules that nobody wrote down? It has
20 sites, several overlapping faults, three separate loops and 100 held-out cases. The result is compared
with a full rulebook. `experiment-2/RULES.md` holds its success rules and every change made to them.

| Haiku, 100 held-out cases | Score | All faults right |
|---|---|---|
| Starting harness | 59.2% | 4.0% |
| Rewrite by Opus without feedback | 61.1% | 2.5% |
| Full rulebook | 98.8% | 93.5% |
| Three loops with feedback | 99.8%, 99.5%, 99.0% | 99.0%, 96.5%, 94.0% |

The average gain is 40.2 points (95% range 35.8 to 45.0), and 39.3 points on a network that no practice
case used. Full tables are in `experiment-2/results/summary.md`.

**Read this with care:**

- The loops found most of the unwritten rules, but not all. Instead of the 45 C limit for overheating they
  learned a pattern in these invented cases, which could fail elsewhere.
- The first change in each loop did almost all the work. Second changes added 2.4 and 0.8 points on practice.
- The order of urgency was not part of the main score, and one loop got it right in only 55.0% of cases.
- A first pilot gave Haiku every rule from the start. It scored 95.8% to 98.5%, so this does not show that
  feedback improves reasoning once every rule is given.

    python experiment-2/evolve.py try        3 cases, to check it works
    python experiment-2/evolve.py pilot      find a fair difficulty on throwaway cases
    python publish.py                        put the difficulty and the rules on record
    python experiment-2/evolve.py full       everything else; run it again to resume
    python experiment-2/solve.py             prove 4,800 generated cases each have one answer
    python -m unittest discover -s experiment-2/tests

## Source

The idea comes from
[Don't Train the Model, Evolve the Harness](https://huggingface.co/spaces/joelniklaus/harness-optimization)
by Joel Niklaus. This is an independent, much smaller test of it.

## Portfolio page

`portfolio/` is the web page that explains the second experiment. `python portfolio/build_data.py` works out its
figures from the raw replies, and `python portfolio/test_page.py` checks the page against them.

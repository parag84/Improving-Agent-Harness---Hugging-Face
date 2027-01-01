"""python -m unittest discover -s experiment-2/tests"""
import json, os, random, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import evolve, generate, score, solve


def says(*faults):
    return json.dumps({"faults": [dict(zip(("cause", "location", "action", "evidence"), f)) for f in faults]})


POWER = ("power_failure", "KEL", "dispatch_generator", ["A001"])
CUT = ("fibre_cut", "R40", "reroute_traffic", ["A002", "A003"])
ANSWER = [dict(zip(("cause", "location", "action", "evidence"), f)) for f in (POWER, CUT)]


class Cases(unittest.TestCase):
    def test_every_case_is_solved_from_the_text(self):
        for level in generate.LEVELS:
            for net in generate.NETWORKS:
                for case, answer in generate.build("test", level, 30, net).values():
                    self.assertTrue(solve.agrees(generate.text(case), answer))

    def test_same_seed_same_cases_and_other_sets_differ(self):
        self.assertEqual(generate.build("a", 2, 5), generate.build("a", 2, 5))
        sets = evolve.build_sets(2)
        texts = [generate.text(c) for s in sets.values() for c, _ in s.values()]
        self.assertEqual((len(texts), len(set(texts))), (160, 160))

    def test_same_cases_in_every_new_python_process(self):
        code = "import evolve, generate; print([evolve.fingerprint(evolve.build_sets(n)) for n in generate.LEVELS], evolve.fingerprint({n: evolve.pilot_cases(n) for n in generate.LEVELS}))"
        seen = {subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": h}, capture_output=True, text=True, check=True).stdout
                for h in ("1", "2", "3")}
        self.assertEqual(len(seen), 1)

    def test_a_case_without_its_date_cannot_be_solved(self):
        case, _ = next(iter(generate.build("test", 3, 1).values()))
        with self.assertRaises(TypeError):
            solve.solve(generate.text(case).replace(f"ALARMS on {case['date']}", "ALARMS"))

    def test_text_never_shows_the_answer(self):
        for case, _ in generate.build("test", 4, 20).values():
            self.assertFalse([w for w in generate.CAUSES + ["side_effects", "dispatch_"] if w in generate.text(case)])


class Scorer(unittest.TestCase):
    def test_marks(self):
        full = score.mark(says(POWER, CUT), ANSWER)
        self.assertEqual((full["score"], full["right"], full["order"], full["evidence"]), (1, 1, 1, 1))
        turned = score.mark(says(CUT, POWER), ANSWER)
        self.assertEqual((turned["score"], turned["right"], turned["order"]), (1, 1, 0))
        self.assertAlmostEqual(score.mark(says(POWER), ANSWER)["score"], 2 / 3)
        self.assertAlmostEqual(score.mark(says(POWER, CUT, ("congestion", "ARD", "x", [])), ANSWER)["score"], 4 / 5)
        self.assertAlmostEqual(score.mark(says(POWER, POWER), ANSWER)["score"], 1 / 2)
        self.assertAlmostEqual(score.mark(says(("overheating",) + POWER[1:], CUT), ANSWER)["score"], 5 / 6)
        self.assertEqual(score.mark(says(POWER[:3] + (["A001", "A009"],), CUT), ANSWER)["evidence"], 0)
        self.assertEqual((score.mark(says(), [])["score"], score.mark(says(POWER), [])["score"], score.mark("none", [])["score"]), (1, 0, 0))

    def test_reads_the_last_answer_after_working(self):
        self.assertEqual(score.parse('First {"faults": [{"a": 1}]} then {x} so\n```json\n{"faults": []}\n```'), [])
        self.assertIsNone(score.parse('{"faults": "none"}'))

    def test_clear_places_count_and_unclear_ones_do_not(self):
        self.assertEqual([score.place(x) for x in ("cable route R58", "CAX Caxmere", "R58", "R58 or R40", None)], ["R58", "CAX", "R58", "R58 or R40", "None"])
        self.assertEqual(score.mark(says(POWER, ("fibre_cut", "Route R40") + CUT[2:]), ANSWER)["score"], 1)

    def test_failed_calls_are_never_scored(self):
        with self.assertRaises(ValueError):
            score.by_case([{"case": "a", "error": "x"}], {"a": []})

    def test_interval(self):
        flat = score.interval({str(i): 0.1 for i in range(50)})
        self.assertAlmostEqual(flat["low"], 0.1)
        rng = random.Random(3)
        noise = score.interval({str(i): rng.gauss(0, .3) for i in range(100)})
        self.assertTrue(noise["low"] < 0 < noise["high"] and 0.08 < noise["high"] - noise["low"] < 0.16)


class WholeRun(unittest.TestCase):
    """Stand-in for Claude: Haiku is right more often for each 'STEP' in its instructions."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for d in ("harness", "rulebook"):
            shutil.copytree(ROOT / d, self.tmp / d)
        self.rules, self.unfair = (ROOT / "rulebook" / "instructions.md").read_text().strip(), False
        self.truth, self.sent, self.calls, self.fail_at, self.steps = {}, [], 0, None, True
        for s in [evolve.pilot_cases(n) for n in generate.LEVELS] + [x for n in generate.LEVELS for x in evolve.build_sets(n).values()]:
            self.truth.update({generate.text(c): a for c, a in s.values()})
        for p in (mock.patch.object(evolve, "HERE", self.tmp), mock.patch.object(evolve, "RESULTS", self.tmp / "results"),
                  mock.patch.object(evolve, "PAUSE", 0), mock.patch.object(evolve, "claude", lambda: "x"), mock.patch("builtins.print"),
                  mock.patch.object(evolve.first_experiment, "ask", self.ask)):
            p.start(); self.addCleanup(p.stop)
        self.git("init", "-q")

    def git(self, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.tmp, check=True, capture_output=True)

    def ask(self, exe, model, harness, prompt, timeout=0):
        self.calls += 1
        if self.fail_at and self.calls >= self.fail_at:
            return {"error": "usage limit reached"}
        base = {"seconds": 1, "models": [model], "usage": {}, "cost_usd": 0.001}
        if prompt not in self.truth:
            self.sent.append(prompt)
            now = prompt.split("\n\nEARLIER ROUNDS")[0].removeprefix("CURRENT INSTRUCTIONS\n\n")
            if "EARLIER ROUNDS" not in prompt:
                now += "\nBe careful."
            elif len(self.sent) == 2:
                now += "\nLook at KEL first."
            else:
                now += "\nSTEP" if self.steps else f"\nHint {len(self.sent)}."
            return {**base, "reply": json.dumps({"reason": "r", "instructions": now})}
        chance = 0.45 + 0.2 * harness.count("STEP")
        if harness == self.rules:
            chance = 0.5 if self.unfair else 1
        good = random.random() < chance
        a = self.truth[prompt]
        return {**base, "reply": json.dumps({"faults": a if good else [{"cause": "congestion", "location": "ZZZ", "action": "x"}]})}

    def through_pilot(self):
        random.seed(5)
        evolve.pilot()
        with self.assertRaises(SystemExit):
            evolve.full()                       # the rules are not on record yet
        self.git("add", "-A"); self.git("commit", "-qm", "rules")

    def test_stops_resumes_and_reports_a_real_gain(self):
        self.through_pilot()
        self.fail_at = self.calls + 700
        with self.assertRaises(SystemExit):
            evolve.full()
        self.fail_at = None
        evolve.full()
        state = json.loads((self.tmp / "results" / "experiment.json").read_text())
        self.assertEqual(state["verdict"]["result"], "SUPPORTED")
        self.assertTrue(state["verdict"]["feedback_matters"] and state["verdict"]["repeated_improvement"])
        self.assertIn("names the site KEL", str(state["loops"]))
        for f in (self.tmp / "results" / "replies").glob("*.jsonl"):
            rows = [json.loads(l) for l in f.read_text().splitlines()]
            self.assertEqual(len(rows), len({(r["case"], r["trial"]) for r in rows}))
            self.assertFalse([r for r in rows if "error" in r])
        sets = evolve.build_sets(state["level"])
        secret = [generate.text(c) for k in ("hidden", "heldout") for c, _ in sets[k].values()]
        self.assertTrue(any(generate.text(c) in p for c, _ in sets["shown"].values() for p in self.sent))
        self.assertFalse([1 for s in secret + [self.rules] for p in self.sent if s in p])
        self.assertTrue(0.5 < state["verdict"]["gap_closed"] <= 1)
        before = self.calls
        evolve.full()                           # a finished run asks nothing again
        self.assertEqual(self.calls, before)

    def test_pilot_stops_if_the_rulebook_does_badly(self):
        self.unfair = True
        evolve.pilot()
        with self.assertRaises(SystemExit):
            evolve.full()

    def test_no_real_gain_is_not_called_supported(self):
        self.steps = False
        self.through_pilot()
        evolve.full()
        state = json.loads((self.tmp / "results" / "experiment.json").read_text())
        self.assertNotEqual(state["verdict"]["result"], "SUPPORTED")


if __name__ == "__main__":
    unittest.main()

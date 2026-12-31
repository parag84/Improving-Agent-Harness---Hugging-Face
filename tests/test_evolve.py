"""Runs the whole experiment against a stand-in for Claude, in a copy of the project."""
import json, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import check_solvable, evolve, generate, run, score

GOOD = "Return root_cause, affected_site, next_action. SMARTER"
COPIED = GOOD + " If Eskerlow is down, send the fibre crew."


class Loop(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        shutil.copytree(ROOT / "harness", self.tmp / "harness")
        self.data = generate.build(7, 1, {"practice": 4, "heldout": 2})
        generate.write(self.data, self.tmp)
        self.truth = {run.case_text(c): a for rows in self.data.values() for c, a in rows}
        self.ideas, self.sent = [], []
        for target, value in [(run, {"HERE": self.tmp}), (score, {"HERE": self.tmp}),
                              (evolve, {"HERE": self.tmp, "LOG": self.tmp / "results" / "experiment.json",
                                        "VERSIONS": self.tmp / "results" / "harness-versions"})]:
            for k, v in value.items():
                p = mock.patch.object(target, k, v); p.start(); self.addCleanup(p.stop)
        for p in (mock.patch.object(run, "ask", self.ask), mock.patch("builtins.print"),
                  mock.patch.object(run.shutil, "which", lambda _: sys.executable)):
            p.start(); self.addCleanup(p.stop)

    def ask(self, claude, model, harness, prompt, timeout=120):
        base = {"seconds": 0, "models": [model], "usage": {}}
        if model == evolve.OPUS:
            self.sent.append(harness + prompt)
            return {**base, "reply": json.dumps({"reason": "r", "instructions": self.ideas.pop(0)})}
        a = dict(self.truth[prompt])
        if "SMARTER" not in harness:
            a["next_action"] = "none"
        return {**base, "reply": json.dumps(a)}

    def test_keeps_a_gain_rejects_a_copy_and_reports(self):
        evolve.start()
        self.ideas = [COPIED, GOOD]
        evolve.rounds()   # round 3 has nothing left to fix
        s = json.loads(evolve.LOG.read_text())
        self.assertAlmostEqual(s["best_score"], 1)
        self.assertEqual([r["kept"] for r in s["rounds"]], [False, True])
        self.assertIn("names the site", s["rounds"][0]["rejected"])
        evolve.finish()
        self.assertIn("| Score | 66.7% | 100.0% | 66.7% | 100.0% |", (self.tmp / "results" / "before-after.md").read_text())
        self.assertIn("SMARTER", (self.tmp / "harness" / "instructions.md").read_text())

    def test_no_gain_is_discarded_and_said_so(self):
        evolve.start()
        self.ideas = ["root_cause affected_site next_action v%d" % i for i in range(3)]
        evolve.rounds(); evolve.finish()
        s = json.loads(evolve.LOG.read_text())
        self.assertEqual([r["kept"] for r in s["rounds"]], [False] * 3)
        self.assertIn("No change was kept", (self.tmp / "results" / "before-after.md").read_text())

    def test_opus_never_sees_heldout(self):
        evolve.start()
        self.ideas = ["root_cause affected_site next_action v%d" % i for i in range(3)]
        evolve.rounds()
        text = "\n".join(self.sent)
        for case, _ in self.data["heldout"]:
            self.assertNotIn(run.case_text(case), text)
        self.assertNotIn("heldout", text)
        self.assertIn(run.case_text(self.data["practice"][0][0]), text)

    def test_easy_cases_stop_before_heldout(self):
        (self.tmp / "harness" / "instructions.md").write_text(GOOD)
        evolve.start()
        self.assertFalse(evolve.LOG.exists())
        self.assertFalse(list((self.tmp / "results").glob("*heldout*")))

    def test_changed_heldout_is_caught(self):
        evolve.start()
        (self.tmp / "answers" / "heldout.json").write_text("{}")
        with self.assertRaises(SystemExit):
            evolve.finish()


if __name__ == "__main__":
    unittest.main()

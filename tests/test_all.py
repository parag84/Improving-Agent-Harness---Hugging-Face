import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import check_solvable, generate, run, score

A = {"root_cause": "link_cut", "affected_site": "ESK", "next_action": "dispatch_fibre_crew"}
row = lambda reply: {"case": "p01", "reply": reply}


class Scorer(unittest.TestCase):
    def s(self, *replies):
        return score.score([row(r) for r in replies], {"p01": A})

    def test_right(self):
        self.assertEqual((self.s(json.dumps(A))["score"], self.s(json.dumps(A))["all_three"]), (1, 1))

    def test_fenced_json_is_accepted(self):
        self.assertEqual(self.s("```json\n" + json.dumps(A) + "\n```")["score"], 1)

    def test_partly_right(self):
        r = self.s(json.dumps({**A, "next_action": "reroute_traffic"}))
        self.assertAlmostEqual(r["score"], 2 / 3)
        self.assertEqual((r["all_three"], r["next_action"], r["root_cause"]), (0, 0, 1))

    def test_wrong(self):
        self.assertEqual(self.s('{"root_cause":"congestion","affected_site":"BRK","next_action":"add_capacity"}')["score"], 0)

    def test_not_json(self):
        for bad in ["It is a link cut at ESK.", "", "[1]", "Answer: " + json.dumps(A)]:
            r = self.s(bad)
            self.assertEqual((r["score"], r["not_json"]), (0, 1), bad)

    def test_missing_field_and_average(self):
        self.assertAlmostEqual(self.s('{"root_cause":"link_cut"}', json.dumps(A))["score"], 2 / 3)

    def test_noise_comes_from_repeats_even_when_the_averages_match(self):
        right, wrong = json.dumps(A), "no"
        rows = [{"case": c, "reply": r} for c, rs in (("p01", [right, wrong]), ("p02", [wrong, right])) for r in rs]
        var = score.spread(rows, {"p01": A, "p02": A})   # each case varies by 0.5, and 0.5 * 2 / 2**2 = 0.25
        self.assertAlmostEqual(var, 0.25)
        self.assertAlmostEqual(score.margin(var, 2, var, 2), 1.0)
        self.assertEqual(score.spread([{"case": "p01", "reply": right}] * 3, {"p01": A}), 0)

    def test_failed_calls_are_refused(self):
        with self.assertRaises(ValueError):
            score.score([{"case": "p01", "error": "not signed in"}], {"p01": A})


class Cases(unittest.TestCase):
    def test_balance_and_solvable_at_every_level(self):
        for level in (1, 2, 3, 4, 5):
            data = generate.build(7, level, {"practice": 4, "heldout": 2})
            self.assertEqual([len(data["practice"]), len(data["heldout"])], [20, 10])
            for split, n in (("practice", 4), ("heldout", 2)):
                causes = [a["root_cause"] for _, a in data[split]]
                self.assertTrue(all(causes.count(f) == n for f in generate.FAULTS))
                for case, a in data[split]:
                    self.assertEqual(check_solvable.solve(case), [tuple(a[f] for f in score.FIELDS)])

    def test_same_seed_gives_same_cases(self):
        want = {"practice": 4, "heldout": 2}
        self.assertEqual(generate.build(7, 1, want), generate.build(7, 1, want))

    def test_prompt_holds_no_answer_labels(self):
        labels = generate.FAULTS + [a for pair in generate.ACTIONS.values() for a in pair]
        for f in (ROOT / "cases").rglob("*.json"):
            text = f.read_text(encoding="utf-8")
            self.assertFalse([l for l in labels if l in text + run.case_text(json.loads(text))], f)


if __name__ == "__main__":
    unittest.main()

import json, re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data  # noqa: E402

PAGE = (ROOT / "portfolio/index.html").read_text(encoding="utf-8")


class Portfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = build_data.build()

    def test_data_file_is_up_to_date(self):
        saved = (ROOT / "portfolio/data.js").read_text(encoding="utf-8")
        self.assertEqual(json.loads(saved[len("const DATA = "):].rstrip(";\n")), json.loads(json.dumps(self.data)))

    def test_every_figure_in_the_text_matches_the_raw_replies(self):
        found = re.findall(r'data-v="([\w.]+)">([^<]+)<', PAGE)
        self.assertGreater(len(found), 6)
        for path, shown in found:
            value = self.data
            for part in path.split("."):
                value = value[part]
            self.assertEqual(float(shown.replace(",", "")), value, path)
        self.assertEqual(round(self.data["loopsMean"]), 99)
        self.assertEqual(round(self.data["runs"]["start"]["score"]), 59)
        runs = self.data["runs"]
        self.assertEqual(round(runs["loop1"]["score"] - runs["opus"]["score"]), 23)
        self.assertEqual((runs["loop1"]["invented"], runs["loop1"]["wrong"], runs["loop1"]["missed"]), (0, 0, 2))
        self.assertEqual(self.data["case"]["busy"], 20)
        self.assertEqual([round(sum(v) / 100, 1) for v in (self.data["cases"]["start"], self.data["cases"]["loop1"])], [59.2, 99.8])
        for k in ("loop1", "loop2", "loop3"):
            self.assertEqual(self.data["runs"][k]["invented"] + self.data["runs"][k]["generator"], 0)

    def test_first_round_figures_and_quotes_match_the_files(self):
        loop = ROOT / "experiment-2/results/harness"
        sent = (loop / "loop1-round1/sent-to-opus.txt").read_text(encoding="utf-8")
        for line in ("MISTAKES IN 160 PRACTICE REPLIES", "not there: 293", "wrong action: 112", "missed a real fault: 6", "12 OF THE 40"):
            self.assertIn(line, sent)
        flat = lambda t: " ".join(t.replace("_", " ").split())
        books = [flat((loop / f"loop1-round{n}/instructions.md").read_text(encoding="utf-8")) for n in (1, 2)]
        for late, quote in re.findall(r'<p class="new( late)?">(.*?)</p>', PAGE):
            quote = quote.lstrip("…")
            self.assertIn(quote, books[1])
            self.assertEqual(quote in books[0], not late)
        first = flat((ROOT / "experiment-2/harness/instructions.md").read_text(encoding="utf-8"))
        for quote in re.findall(r'<p class="old[^"]*">(.*?)</p>', PAGE):
            for sentence in quote.split(". "):
                self.assertIn(sentence, first)
        self.assertIn("The right answers follow consistent unwritten rules.", (loop / "loop1-round1/opus-reply.json").read_text(encoding="utf-8"))
        self.assertEqual(self.data["words"]["round1"], 1003)
        self.assertEqual(self.data["practice"], [[58.8, 97.6, 100.0], [58.8, 100.0], [58.8, 99.2, 100.0]])


if __name__ == "__main__":
    unittest.main()

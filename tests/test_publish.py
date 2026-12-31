import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import publish


class Scan(unittest.TestCase):
    def test_finds_each_kind(self):
        for text in [r"cannot open C:\Users\someone\x", r'"C:\\Users\\someone"', "C:/Users/someone", "/home/someone/x",
                     "mail a.b@example.com", "id 6294d187-1514-4963-a30f-d245a25aa6af", "session_01TQz9xDXRMkJy4mFLyp9xBk",
                     "key sk-ant-abc", "by JSMITH1", "at Bigcorp"]:
            self.assertEqual(len(publish.scan([("f", "ok\n" + text)], {"jsmith1", "Bigcorp"})), 1, text)

    def test_never_repeats_the_private_text(self):
        self.assertNotIn("jsmith1", publish.scan([("f", "jsmith1")], {"jsmith1"})[0])

    def test_plain_results_pass(self):
        text = '{"at": "2026-12-31T21:00:00+00:00", "harness": "b8937b06050e", "models": ["claude-haiku-5-5"], "usage": {"input_tokens": 9}}'
        self.assertEqual(publish.scan([("f", text)], {"jsmith1"}), [])


if __name__ == "__main__":
    unittest.main()

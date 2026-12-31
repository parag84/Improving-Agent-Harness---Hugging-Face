"""One command for the 3-case test: python smoke.py
Checks the cases and scorer, asks Haiku 3 practice cases, scores them, saves a report."""
import json, platform, subprocess, sys
from pathlib import Path
import run, score

HERE = Path(__file__).resolve().parent
CASES = ["p07", "p10", "p15"]

for cmd in (["check_solvable.py", str(HERE)], ["-m", "unittest", "discover", "-s", "tests"]):
    p = subprocess.run([sys.executable, *cmd], cwd=HERE, capture_output=True, text=True)
    print((p.stdout + p.stderr).strip().splitlines()[-1])
    if p.returncode:
        sys.exit(p.stdout + p.stderr)
rows, answers = score.load(run.run("practice", CASES, 1, name="smoke"))
lines = [f"3-CASE TEST, Python {platform.python_version()}, {rows[0]['claude_code']}, harness {rows[0]['harness']}"]
for r in rows:
    u = r["usage"]
    lines += ["", f"{r['case']}  model {', '.join(r['models'])}  {r['seconds']} s  tokens in "
              f"{sum(u.get(k) or 0 for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))}, out {u.get('output_tokens')}",
              f"  Haiku:  {' '.join(r['reply'].split())}", f"  Answer: {json.dumps(answers[r['case']])}",
              f"  Right:  {sum(score.marks(r['reply'], answers[r['case']]))} of 3"]
report = "\n".join(lines + ["", score.show(score.score(rows, answers))])
(HERE / "results" / "smoke-report.txt").write_text(report, encoding="utf-8")
print("\n" + report + "\n\nPaste everything from '3-CASE TEST' down into the thread.")

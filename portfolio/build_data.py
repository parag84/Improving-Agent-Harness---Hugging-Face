"""Works out every figure on the page from the raw replies and writes data.js: python portfolio/build_data.py"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent / "experiment-2"
sys.path.insert(0, str(EXP))
import score  # noqa: E402

RUNS = {"start": "start", "loop1": "loop1", "loop2": "loop2", "loop3": "loop3",
        "nofeedback": "no-feedback", "rulebook": "rulebook", "opus": "opus"}
SHOWN_CASE = "h009"


def read(name):
    return (EXP / name).read_text(encoding="utf-8")


def mistakes(rows, answers):
    """Counts each mistake, matching reported faults to real ones exactly as score.mark does."""
    n = {"invented": 0, "wrong": 0, "missed": 0, "generator": 0}
    for r in rows:
        left = score.parse(r["reply"]) or []
        for want in answers[r["case"]]:
            best = max(left, key=lambda g: score.credit(want, g), default=None)
            if best is None or not score.credit(want, best):
                n["missed"] += 1
                continue
            left.remove(best)
            n["wrong"] += score.credit(want, best) < 1
            n["generator"] += best.get("action") == "dispatch_generator" != want["action"]
        n["invented"] += len(left)
    return n


def explorer(rows, answers):
    """For each of the 100 cases: the right answer, and each setup's average score and first answer."""
    short = lambda faults: [[f.get("cause"), f.get("location"), f.get("action")] for f in faults or []]
    marks = {k: score.by_case(rs, answers) for k, rs in rows.items()}
    first = {k: {r["case"]: r["reply"] for r in rs if r["trial"] == 1} for k, rs in rows.items()}
    return [{"id": c, "answer": short(answers[c]),
             "runs": {k: [round(100 * marks[k][c]["score"]), short(score.parse(first[k][c]))] for k in rows}}
            for c in sorted(answers)]


def build():
    answers = json.loads(read("answers/heldout.json"))
    rows = {k: [json.loads(x) for x in read(f"results/replies/final-{f}.jsonl").splitlines()] for k, f in RUNS.items()}
    runs = {}
    for k, rs in rows.items():
        marks = score.by_case(rs, answers)
        runs[k] = {"score": round(100 * score.mean(marks), 1), "right": round(100 * score.mean(marks, "right"), 1),
                   "order": round(100 * score.mean(marks, "order"), 1), "answers": len(rs), **mistakes(rs, answers)}
    exp = json.loads(read("results/experiment.json"))
    practice = [[round(100 * l["rounds"][0]["had"], 1)] + [round(100 * r["score"], 1) for r in l["rounds"]] for l in exp["loops"]]
    case = next(c for c in read("cases/heldout.txt").split("===== ") if c.startswith(SHOWN_CASE))
    reply = lambda k: score.parse(next(r["reply"] for r in rows[k] if r["case"] == SHOWN_CASE and r["trial"] == 1))
    marks = {k: round(100 * score.by_case(rows[k], answers)[SHOWN_CASE]["score"]) for k in ("start", "loop1", "loop2", "loop3")}
    words = lambda f: len(read(f).split())
    loops = [runs[f"loop{i}"]["score"] for i in (1, 2, 3)]
    v = exp["verdict"]["average"]
    sites = {}
    for line in read("cases/heldout.txt").splitlines():
        if line.startswith("Sites: "):
            sites.update(x.split(" ", 1) for x in line[7:].split(", "))
    return {
        "sites": sites, "cases": explorer(rows, answers),
        "runs": runs, "practice": practice,
        "words": {"start": words("harness/instructions.md"), "round1": words("results/harness/loop1-round1/instructions.md"), "loop1": words("results/harness/loop1-round2/instructions.md")},
        "gain": {k: round(100 * v[k], 1) for k in ("gain", "low", "high")},
        "loopsMean": round(sum(loops) / 3, 1),
        "case": {"id": SHOWN_CASE, "marks": marks, "log": case[case.index("OPERATIONS LOG"):].strip(),
                 "answer": [{p: f[p] for p in score.PARTS} for f in answers[SHOWN_CASE]],
                 "before": [{p: f[p] for p in score.PARTS} for f in reply("start")],
                 "after": [{p: f[p] for p in score.PARTS} for f in reply("loop1")]},
    }


if __name__ == "__main__":
    text = "const DATA = " + json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + ";\n"
    (HERE / "data.js").write_text(text, encoding="utf-8", newline="\n")
    print(len(text))

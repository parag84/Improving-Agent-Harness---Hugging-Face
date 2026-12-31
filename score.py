"""Score a results file in plain code. python score.py results/<file>.jsonl"""
import json, math, re, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ["root_cause", "affected_site", "next_action"]


def parse(reply):
    """The whole reply must be one JSON object. A ```json fence around it is accepted."""
    m = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", reply, re.S)
    try:
        got = json.loads(m[1] if m else reply)
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def marks(reply, answer):
    got = parse(reply) or {}
    return [got.get(f) == answer[f] for f in FIELDS]


def score(rows, answers):
    if not rows or any("error" in r for r in rows):
        raise ValueError("This run is empty or has failed calls, so it cannot be scored.")
    table = [marks(r["reply"], answers[r["case"]]) for r in rows]
    n = len(table)
    out = {f: sum(t[i] for t in table) / n for i, f in enumerate(FIELDS)}
    out["score"] = sum(sum(t) for t in table) / (3 * n)
    out["all_three"] = sum(all(t) for t in table) / n
    out["not_json"] = sum(parse(r["reply"]) is None for r in rows)
    out["runs"] = n
    return out


def misses(rows, answers):
    """One line per kind of mistake: case, field, right answer, what Haiku said, how often."""
    seen = {}
    for r in rows:
        got, want = parse(r["reply"]) or {}, answers[r["case"]]
        for f in FIELDS:
            if got.get(f) != want[f]:
                k = f"{r['case']} ({want['root_cause']} at {want['affected_site']}) {f}: wanted {want[f]}, got {got.get(f)}"
                seen[k] = seen.get(k, 0) + 1
    return [f"{k}, {n} of {sum(r['case'] == k[:3] for r in rows)}" for k, n in sorted(seen.items())]


def spread(rows, answers):
    """How much one trial of this set wobbles: the variance of its score, from repeats of each case."""
    by_case = {}
    for r in rows:
        by_case.setdefault(r["case"], []).append(sum(marks(r["reply"], answers[r["case"]])) / 3)
    return sum(statistics.variance(v) for v in by_case.values()) / len(by_case) ** 2


def margin(var_a, trials_a, var_b, trials_b):
    """Two standard errors of the difference between two scorings. A gain must be larger than this."""
    return 2 * math.sqrt(var_a / trials_a + var_b / trials_b)


def load(path):
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l]
    answers = json.loads((HERE / "answers" / f"{rows[0]['split']}.json").read_text(encoding="utf-8")) if rows else {}
    return rows, answers


def show(s):
    return "\n".join([f"Runs scored       {s['runs']}", f"Cause right       {s['root_cause']:.1%}",
                      f"Site right        {s['affected_site']:.1%}", f"Action right      {s['next_action']:.1%}",
                      f"Score             {s['score']:.1%}", f"All three right   {s['all_three']:.1%}",
                      f"Not valid JSON    {s['not_json']}"])


if __name__ == "__main__":
    print(show(score(*load(sys.argv[1]))))

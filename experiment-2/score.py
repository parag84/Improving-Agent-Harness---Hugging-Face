"""Score replies in plain code. No model judges another model."""
import json, random, re

PARTS = ("cause", "location", "action")


def parse(reply):
    """The last JSON object in the reply that has a list of faults. Working shown before it is allowed."""
    found, decoder, i = None, json.JSONDecoder(), reply.find("{")
    while i >= 0:
        try:
            got, end = decoder.raw_decode(reply, i)
        except ValueError:
            end = i + 1
        else:
            if isinstance(got, dict) and isinstance(got.get("faults"), list) and all(isinstance(f, dict) for f in got["faults"]):
                found = got["faults"]
        i = reply.find("{", end)
    return [{**f, "location": place(f.get("location"))} for f in found] if found is not None else None


def place(said):
    """'cable route R58' and 'CAX Caxmere' name one place clearly, so they count as R58 and CAX."""
    ids = set(re.findall(r"\b(?:R\d+|[A-Z]{3})\b", str(said)))
    return ids.pop() if len(ids) == 1 else str(said)


def credit(want, got):
    """A third each for cause, location and action, but nothing unless the location is right."""
    return sum(want[p] == got.get(p) for p in PARTS) / 3 if want["location"] == got.get("location") else 0


def mark(reply, answer):
    """score = 2 x credit / (real faults + reported faults), so a missed fault and an invented one both cost."""
    got = parse(reply)
    if got is None:
        return {"score": 0, "right": 0, "order": 0, "evidence": 0, "unreadable": 1}
    if len(got) > 20:
        return {"score": 0, "right": 0, "order": 0, "evidence": 0, "unreadable": 0}
    left, total, proof = list(range(len(got))), 0, []
    for want in answer:             # each location appears once in an answer, so the best match is simple
        best = max(left, key=lambda i: credit(want, got[i]), default=None)
        if best is not None and credit(want, got[best]):
            left.remove(best)
            total += credit(want, got[best])
            cited = got[best].get("evidence")
            cited = {str(x) for x in cited} if isinstance(cited, list) else set()
            proof.append(bool(cited & set(want["evidence"])) and cited <= set(want["evidence"]))
        else:
            proof.append(False)
    n = len(answer) + len(got)
    s = 2 * total / n if n else 1
    right = len(got) == len(answer) and total > len(answer) - 1e-9
    order = right and [g.get("location") for g in got] == [w["location"] for w in answer]
    return {"score": s, "right": int(right), "order": int(order), "evidence": int(right and all(proof)), "unreadable": 0}


def by_case(rows, answers):
    """Mean marks per case over its repeats. Failed calls are never scored."""
    if not rows or any("reply" not in r for r in rows):
        raise ValueError("This run is empty or has failed calls, so it cannot be scored.")
    cases = {}
    for r in rows:
        cases.setdefault(r["case"], []).append(mark(r["reply"], answers[r["case"]]))
    return {c: {k: sum(m[k] for m in ms) / len(ms) for k in ms[0]} for c, ms in sorted(cases.items())}


def mean(cases, key="score", only=None):
    values = [m[key] for c, m in cases.items() if only is None or c in only]
    return sum(values) / len(values)


def gains(after, before, only=None):
    """Score change for each case. after may be several runs, which are averaged case by case."""
    after = after if isinstance(after, list) else [after]
    return {c: sum(a[c]["score"] for a in after) / len(after) - before[c]["score"] for c in before if only is None or c in only}


def interval(change, groups=None, draws=10000):
    """95% range of the average change, by drawing the cases again 10,000 times within each network."""
    rng = random.Random(1)
    groups = groups or [list(change)]
    pools = [[change[c] for c in g if c in change] for g in groups]
    pools = [p for p in pools if p]
    n = sum(map(len, pools))
    means = sorted(sum(sum(rng.choices(p, k=len(p))) for p in pools) / n for _ in range(draws))
    return {"gain": sum(change.values()) / len(change), "low": means[int(draws * .025)], "high": means[int(draws * .975) - 1]}

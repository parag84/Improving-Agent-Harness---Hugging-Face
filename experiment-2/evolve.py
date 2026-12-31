"""The harder experiment. Run from the project folder, in this order:

python experiment-2/evolve.py try      3 cases, to check it works and to estimate the time and cost
python experiment-2/evolve.py pilot    find the difficulty on throwaway cases
python publish.py                      put the difficulty and the rules on record
python experiment-2/evolve.py full     starting scores, three loops, final test, summary

Every answer is saved as it arrives. If a step stops, run the same command again and it carries on.
Opus gets text only. It never sees the full rulebook, a hidden practice case, a held-out case or any of their scores.
"""
import hashlib, json, math, random, shutil, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
import generate, score, solve
import run as first_experiment

HAIKU, OPUS = "claude-haiku-5-5", "claude-opus-5-6"
RESULTS = HERE / "results"
LOOPS, ROUNDS, SHOWN_TO_OPUS = 3, 5, 12
START_TRIALS, TRIALS, WORKERS = 4, 2, 6
LOW, HIGH, CEILING, FIRST_LEVEL = 0.20, 0.80, 0.90, 3
SEED = 21
FORMAT = """Keep the final answer format exactly: one JSON object with a "faults" list, where each fault has
"cause", "location", "action" and "evidence". Working may come before it, but the JSON must come last.

Reply with one JSON object and nothing else:
{"reason": "what goes wrong and why this change should fix it", "instructions": "the full new instructions"}"""
ROLE = """You improve the instructions given to a small, fixed model that diagnoses telecom alarm storms.
The operations team follows its own rules, and not all of them are in the instructions. Work out what
is missing from the right answers. You see the current instructions, some practice cases the model got
wrong with the right answers, and what earlier rounds tried. Make ONE focused change that should help on unseen cases of the same kind, on this
network or another. You may change how the model works through a case, not only the wording.
State general methods. Never name a site or refer to a particular case.
""" + FORMAT
NO_FEEDBACK = """You improve the instructions given to a small, fixed model that diagnoses telecom alarm storms.
The operations team follows its own rules, and not all of them are in the instructions. You see only the
current instructions. Rewrite them to work as well as you can on unseen cases. You may
change how the model works through a case, not only the wording.
""" + FORMAT


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data, indent=1), encoding="utf-8", newline="\n")


def claude():
    return shutil.which("claude") or sys.exit("Claude Code was not found. Check that 'claude --version' works in this terminal.")


def answers_for(cases, trials, harness, name, model=HAIKU):
    """Ask every case, saving each reply as it arrives. Replies already saved are not asked again."""
    log, digest = RESULTS / "replies" / f"{name}.jsonl", hashlib.sha256(harness.encode()).hexdigest()[:12]
    log.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l] if log.exists() else []
    texts = {c: generate.text(case) for c, (case, _) in cases.items()}
    for r in rows:
        if r["harness"] != digest or r["asked_model"] != model or r["case_hash"] != hashlib.sha256(texts[r["case"]].encode()).hexdigest()[:12]:
            sys.exit(f"{log.name} holds replies to other cases or instructions. Move the results folder away to begin again.")
    have = {(r["case"], r["trial"]) for r in rows}
    jobs = [(c, t) for t in range(1, trials + 1) for c in cases if (c, t) not in have]
    exe, failed = claude(), []

    def one(job):
        cid, trial = job
        if len(failed) >= 4:                # several calls failed, so stop asking
            return None
        got = first_experiment.ask(exe, model, harness, texts[cid], timeout=400)
        if "error" in got:
            time.sleep(PAUSE)
            got = {**first_experiment.ask(exe, model, harness, texts[cid], timeout=400), "retried": True}
        return {"case": cid, "trial": trial, "asked_model": model, "harness": digest,
                "case_hash": hashlib.sha256(texts[cid].encode()).hexdigest()[:12],
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **got}

    done = 0
    if jobs:
        print(f"{name}: {len(jobs)} calls to {model}" + (f", {len(rows)} already saved" if rows else ""), flush=True)
    with log.open("a", encoding="utf-8", newline="\n") as out, ThreadPoolExecutor(WORKERS) as pool:
        waiting = [pool.submit(one, j) for j in jobs]
        for w in as_completed(waiting):
            row = w.result()
            if row is None:
                continue
            if "error" in row:              # shown here, never saved, and never scored as a wrong answer
                failed.append(row["error"])
                continue
            out.write(json.dumps(row) + "\n")
            out.flush()
            rows.append(row)
            done += 1
            if done % 20 == 0 or done == len(jobs):
                print(f"  {done} of {len(jobs)}", flush=True)
    if failed:
        sys.exit(f"\nSTOPPED: {len(failed)} calls failed. Everything else is saved. Last message:\n  {failed[-1]}\n"
                 "Run the same command again to carry on. If it is a usage limit, wait until it resets.")
    return rows


PAUSE = 10


def measure(cases, trials, harness, name, model=HAIKU):
    rows = answers_for(cases, trials, harness, name, model)
    got = score.by_case(rows, {c: a for c, (_, a) in cases.items()})
    print(f"  {name}: score {score.mean(got):.1%}, fully right {score.mean(got, 'right'):.1%}\n", flush=True)
    return got


def start_harness():
    return (HERE / "harness" / "instructions.md").read_text(encoding="utf-8").strip()


def rulebook():
    """Every rule, written by the people who made the cases. Shows the best score to expect. Never sent to Opus as a hint."""
    return (HERE / "rulebook" / "instructions.md").read_text(encoding="utf-8").strip()


def pilot_cases(level):
    return generate.build(f"pilot-{SEED}", level, 40, prefix="t")


def try_out():
    cases = dict(list(generate.build(f"try-{SEED}", 2, 10, prefix="x").items())[:3])
    (RESULTS / "replies" / "try.jsonl").unlink(missing_ok=True)      # always a fresh check
    rows = answers_for(cases, 1, start_harness(), "try")
    for r in rows:
        right = cases[r["case"]][1]
        print(f"\n{r['case']}  score {score.mark(r['reply'], right)['score']:.0%}\n  right: " +
              ("; ".join(f"{a['cause']} {a['location']} {a['action']}" for a in right) or "no real fault"))
        got = score.parse(r["reply"])
        print("  Haiku: " + ("unreadable reply" if got is None else "; ".join(f"{g.get('cause')} {g.get('location')} {g.get('action')}" for g in got) or "no real fault"))
    seconds, cost = statistics.mean(r["seconds"] for r in rows), statistics.mean(r["cost_usd"] or 0 for r in rows)
    print(f"\nThe calls work. {seconds:.0f} s and ${cost:.4f} per Haiku call.\n"
          f"About 3,300 Haiku calls at most: {3300 * seconds / WORKERS / 3600:.1f} hours and ${3300 * cost:.2f}, plus about 120 Opus calls.\n"
          "Next: python experiment-2/evolve.py pilot")


def pilot():
    """Level 3 first, then harder or easier, until the starting harness scores 20% to 80%. Then the rulebook must reach 90%,
    which shows that the cases are fair to Haiku."""
    note, tried, level = RESULTS / "pilot.json", {}, FIRST_LEVEL
    while level in generate.LEVELS and level not in tried:
        s = measure(pilot_cases(level), 1, start_harness(), f"pilot-level{level}")
        tried[level] = score.mean(s)
        if LOW <= tried[level] <= HIGH:
            break
        level += 1 if tried[level] > HIGH else -1
    pick = min(tried, key=lambda n: (not LOW <= tried[n] <= HIGH, abs(tried[n] - (LOW + HIGH) / 2)))
    ok = LOW <= tried[pick] <= HIGH
    best = score.mean(measure(pilot_cases(pick), 1, rulebook(), f"pilot-level{pick}-rulebook")) if ok else None
    write(note, {"scores": {str(k): v for k, v in tried.items()}, "level": pick, "rulebook": best, "in_range": ok and best >= CEILING})
    print("Pilot scores: " + ", ".join(f"level {k} {v:.1%}" for k, v in tried.items()))
    if not ok:
        print(f"STOPPED: no level gave a starting score from {LOW:.0%} to {HIGH:.0%}. Paste this output before going on.")
    elif best < CEILING:
        print(f"STOPPED: even the full rulebook scored only {best:.1%}, so the cases may be unfair. Paste this output before going on.")
    else:
        seconds = statistics.mean(json.loads(l)["seconds"] for l in (RESULTS / "replies" / f"pilot-level{pick}.jsonl").read_text(encoding="utf-8").splitlines())
        print(f"The full rulebook scored {best:.1%}. At {seconds:.0f} s per call, the full run takes up to about {3240 * seconds / WORKERS / 3600:.1f} hours.")
        print(f"DONE: level {pick} is used. Next: python publish.py, then python experiment-2/evolve.py full")


def build_sets(level):
    practice = generate.build(f"practice-{SEED}", level, 60, prefix="p")
    ids = list(practice)
    held = {**generate.build(f"heldout-{SEED}", level, 50, prefix="h"), **generate.build(f"heldout-{SEED}", level, 50, "second", prefix="n")}
    return {"shown": {c: practice[c] for c in ids[:40]}, "hidden": {c: practice[c] for c in ids[40:]}, "heldout": held}


def fingerprint(sets):
    return {k: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest() for k, v in sets.items()}


def begin():
    """Fix the cases and note the commit that holds the rules, before any practice or held-out call."""
    note = RESULTS / "pilot.json"
    if not note.exists() or not read(note)["in_range"]:
        sys.exit("Run 'python experiment-2/evolve.py pilot' first. It has to find a fair difficulty.")
    git = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout.strip()
    if git("status", "--porcelain", "--", "."):
        sys.exit("The rules and the pilot result must be on record first. Run: python publish.py")
    level = read(note)["level"]
    sets = build_sets(level)
    for name, cases in sets.items():
        if not all(solve.agrees(generate.text(c), a) for c, a in cases.values()):
            sys.exit("A case has no single answer. Nothing was run.")
        write(HERE / "cases" / f"{name}.txt", "\n\n".join(f"===== {i}\n{generate.text(c)}" for i, (c, _) in cases.items()) + "\n")
        write(HERE / "answers" / f"{name}.json", {i: a for i, (_, a) in cases.items()})
    return {"level": level, "rules_commit": git("rev-parse", "HEAD"), "begun": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "fingerprints": fingerprint(sets), "loops": [{"rounds": [], "done": False} for _ in range(LOOPS)]}


def suggestion(role, prompt, folder):
    """Ask Opus for new instructions. The reply is saved, so a restart does not ask again."""
    saved = folder / "opus-reply.json"
    write(folder / "sent-to-opus.txt", role + "\n\n=====\n\n" + prompt)
    if not saved.exists():
        got = first_experiment.ask(claude(), OPUS, role, prompt, timeout=1200)
        if "error" in got:
            sys.exit(f"\nSTOPPED: Opus did not answer: {got['error']}\nRun the same command again to carry on.")
        write(saved, got)
    reply, at = read(saved)["reply"], 0
    while (at := reply.find("{", at)) >= 0:
        try:
            idea = json.JSONDecoder().raw_decode(reply, at)[0]
        except ValueError:
            at += 1
            continue
        if isinstance(idea, dict) and isinstance(idea.get("instructions"), str):
            return idea["instructions"].strip(), str(idea.get("reason"))
        at += 1
    return "", None


def problem_with(text, current):
    if not text:
        return "the reply held no instructions"
    if text == current:
        return "the instructions did not change"
    words = [w for w in ['"faults"', '"evidence"', *generate.CAUSES] if w not in text]
    if words:
        return f"it lost {words[0]}"
    for net in generate.NETWORKS:
        for sid, name in generate.network(net)["names"].items():
            if f" {sid} " in f" {''.join(c if c.isalnum() else ' ' for c in text)} " or name in text:
                return f"it names the site {sid}"
    return None


def lesson(cases, rows, current, history, tag):
    """What Opus is sent: a count of mistakes on the shown cases and a random dozen of them in full."""
    wrong, kinds = {}, {"missed a real fault": 0, "reported a fault that is not there": 0, "wrong cause": 0, "wrong action": 0, "unreadable reply": 0}
    for r in sorted(rows, key=lambda r: (r["case"], r["trial"])):
        answer, got = cases[r["case"]][1], score.parse(r["reply"])
        if score.mark(r["reply"], answer)["right"]:
            continue
        wrong.setdefault(r["case"], r["reply"])
        if got is None:
            kinds["unreadable reply"] += 1
            continue
        said, want = {str(g.get("location")): g for g in got}, {a["location"]: a for a in answer}
        kinds["missed a real fault"] += len(set(want) - set(said))
        kinds["reported a fault that is not there"] += len(set(said) - set(want))
        for w in set(want) & set(said):
            kinds["wrong cause"] += want[w]["cause"] != said[w].get("cause")
            kinds["wrong action"] += want[w]["cause"] == said[w].get("cause") and want[w]["action"] != said[w].get("action")
    if not wrong:
        return None
    picked = random.Random(tag).sample(sorted(wrong), min(SHOWN_TO_OPUS, len(wrong)))
    parts = ["CURRENT INSTRUCTIONS", current, "EARLIER ROUNDS\n" + (json.dumps(history, indent=1) if history else "None"),
             f"MISTAKES IN {len(rows)} PRACTICE REPLIES\n" + "\n".join(f"{k}: {v}" for k, v in kinds.items()),
             f"{len(picked)} OF THE {len(wrong)} PRACTICE CASES WITH MISTAKES"]
    for c in picked:
        case, answer = cases[c]
        reply = wrong[c] if len(wrong[c]) <= 4000 else "[start left out] " + wrong[c][-4000:]
        right = [{k: a[k] for k in ("cause", "location", "action", "evidence")} for a in answer]
        parts.append(f"{generate.text(case)}\n\nTHE MODEL'S REPLY\n{reply}\n\nRIGHT ANSWER\n{json.dumps({'faults': right})}")
    return "\n\n".join(parts)


def worth_keeping(new, old, hidden):
    """Better on the shown cases, better on the hidden ones, and by more than one standard error on all 60."""
    change = score.gains(new, old)
    on = lambda ids: statistics.mean(change[c] for c in ids)
    shown = [c for c in change if c not in hidden]
    error = statistics.stdev(change.values()) / math.sqrt(len(change))
    out = {"shown_gain": on(shown), "hidden_gain": on(hidden), "gain": on(change), "standard_error": error}
    out["kept"] = out["shown_gain"] > 1e-9 and out["hidden_gain"] > 1e-9 and out["gain"] > error + 1e-9
    return out


def improve(state, sets, n):
    loop, practice = state["loops"][n - 1], {**sets["shown"], **sets["hidden"]}
    name, best = "start-practice", start_harness()
    for r in loop["rounds"]:
        if r["kept"]:
            name, best = r["replies"], (RESULTS / "harness" / r["replies"] / "instructions.md").read_text(encoding="utf-8").strip()
    trials = START_TRIALS if name == "start-practice" else TRIALS
    while len(loop["rounds"]) < ROUNDS:
        k = len(loop["rounds"]) + 1
        tag, rows = f"loop{n}-round{k}", answers_for(practice, trials, best, name)
        old = score.by_case(rows, {c: a for c, (_, a) in practice.items()})
        history = [{f: r.get(f) for f in ("round", "reason", "kept", "rejected")} for r in loop["rounds"]]
        prompt = lesson(sets["shown"], [r for r in rows if r["case"] in sets["shown"]], best, history, tag)
        if prompt is None:
            print(f"Loop {n}: no mistakes are left on the shown cases.\n")
            break
        print(f"LOOP {n}, ROUND {k}: asking Opus for one change", flush=True)
        folder = RESULTS / "harness" / tag
        text, reason = suggestion(ROLE, prompt, folder)
        entry = {"round": k, "replies": tag, "reason": reason, "kept": False, "rejected": problem_with(text, best)}
        if entry["rejected"]:
            print(f"  Rejected without a run: {entry['rejected']}\n")
        else:
            write(folder / "instructions.md", text + "\n")
            new = measure(practice, TRIALS, text, tag)
            entry.update(worth_keeping(new, old, set(sets["hidden"])), score=score.mean(new), had=score.mean(old))
            print(f"  {'KEPT' if entry['kept'] else 'DISCARDED'}: {entry['had']:.1%} to {entry['score']:.1%} on practice\n", flush=True)
            if entry["kept"]:
                name, best, trials = tag, text, TRIALS
        loop["rounds"].append(entry)
        write(RESULTS / "experiment.json", state)
    loop.update(done=True, final=name)
    write(RESULTS / "experiment.json", state)
    return best


def verdict(start, loops, plain, full, state):
    groups = [[c for c in start if c[0] == "h"], [c for c in start if c[0] == "n"]]
    look = lambda after, before, only=None: score.interval(score.gains(after, before, only), groups)
    out = {"average": look(loops, start), "each_loop": [look(l, start) for l in loops], "first_network": look(loops, start, groups[0]),
           "new_network": look(loops, start, groups[1]), "against_no_feedback": look(loops, plain),
           "no_feedback": look(plain, start), "rulebook": look(full, start), "changes_kept": [sum(r["kept"] for r in l["rounds"]) for l in state["loops"]]}
    if out["average"]["low"] > 0 and sum(l["low"] > 0 for l in out["each_loop"]) >= 2 and out["new_network"]["low"] > 0:
        out["result"] = "SUPPORTED"
    else:
        out["result"] = "NOT SUPPORTED" if out["average"]["gain"] <= 0 else "UNCLEAR"
    room = out["rulebook"]["gain"]
    out["gap_closed"] = out["average"]["gain"] / room if room > 0 else None
    out["feedback_matters"] = out["against_no_feedback"]["low"] > 0
    out["repeated_improvement"] = sum(k >= 2 for k in out["changes_kept"]) >= 2
    return out


def full():
    note = RESULTS / "experiment.json"
    state = read(note) if note.exists() else begin()
    write(note, state)
    sets = build_sets(state["level"])
    if fingerprint(sets) != state["fingerprints"]:
        sys.exit("The cases changed since the start, so the comparison would not be fair.")
    practice = {**sets["shown"], **sets["hidden"]}
    first = measure(practice, START_TRIALS, start_harness(), "start-practice")
    finals = [improve(state, sets, n) for n in range(1, LOOPS + 1)]
    folder = RESULTS / "harness" / "no-feedback"
    plain, _ = suggestion(NO_FEEDBACK, "CURRENT INSTRUCTIONS\n\n" + start_harness(), folder)
    fault = problem_with(plain, start_harness())
    if fault:
        sys.exit(f"The rewrite without feedback cannot be used: {fault}. Paste this message before going on.")
    write(folder / "instructions.md", plain + "\n")

    print("FINAL TEST on 100 held-out cases\n")
    held = sets["heldout"]
    start = measure(held, TRIALS, start_harness(), "final-start")
    loops = [measure(held, TRIALS, text, f"final-loop{n}") if text != start_harness() else start for n, text in enumerate(finals, 1)]
    bare = measure(held, TRIALS, plain, "final-no-feedback")
    opus = measure(held, 1, start_harness(), "final-opus", OPUS)
    whole = measure(held, TRIALS, rulebook(), "final-rulebook")
    v = state["verdict"] = verdict(start, loops, bare, whole, state)
    write(note, state)

    pct = lambda x: f"{x:.1%}"
    rng = lambda g: f"{g['gain'] * 100:+.1f} points (95% range {g['low'] * 100:+.1f} to {g['high'] * 100:+.1f})"
    second = [c for c in held if c[0] == "n"]
    line = lambda label, g: f"| {label} | {pct(score.mean(g))} | {pct(score.mean(g, only=[c for c in held if c[0] == 'h']))} | {pct(score.mean(g, only=second))} | " + \
        " | ".join(pct(score.mean(g, k)) for k in ("right", "order", "evidence")) + " |"
    out = [f"Difficulty level {state['level']}. Haiku's starting score on practice was {pct(score.mean(first))}.", "",
           "| 100 held-out cases | Score | Same network | New network | All faults right | Also in order | Also right evidence |", "|---|---|---|---|---|---|---|",
           line("Haiku, starting harness", start)] + [line(f"Haiku, loop {n}", g) for n, g in enumerate(loops, 1)] + \
          [line("Haiku, rewrite without feedback", bare), line("Haiku, full rulebook", whole), line("Opus, starting harness", opus), "",
           "| Loop | Changes kept | Rounds run | Held-out gain |", "|---|---|---|---|"]
    out += [f"| {n} | {v['changes_kept'][n - 1]} | {len(state['loops'][n - 1]['rounds'])} | {rng(v['each_loop'][n - 1])} |" for n in range(1, LOOPS + 1)]
    out += ["", f"Average gain of the loops: {rng(v['average'])}.", f"On the new network: {rng(v['new_network'])}.",
            f"Loops against the rewrite without feedback: {rng(v['against_no_feedback'])}.",
            f"Share of the gap to the full rulebook that the loops closed: {'none to close' if v['gap_closed'] is None else format(v['gap_closed'], '.0%')}.", "",
            f"Main claim: {v['result']}", f"Feedback matters: {'YES' if v['feedback_matters'] else 'NOT SHOWN'}",
            f"Improves over several rounds: {'YES' if v['repeated_improvement'] else 'NOT SHOWN'}"]
    write(RESULTS / "summary.md", "\n".join(out) + "\n")
    print("\n".join(out) + "\n\nNext: python publish.py")


if __name__ == "__main__":
    steps = {"try": try_out, "pilot": pilot, "full": full}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]]()

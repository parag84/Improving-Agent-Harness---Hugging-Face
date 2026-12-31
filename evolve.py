"""The experiment itself. Run the steps in order:

python evolve.py start    score the starting harness on practice, raising the difficulty while it is
                          above 80%, then again for noise, then held-out
python evolve.py rounds   3 rounds: Opus edits the harness, plain code keeps or discards the edit
python evolve.py finish   score the starting and final harness on held-out in one sitting
python evolve.py checks   50 fresh cases, a one-shot rewrite with no feedback, and Opus as a reference

Opus gets text only: the current harness, practice failures and practice history. It has no tools,
and the rounds step never opens a held-out case, answer or score.
"""
import hashlib, json, re, shutil, sys
from datetime import datetime
from pathlib import Path
import check_solvable, generate, run, score

HERE = Path(__file__).resolve().parent
OPUS = "claude-opus-5-6"
LOG, VERSIONS = HERE / "results" / "experiment.json", HERE / "results" / "harness-versions"
ROUNDS, PRACTICE_TRIALS, HELDOUT_TRIALS, LIMIT = 3, 3, 5, 0.80
SEED, LEVELS = 7, (1, 2, 3, 4, 5)
ROLE = """You improve the instructions given to a small, fixed model that diagnoses telecom alarm bursts.
You see its current instructions, the practice cases it got wrong with the right answers, and what
earlier rounds tried. Make ONE focused change that should help on unseen cases of the same kind.
State general rules. Never name a site, quote an alarm line or refer to a particular case, because
the change will be judged on cases you have not seen. Keep the required JSON output format.

Reply with one JSON object and nothing else:
{"reason": "what goes wrong and why this change should fix it", "instructions": "the full new instructions"}"""

ONE_SHOT = """You improve the instructions given to a small, fixed model that diagnoses telecom alarm bursts.
You see only its current instructions. Rewrite them to work as well as you can on unseen cases.
State general rules. Keep the required JSON output format.

Reply with one JSON object and nothing else:
{"reason": "what you changed and why", "instructions": "the full new instructions"}"""
FRESH_SEED, FRESH_TRIALS, REFERENCE_TRIALS = 5031, 3, 3


def save(state):
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(state, indent=1), encoding="utf-8")


def load_state(step):
    if not LOG.exists():
        sys.exit(f"Run 'python evolve.py start' before '{step}'.")
    return json.loads(LOG.read_text(encoding="utf-8"))


def fingerprint(split):
    files = sorted((HERE / "cases" / split).glob("*.json")) + [HERE / "answers" / f"{split}.json"]
    return hashlib.sha256("".join(f.read_text(encoding="utf-8") for f in files).encode()).hexdigest()


def measure(split, trials, folder, name, model=run.MODEL):
    path = run.run(split, None, trials, folder, name, model)
    rows, answers = score.load(path)
    s = score.score(rows, answers)
    print(f"{name} on {split}: score {s['score']:.1%}, all three right {s['all_three']:.1%}\n")
    return {"file": path.name, **s}


def keep_version(folder, text):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "instructions.md").write_text(text.strip() + "\n", encoding="utf-8")
    return str(folder.relative_to(HERE))


def failures(files):
    """Practice mistakes only, worst case first."""
    wrong = {}
    for f in files:
        rows, answers = score.load(HERE / "results" / f)
        if rows[0]["split"] != "practice":
            raise ValueError("Only practice results may be shown to Opus.")
        for r in rows:
            if not all(score.marks(r["reply"], answers[r["case"]])):
                wrong.setdefault(r["case"], []).append(r["reply"])
    blocks = []
    for cid in sorted(wrong, key=lambda c: (-len(wrong[c]), c)):
        case = json.loads((HERE / "cases" / "practice" / f"{cid}.json").read_text(encoding="utf-8"))
        blocks.append(f"{run.case_text(case)}\n\nWRONG REPLIES\n" + "\n".join(wrong[cid]) +
                      f"\n\nRIGHT ANSWER\n{json.dumps(answers[cid])}")
    return blocks


def problem_with(text, current):
    """Reject a harness that is unchanged, off-format or copied from a practice case."""
    if text.strip() == current.strip():
        return "the instructions did not change"
    if not all(f in text for f in score.FIELDS):
        return "the JSON output format is missing"
    for f in (HERE / "cases" / "practice").glob("*.json"):
        case = json.loads(f.read_text(encoding="utf-8"))
        for sid, name in case["site_map"]["sites"].items():
            if re.search(rf"\b({sid}|{name})\b", text):
                return f"it names the site {sid}"
        for a in case["alarms"]:
            if a["text"].lower() in text.lower():
                return f"it quotes the alarm line '{a['text']}'"
    return None


def practice_noise(files):
    """Pools every trial of the starting harness, then asks how far apart two 3-trial scores can drift."""
    loaded = [score.load(HERE / "results" / f) for f in files]
    var = score.spread([r for rows, _ in loaded for r in rows], loaded[0][1])
    return score.margin(var, PRACTICE_TRIALS, var, PRACTICE_TRIALS)


def recheck(state):
    """Older logs measured noise as the gap between two scores, which can be zero by luck. Measure it
    again from the saved replies and apply the keep rule again to any round already run."""
    if state.get("noise_method") == "repeats":
        return
    old = state["noise"]
    state.update(noise=practice_noise([p["file"] for p in state["practice"]]), noise_method="repeats",
                 best=str((VERSIONS / "start").relative_to(HERE)),
                 best_score=sum(p["score"] for p in state["practice"]) / 2,
                 best_files=[p["file"] for p in state["practice"]])
    print(f"Noise measured again from the saved replies: {state['noise']:.1%}, was {old:.1%}")
    for i, r in enumerate(state["rounds"]):
        if r["rejected"]:
            continue
        r["had_to_beat"], before = state["best_score"] + state["noise"], r["kept"]
        r["kept"] = beats(r["practice_score"], r["had_to_beat"])
        if r["kept"]:
            state.update(best=r["harness"], best_score=r["practice_score"], best_files=[r["practice"]["file"]])
        print(f"Round {r['round']}: {'kept' if r['kept'] else 'discarded'}, scored {r['practice_score']:.1%}, had to beat {r['had_to_beat']:.1%}")
        if r["kept"] != before and state["rounds"][i + 1:]:
            state["set_aside"] = state["rounds"][i + 1:]
            del state["rounds"][i + 1:]
            for later in state["set_aside"]:
                old_dir = VERSIONS / f"round-{later['round']}"
                old_dir.rename(VERSIONS / f"set-aside-round-{later['round']}")
            print("Later rounds started from a change that is no longer kept, so they are set aside and run again.")
            break
    save(state)
    print()


def beats(new, bar):
    return new > bar + 1e-9   # an exact tie is not a gain


def start():
    if LOG.exists():
        sys.exit(f"{LOG} exists already. Move the results folder away to begin again.")
    first = keep_version(VERSIONS / "start", run.harness_text(HERE / "harness"))
    note = HERE / "results" / "difficulty.json"
    tried = json.loads(note.read_text(encoding="utf-8")) if note.exists() else []
    if tried:
        print("Already too easy: " + ", ".join(f"level {t['level']} at {t['score']:.1%}" for t in tried) + "\n")
    for level in LEVELS[len(tried):]:
        generate.write(generate.build(SEED, level, {"practice": 4, "heldout": 2}), HERE)
        if check_solvable.main(HERE):
            sys.exit("A case has no single answer. Nothing was run.")
        a = measure("practice", PRACTICE_TRIALS, first, f"start-level{level}")
        tried.append({"level": level, "misses": score.misses(*score.load(HERE / "results" / a["file"])), **a})
        print("Mistakes on practice:\n  " + "\n  ".join(tried[-1]["misses"] or ["none"]) + "\n")
        note.write_text(json.dumps(tried, indent=1), encoding="utf-8")
        if a["score"] <= LIMIT:
            break
        print(f"Difficulty {level} is too easy: {a['score']:.1%} is above {LIMIT:.0%}.\n")
    else:
        print("STOPPED: practice is above 80% at every difficulty level. The held-out set was not run.\n"
              + "\n".join(f"  Level {t['level']}: score {t['score']:.1%}, cause {t['root_cause']:.1%}, site "
                          f"{t['affected_site']:.1%}, action {t['next_action']:.1%}, all three {t['all_three']:.1%}" for t in tried))
        return
    b = measure("practice", PRACTICE_TRIALS, first, "start-again")
    best = (a["score"] + b["score"]) / 2
    state = {"started": datetime.now().isoformat(timespec="seconds"), "heldout_fingerprint": fingerprint("heldout"),
             "noise": practice_noise([a["file"], b["file"]]), "noise_method": "repeats", "best": first, "best_score": best, "level": level, "levels_tried": tried,
             "best_files": [a["file"], b["file"]], "practice": [a, b], "rounds": []}
    state["heldout_start"] = measure("heldout", HELDOUT_TRIALS, first, "start")
    save(state)
    print(f"DONE: difficulty {level}, practice {best:.1%}, noise {state['noise']:.1%}. Next: python evolve.py rounds")


def rounds():
    state = load_state("rounds")
    recheck(state)
    claude = shutil.which("claude")
    while len(state["rounds"]) < ROUNDS:
        n = len(state["rounds"]) + 1
        current = run.harness_text(HERE / state["best"])
        wrong = failures(state["best_files"])
        if not wrong:
            print("No practice mistakes are left, so there is nothing to learn from.")
            break
        history = [{k: r.get(k) for k in ("round", "reason", "practice_score", "kept", "rejected")} for r in state["rounds"]]
        prompt = "\n\n".join(["CURRENT INSTRUCTIONS", current, f"PRACTICE SCORE {state['best_score']:.1%}",
                              "EARLIER ROUNDS\n" + (json.dumps(history, indent=1) if history else "None"),
                              "PRACTICE CASES IT GOT WRONG"] + wrong)
        folder = VERSIONS / f"round-{n}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "sent-to-opus.txt").write_text(ROLE + "\n\n=====\n\n" + prompt, encoding="utf-8")
        print(f"ROUND {n}: Opus reads {len(wrong)} practice cases with mistakes")
        got = run.ask(claude, OPUS, ROLE, prompt, timeout=900)
        (folder / "opus-reply.json").write_text(json.dumps(got, indent=1), encoding="utf-8")
        if "error" in got:
            sys.exit(f"Opus did not answer: {got['error']}. Run this step again to resume.")
        idea = score.parse(got["reply"]) or {}
        text, entry = str(idea.get("instructions", "")), {"round": n, "reason": idea.get("reason"), "kept": False}
        entry["rejected"] = problem_with(text, current)
        if entry["rejected"]:
            print(f"Rejected without a run: {entry['rejected']}\n")
        else:
            entry["harness"] = keep_version(folder, text)
            m = measure("practice", PRACTICE_TRIALS, entry["harness"], f"round-{n}")
            entry.update(practice_score=m["score"], practice=m, had_to_beat=state["best_score"] + state["noise"])
            entry["kept"] = beats(m["score"], entry["had_to_beat"])
            if entry["kept"]:
                state.update(best=entry["harness"], best_score=m["score"], best_files=[m["file"]])
            print(f"Round {n} {'KEPT' if entry['kept'] else 'DISCARDED'}: {m['score']:.1%}, had to beat {entry['had_to_beat']:.1%}\n")
        state["rounds"].append(entry)
        save(state)
    print("Rounds done. Next: python evolve.py finish")


def finish():
    state = load_state("finish")
    if state.get("noise_method") != "repeats":
        sys.exit("Run 'python evolve.py rounds' first, so the rounds are checked against the corrected noise.")
    if fingerprint("heldout") != state["heldout_fingerprint"]:
        sys.exit("The held-out cases or answers changed since the start, so the comparison would not be fair.")
    first = str((VERSIONS / "start").relative_to(HERE))
    state["heldout_before"] = measure("heldout", HELDOUT_TRIALS, first, "before")
    state["heldout_after"] = measure("heldout", HELDOUT_TRIALS, state["best"], "after")
    save(state)
    text = run.harness_text(HERE / state["best"])
    (HERE / "harness" / "instructions.md").write_text(text + "\n", encoding="utf-8")
    pa, pb = state["practice"]
    kept = [r for r in state["rounds"] if r["kept"]]
    p1 = kept[-1]["practice"] if kept else None
    rows = [("Score", "score"), ("Cause right", "root_cause"), ("Site right", "affected_site"),
            ("Action right", "next_action"), ("All three right", "all_three")]
    out = ["| Measure | Practice before | Practice after | Held-out before | Held-out after |", "|---|---|---|---|---|"]
    for label, k in rows:
        p0 = (pa[k] + pb[k]) / 2
        out.append(f"| {label} | {p0:.1%} | {(p1[k] if p1 else p0):.1%} | {state['heldout_before'][k]:.1%} | {state['heldout_after'][k]:.1%} |")
    var = [score.spread(*score.load(HERE / "results" / state[k]["file"])) for k in ("heldout_before", "heldout_after")]
    bar = score.margin(var[0], HELDOUT_TRIALS, var[1], HELDOUT_TRIALS)
    gain = state["heldout_after"]["score"] - state["heldout_before"]["score"]
    state.update(heldout_gain=gain, heldout_noise=bar)
    save(state)
    out += ["", f"Held-out change: {gain * 100:+.1f} points, noise {bar * 100:.1f} points, so it is "
                f"{'larger than' if beats(gain, bar) else 'not larger than'} the noise."]
    out += ["", f"Changes kept: {len(kept)} of {len(state['rounds'])}. Run-to-run noise on practice: {state['noise']:.1%}."]
    if not kept:
        out.append("No change was kept, so both held-out columns use the same harness and any difference is noise.")
    (HERE / "results" / "before-after.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


def compare(before, trials_before, after, trials_after):
    gain = after["score"] - before["score"]
    var = [score.spread(*score.load(HERE / "results" / r["file"])) for r in (before, after)]
    bar = score.margin(var[0], trials_before, var[1], trials_after)
    return {"gain": gain, "noise": bar, "beyond_noise": beats(gain, bar)}


def checks():
    state = load_state("checks")
    if "heldout_after" not in state:
        sys.exit("Run 'python evolve.py finish' first.")
    first, done = str((VERSIONS / "start").relative_to(HERE)), state.setdefault("checks", {})

    def once(key, work):   # finished parts are kept, so this step can be run again after a failure
        if key not in done:
            done[key] = work()
            save(state)
        return done[key]

    generate.write(generate.build_fresh(FRESH_SEED, state["level"]), HERE)
    if check_solvable.main(HERE):
        sys.exit("A case has no single answer. Nothing was run.")
    fb = once("fresh_before", lambda: measure("fresh", FRESH_TRIALS, first, "before"))
    fa = once("fresh_after", lambda: measure("fresh", FRESH_TRIALS, state["best"], "after"))

    def rewrite():
        folder = VERSIONS / "one-shot"
        folder.mkdir(parents=True, exist_ok=True)
        prompt = "CURRENT INSTRUCTIONS\n\n" + run.harness_text(HERE / first)
        (folder / "sent-to-opus.txt").write_text(ONE_SHOT + "\n\n=====\n\n" + prompt, encoding="utf-8")
        got = run.ask(shutil.which("claude"), OPUS, ONE_SHOT, prompt, timeout=900)
        (folder / "opus-reply.json").write_text(json.dumps(got, indent=1), encoding="utf-8")
        idea = score.parse(got.get("reply", "")) or {}
        text = str(idea.get("instructions", ""))
        fault = got.get("error") or problem_with(text, run.harness_text(HERE / first))
        if fault:
            sys.exit(f"The one-shot rewrite could not be used: {fault}")
        return {"harness": keep_version(folder, text), "reason": idea.get("reason")}

    shot = once("one_shot", rewrite)["harness"]
    sp = once("one_shot_practice", lambda: measure("practice", PRACTICE_TRIALS, shot, "one-shot"))
    sh = once("one_shot_heldout", lambda: measure("heldout", HELDOUT_TRIALS, shot, "one-shot"))
    ref = once("opus_heldout", lambda: measure("heldout", REFERENCE_TRIALS, first, "opus-reference", OPUS))

    held = compare(state["heldout_before"], HELDOUT_TRIALS, state["heldout_after"], HELDOUT_TRIALS)
    fresh = compare(fb, FRESH_TRIALS, fa, FRESH_TRIALS)
    loop = compare(sh, HELDOUT_TRIALS, state["heldout_after"], HELDOUT_TRIALS)
    kept = any(r["kept"] for r in state["rounds"])
    if not kept or abs(held["gain"]) <= held["noise"] + 1e-9:
        verdict = "INCONCLUSIVE"
    elif held["gain"] < 0:
        verdict = "NOT SUPPORTED"
    else:
        verdict = "SUPPORTED" if fresh["beyond_noise"] else "MIXED"
    done["verdict"] = {"result": verdict, "heldout": held, "fresh": fresh, "loop_against_one_shot": loop}
    save(state)

    pct = lambda r: f"{r['score']:.1%} | {r['all_three']:.1%}"
    out = ["| Held-out, 10 cases | Score | All three right |", "|---|---|---|"]
    out += [f"| {label} | {pct(state[k])} |" for k, label in (("heldout_before", "Haiku, starting harness"), ("heldout_after", "Haiku, final harness"))]
    out += [f"| Haiku, one-shot rewrite | {pct(sh)} |", f"| Opus, starting harness | {pct(ref)} |", "",
            "| Fresh, 50 cases | Score | All three right |", "|---|---|---|",
            f"| Haiku, starting harness | {pct(fb)} |", f"| Haiku, final harness | {pct(fa)} |"]
    for label, r in (("starting", fb), ("final", fa)):
        rows, answers = score.load(HERE / "results" / r["file"])
        for net, part in (("first network", lambda c: int(c[1:]) <= 25), ("second network", lambda c: int(c[1:]) > 25)):
            out.append(f"| Haiku, {label} harness, {net} only | {pct(score.score([x for x in rows if part(x['case'])], answers))} |")
    out += ["", f"One-shot rewrite on practice: {sp['score']:.1%}."]
    for label, c in (("Held-out gain", held), ("Fresh gain", fresh), ("Final harness over the one-shot rewrite, held-out", loop)):
        out.append(f"{label}: {c['gain'] * 100:+.1f} points, noise {c['noise'] * 100:.1f} points.")
    out += ["", f"Result under PREREGISTRATION.md, including its dated additions: {verdict}"]
    (HERE / "results" / "checks.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    steps = {"start": start, "rounds": rounds, "finish": finish, "checks": checks}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]]()

"""Ask Claude Code with Haiku to answer cases. Never opens answers/.

python run.py practice --cases p01 p02 --trials 1 --name smoke
Haiku gets the harness text and one case, no tools, and an empty working folder.
"""
import argparse, hashlib, json, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
WORKERS = 4


def harness_text(folder):
    return "\n\n".join(p.read_text(encoding="utf-8").strip() for p in sorted(Path(folder).glob("*.md")))


def case_text(case):
    m = case["site_map"]
    lines = ["SITE MAP", f"Core site: {m['core_site']}"]
    lines += [f"{sid}: {name}" for sid, name in m["sites"].items()]
    lines += ["Links:"] + [f"{l['from']} - {l['to']} ({l['type']})" for l in m["links"]]
    lines += ["", "ALARMS"] + [f"{a['time']}  {a['site']}  {a['severity'].upper()}  {a['text']}" for a in case["alarms"]]
    return "\n".join(lines)


def ask(claude, model, harness, prompt, timeout=120):
    with tempfile.TemporaryDirectory() as empty, tempfile.TemporaryDirectory() as side:
        hfile = Path(side) / "harness.md"
        hfile.write_text(harness, encoding="utf-8")
        cmd = [claude, "-p", "--model", model, "--system-prompt-file", str(hfile), "--tools", "",
               "--strict-mcp-config", "--safe-mode", "--no-session-persistence", "--output-format", "json"]
        start = time.time()
        try:
            p = subprocess.run(cmd, input=prompt, cwd=empty, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"error": f"no reply in {timeout} s"}
        took = round(time.time() - start, 1)
    try:
        out = json.loads(p.stdout)
        if isinstance(out, list):
            out = out[-1]
    except ValueError:
        return {"error": (p.stderr or p.stdout or f"exit code {p.returncode}").strip()[:500]}
    if out.get("is_error") or p.returncode:
        return {"error": str(out.get("result") or p.stderr or f"exit code {p.returncode}")[:500]}
    return {"reply": out.get("result", ""), "seconds": took, "models": list(out.get("modelUsage", {})),
            "usage": out.get("usage", {}), "cost_usd": out.get("total_cost_usd")}


def run(split, cases=None, trials=1, harness="harness", name="run", model=MODEL):
    claude = shutil.which("claude")
    if not claude:
        sys.exit("Claude Code was not found. Check that typing 'claude --version' works in this terminal.")
    version = subprocess.run([claude, "--version"], capture_output=True, text=True).stdout.strip()
    text = harness_text(HERE / harness)
    digest = hashlib.sha256(text.encode()).hexdigest()[:12]
    folder = HERE / "cases" / split
    ids = cases or sorted(p.stem for p in folder.glob("*.json"))
    out = HERE / "results" / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{name}-{split}.jsonl"
    out.parent.mkdir(exist_ok=True)
    print(f"Claude Code {version}, asked for {model}, harness {digest}")
    def one(job):
        trial, cid = job
        raw = (folder / f"{cid}.json").read_text(encoding="utf-8")
        row = {"case": cid, "trial": trial, "split": split, "asked_model": model, "claude_code": version,
               "harness": digest, "case_hash": hashlib.sha256(raw.encode()).hexdigest()[:12],
               "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        row.update(ask(claude, model, text, case_text(json.loads(raw))))
        if "error" in row:   # one retry, for a dropped connection
            row.update({"first_error": row.pop("error")}, **ask(claude, model, text, case_text(json.loads(raw))))
        return row

    done = 0
    jobs = [(t, c) for t in range(1, trials + 1) for c in ids]
    with out.open("w", encoding="utf-8") as log, ThreadPoolExecutor(WORKERS) as pool:
        for row in pool.map(one, jobs):
            log.write(json.dumps(row) + "\n")
            log.flush()
            done += 1
            if "error" in row:
                print(f"  {row['case']} trial {row['trial']}: FAILED, {row['error']}")
            elif done % 20 == 0 or done == len(jobs):
                print(f"  {done} of {len(jobs)} answered")
            if "error" in row:
                pool.shutdown(cancel_futures=True)
                sys.exit(f"Stopped, because a failed call is not a wrong answer. Log: {out}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=["practice", "heldout", "fresh"])
    ap.add_argument("--cases", nargs="*")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--harness", default="harness")
    ap.add_argument("--name", default="run")
    ap.add_argument("--model", default=MODEL)
    print("Saved to", run(**vars(ap.parse_args())))

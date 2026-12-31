"""Prove every case has one answer: solve it by rules from the map and alarms, then compare.

It shares no code with generate.py. python check_solvable.py [folder]
"""
import json, re, sys
from datetime import datetime
from pathlib import Path


def reachable(core, links, target):
    seen, todo = {core}, [core]
    while todo:
        at = todo.pop()
        for a, b in links:
            for here, there in ((a, b), (b, a)):
                if here == at and there not in seen:
                    seen.add(there)
                    todo.append(there)
    return target in seen


def solve(case):
    """Returns every fault the alarms support, so an ambiguous case shows up as more than one."""
    alarms, core = case["alarms"], case["site_map"]["core_site"]
    main = [(l["from"], l["to"]) for l in case["site_map"]["links"] if l["type"] == "main"]
    links = main + [(l["from"], l["to"]) for l in case["site_map"]["links"] if l["type"] == "backup"
                    and not any("Backup link" in a["text"] and "out of service" in a["text"] for a in alarms)]
    found = []
    at = lambda site, words: any(a["site"] == site and words in a["text"] for a in alarms)

    def reading(site, pattern):
        for a in alarms:
            m = re.match(pattern, a["text"])
            if a["site"] == site and m:
                return [float(v) for v in m.groups()]

    for site in case["site_map"]["sites"]:
        if at(site, "Mains supply lost") or at(site, "Mains input voltage 0 V"):
            volts = reading(site, r"Battery string voltage ([\d.]+) V, cut-off ([\d.]+)")
            alive = at(site, "Running on battery") or bool(volts and volts[0] > volts[1])
            found.append(("power_failure", site, "dispatch_generator" if alive else "dispatch_power_technician"))
        if at(site, "Neighbour list and transmit settings"):
            recent = at(site, "minutes before first alarm")
            for a in alarms:
                m = re.search(r"applied at (\S+ \S+)$", a["text"])
                if a["site"] == site and m:
                    age = datetime.fromisoformat(alarms[0]["time"]) - datetime.fromisoformat(m[1])
                    recent = age.total_seconds() < 3600
            found.append(("bad_configuration", site, "roll_back_change" if recent else "correct_parameters"))
        heat = reading(site, r"Equipment room temperature (\d+) C, limit (\d+)")
        if heat and heat[0] > heat[1]:
            air = reading(site, r"Cooling supply air (\d+) C, set point (\d+)")
            broken = at(site, "compressor not running") or bool(air and air[0] > air[1] + 5)
            found.append(("overheating", site, "dispatch_cooling_technician" if broken else "reduce_site_load"))
        use = reading(site, r"Radio resource use: sector A (\d+)%, sector B (\d+)%, sector C (\d+)%")
        if use and max(use) > 90:
            found.append(("congestion", site, "add_capacity" if min(use) > 90 else "rebalance_traffic"))
    for a, b in main:
        if at(a, f"Loss of light on fibre link to {b}") or at(b, f"Loss of light on fibre link to {a}"):
            far = b if reachable(core, [l for l in main if l != (a, b)], a) else a
            rest = [l for l in links if l != (a, b)]
            found.append(("link_cut", far, "reroute_traffic" if reachable(core, rest, far) else "dispatch_fibre_crew"))

    # Side effects are not root causes. A site without mains heats up and may go dark, and a
    # neighbour carrying another site's traffic fills up.
    dark = {s for cause, s, _ in found if cause == "power_failure"}
    found = [f for f in found if not (f[0] in ("overheating", "link_cut") and f[1] in dark)]
    if any(f[0] != "congestion" for f in found):
        found = [f for f in found if f[0] != "congestion"]
    return found


def main(root="."):
    bad = total = 0
    for split in sorted((Path(root) / "cases").iterdir()):
        answers = json.loads((Path(root) / "answers" / f"{split.name}.json").read_text(encoding="utf-8"))
        for f in sorted(split.glob("*.json")):
            total += 1
            want = answers[f.stem]
            got = solve(json.loads(f.read_text(encoding="utf-8")))
            if got != [(want["root_cause"], want["affected_site"], want["next_action"])]:
                bad += 1
                print(f"{split.name}/{f.stem}: rules found {got}, answer is {want}")
    print(f"{total - bad} of {total} cases solved from the map and alarms alone")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(*sys.argv[1:]) else 0)

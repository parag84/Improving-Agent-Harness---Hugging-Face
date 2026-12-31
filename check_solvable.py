"""Prove every case has one answer: solve it by rules from the map and alarms, then compare.

It shares no code with generate.py. python check_solvable.py [folder]
"""
import json, re, sys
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
    links = [(l["from"], l["to"]) for l in case["site_map"]["links"]]
    main = [(l["from"], l["to"]) for l in case["site_map"]["links"] if l["type"] == "main"]
    found = []
    at = lambda site, words: any(a["site"] == site and words in a["text"] for a in alarms)
    for site in case["site_map"]["sites"]:
        if at(site, "Mains supply lost"):
            found.append(("power_failure", site, "dispatch_generator" if at(site, "Running on battery")
                          else "dispatch_power_technician"))
        for a in alarms:
            if a["site"] != site:
                continue
            m = re.match(r"Equipment room temperature (\d+) C, limit (\d+)", a["text"])
            if m and int(m[1]) > int(m[2]):
                found.append(("overheating", site, "dispatch_cooling_technician"
                              if at(site, "compressor not running") else "reduce_site_load"))
            use = [int(u) for u in re.findall(r"sector \w (\d+)%", a["text"])]
            if len(use) == 3 and max(use) > 90:
                found.append(("congestion", site, "add_capacity" if min(use) > 90 else "rebalance_traffic"))
            if "do not match the network plan" in a["text"]:
                found.append(("bad_configuration", site, "roll_back_change"
                              if at(site, "minutes before first alarm") else "correct_parameters"))
    for a, b in main:
        if at(a, f"Loss of light on fibre link to {b}") and at(b, f"Loss of light on fibre link to {a}"):
            rest = [l for l in links if l != (a, b)]
            far = b if reachable(core, [l for l in main if l != (a, b)], a) else a
            found.append(("link_cut", far, "reroute_traffic" if reachable(core, rest, far) else "dispatch_fibre_crew"))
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

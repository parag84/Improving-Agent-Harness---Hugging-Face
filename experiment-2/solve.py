"""Prove every case has one answer: solve it from the text Haiku sees, using only the written rules.

python solve.py          check 4,800 generated cases across all levels and both networks
Shares no code with the generator. It reads the text, not the hidden plan.
"""
import re, sys
from datetime import datetime, timedelta


def paths(core, links, down, dark):
    seen, grew = {core}, True
    while grew:
        grew = False
        for k, (a, b, _) in links.items():
            if k not in down:
                for x, y in ((a, b), (b, a)):
                    if x in seen and y not in seen and y not in dark:
                        seen.add(y)
                        grew = True
    return seen


def solve(text):
    core = re.search(r"Core site: (\w+)", text)[1]
    sites = re.findall(r"\b([A-Z]{3}) [A-Z][a-z]", re.search(r"Sites: (.*)", text)[1])
    links = {m[0]: m[1:] for m in re.findall(r"^(L\d+): (\w+) - (\w+), cable route (\w+)", text, re.M)}
    log = text.split("OPERATIONS LOG")[1].split("\nALARMS")[0]
    out = set(re.findall(r"link (L\d+) out of service(?!, finished)", log))
    generator_test = set(re.findall(r"generator test at (\w+)", log))
    day = re.search(r"^ALARMS on (\S+)$", text, re.M)[1]        # from the text, never assumed
    clock = {s: int(n) * (-1 if way == "fast" else 1) for s, n, way in re.findall(r"Clock check: (\w+) clock is (\d+) min (\w+)", log)}
    alarms = [dict(zip(("id", "time", "site", "sev", "text"), m)) for m in
              re.findall(r"^(A\d+)  (\S+)  (\w+)  (\w+)  (.*)$", text, re.M)]
    cleared = {m[1] for a in alarms if (m := re.match(r"(A\d+) cleared", a["text"]))}
    live = [a for a in alarms if a["id"] not in cleared and a["sev"] != "CLEARED"]
    for a in live:
        a["at"] = datetime.strptime(day + " " + a["time"], "%Y-%m-%d %H:%M:%S") + timedelta(minutes=clock.get(a["site"], 0))

    def by_site(pattern):
        found = {}
        for a in live:
            if m := re.search(pattern, a["text"]):
                found.setdefault(a["site"], []).append((a, m))
        return found

    faults = []
    add = lambda cause, where, action, start, proof, **more: faults.append(
        {"cause": cause, "location": where, "action": action, "start": start, "proof": proof, **more})
    dark = set(by_site(r"equipment shutting down"))
    power = {s: v for s, v in by_site(r"Mains input lost|No mains supply|Running on battery|equipment shutting down").items() if s not in generator_test}
    for s, v in power.items():
        others = len(set(sites) - paths(core, links, out, {s})) > 1
        add("power_failure", s, "dispatch_generator" if others and s not in dark else "dispatch_power_technician", min(a["at"] for a, _ in v), [a["id"] for a, _ in v])
    cut = {}
    for s, v in by_site(r"Loss of light on link (L\d+)").items():
        for a, m in v:
            k = m[1]
            if k not in out and not set(links[k][:2]) & dark:
                cut.setdefault(links[k][2], []).append((k, a))
    down = out | {k for v in cut.values() for k, _ in v}
    alive = paths(core, links, down, dark)
    for route, v in cut.items():
        ends = {e for k, _ in v for e in links[k][:2]}
        add("fibre_cut", route, "reroute_traffic" if ends <= alive else "dispatch_fibre_crew", min(a["at"] for _, a in v),
            [a["id"] for _, a in v], links={k for k, _ in v})
    hot = {s: v for s, v in by_site(r"Room temperature (\d+)").items() if s not in power and s not in generator_test and max(int(m[1]) for _, m in v) > 45}
    air, heat = by_site(r"supply air (\d+) C, set point (\d+)"), by_site(r"Equipment load")
    for s, v in hot.items():
        m = air[s][0][1]
        proof = [x for x in v if int(x[1][1]) > 45] + air[s] + heat[s]
        add("overheating", s, "dispatch_cooling_technician" if int(m[1]) > int(m[2]) + 5 else "reduce_site_load",
            min(a["at"] for a, _ in proof), [a["id"] for a, _ in proof])
    wrong = by_site(r"differs from network plan, last changed (\S+ \S+)")
    for s, v in wrong.items():
        a, m = v[0]
        stamp = datetime.strptime(day + " " + a["time"], "%Y-%m-%d %H:%M:%S")
        recent = stamp - datetime.strptime(m[1], "%Y-%m-%d %H:%M") <= timedelta(hours=24)
        add("bad_configuration", s, "roll_back_change" if recent else "correct_parameters", a["at"], [a["id"]])
    upset = dark | (set(sites) - alive) | set(hot) | set(wrong)
    refused = by_site(r"calls refused")
    for s, v in by_site(r"Sector loads (\d+)%, (\d+)%, (\d+)%").items():
        a, m = v[0]
        loads = [int(x) for x in m.groups()]
        beside = {e for x, y, _ in links.values() if s in (x, y) for e in (x, y)} - {s}
        if s in refused and max(loads) > 85 and not beside & upset:
            add("congestion", s, "rebalance_traffic" if min(loads) < 50 else "add_capacity", a["at"], [a["id"], refused[s][0][0]["id"]])
    for f in faults:
        f["impact"] = len(set(sites) - paths(core, links, out | f.get("links", set()), {f["location"]} & dark))
    return sorted(faults, key=lambda f: (-f["impact"], f["start"]))


def agrees(text, answer):
    got = solve(text)
    return [(f["cause"], f["location"], f["action"], sorted(f["proof"])) for f in got] == \
           [(a["cause"], a["location"], a["action"], sorted(a["evidence"])) for a in answer]


if __name__ == "__main__":
    import generate
    bad = total = 0
    for level in generate.LEVELS:
        for net in generate.NETWORKS:
            for cid, (case, answer) in generate.build("check", level, 400, net).items():
                total += 1
                if not agrees(generate.text(case), answer):
                    bad += 1
                    if bad <= 3:
                        print(f"Level {level}, {net}, {cid}\n  expected {answer}\n  got      {solve(generate.text(case))}")
    print(f"{total - bad} of {total} cases solved from the text alone")
    sys.exit(bad > 0)

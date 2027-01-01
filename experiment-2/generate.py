"""Build the harder cases: 20 invented sites, 0 to 5 overlapping faults, about 25 to 170 alarms.

python generate.py --level 2 --seed 21 --cases 3     print cases and answers, to look at them
Everything is made up. Levels 1 to 6 add faults, noise and misleading events.
"""
import argparse, random
from datetime import datetime, timedelta

CUTOFF, HOT, BUSY = 44.0, 45, 85      # battery volts, room degrees C, sector load %
NETWORKS = {
    "first": {"core": "KEL", "names": "KEL Kelwarren,ARD Ardmoss,BYL Bylthorne,CAX Caxmere,DRU Drumlow,EVO Evoncliff,FIR Firhaven,"
              "GOS Gosbeck,HEL Helmsedge,IVY Ivyscar,JAR Jarrowdene,LUM Lumfold,MIR Mirefell,NOR Norrick,OAK Oakstrand,PEL Pelbridge,"
              "QUA Quarmoor,RIS Risholt,SAB Sabden Cross,TUR Turlwick",
              "links": "KEL-ARD ARD-BYL BYL-CAX CAX-DRU DRU-KEL KEL-EVO EVO-FIR FIR-GOS GOS-HEL HEL-KEL CAX-GOS BYL-IVY BYL-JAR "
                       "IVY-LUM DRU-MIR FIR-NOR NOR-OAK HEL-PEL HEL-QUA QUA-RIS CAX-SAB GOS-TUR",
              "shared": ["KEL-ARD KEL-EVO", "BYL-IVY BYL-JAR", "CAX-GOS GOS-TUR", "HEL-PEL HEL-QUA"]},
    "second": {"core": "WEX", "names": "WEX Wexholm,ALM Almscott,BOR Borrowgate,CIN Cinderlea,DAL Dalesworth,EST Estermoor,FOX Foxcombe,"
               "GRI Grimsold,HOL Holtby Rise,INV Inverlaw,KIR Kirnhope,LAR Larkfen,MAL Maldrey,NEW Newmarrow,ORM Ormsley,PIN Pinhallow,"
               "ROS Rosthwick,SKE Skelbrook,THO Thornlee,UPT Uptarn",
               "links": "WEX-ALM ALM-BOR BOR-CIN CIN-WEX WEX-DAL DAL-EST EST-FOX FOX-GRI GRI-HOL HOL-WEX CIN-EST ALM-INV INV-KIR "
                        "KIR-LAR LAR-BOR FOX-MAL MAL-NEW GRI-ORM ORM-PIN HOL-ROS DAL-SKE SKE-THO CIN-UPT",
               "shared": ["WEX-CIN WEX-DAL", "FOX-MAL FOX-GRI", "INV-KIR LAR-BOR", "HOL-ROS HOL-GRI"]}}
CAUSES = ["power_failure", "fibre_cut", "overheating", "congestion", "bad_configuration"]
LEVELS = {1: {"faults": [0, 1, 1, 1, 2, 2, 2, 3], "noise": 22, "traps": 3},
          2: {"faults": [0, 1, 1, 2, 2, 2, 2, 3, 3, 3], "noise": 28, "traps": 5},
          3: {"faults": [0, 1, 2, 2, 2, 3, 3, 3, 3, 3], "noise": 32, "traps": 7},
          4: {"faults": [0, 2, 2, 3, 3, 3, 3, 3, 3, 3], "noise": 36, "traps": 10},
          5: {"faults": [0, 3, 3, 3, 4, 4, 4, 4, 5, 5], "noise": 60, "traps": 12},
          6: {"faults": [0, 3, 4, 4, 4, 5, 5, 5, 5, 5], "noise": 110, "traps": 16}}


def network(key):
    n = NETWORKS[key]
    names = dict(x.split(" ", 1) for x in n["names"].split(","))
    pairs = [tuple(p.split("-")) for p in n["links"].split()]
    route = {frozenset(p): i for i, p in enumerate(pairs)}
    for group in n["shared"]:
        ids = [route[frozenset(p.split("-"))] for p in group.split()]
        for p in group.split():
            route[frozenset(p.split("-"))] = min(ids)
    order = {r: f"R{40 + (i * 7) % 29}" for i, r in enumerate(sorted(set(route.values())))}
    links = {f"L{i + 1:02}": {"ends": p, "route": order[route[frozenset(p)]]} for i, p in enumerate(pairs)}
    return {"core": n["core"], "names": names, "links": links}


def reach(net, down=(), dark=()):
    """Sites that still have a path to the core."""
    seen, todo = {net["core"]}, [net["core"]]
    while todo:
        s = todo.pop()
        for lid, l in net["links"].items():
            if lid in down or s not in l["ends"]:
                continue
            other = l["ends"][1] if l["ends"][0] == s else l["ends"][0]
            if other not in seen and other not in dark:
                seen.add(other)
                todo.append(other)
    return seen


def near(net, site):
    return sorted({e for l in net["links"].values() if site in l["ends"] for e in l["ends"]} - {site})


def links_of(net, site):
    return [lid for lid, l in net["links"].items() if site in l["ends"]]


class Unsuitable(Exception):
    """The draw would not have one clear answer. Draw again."""


def plan(rng, net, count):
    """Pick the faults, the links already out of service, and work out who loses service."""
    sites = [s for s in net["names"] if s != net["core"]]
    out = rng.sample(sorted(net["links"]), rng.choice([0, 1, 1, 2]))
    if len(reach(net, out)) < 20:
        raise Unsuitable
    faults, used = [], set()
    for cause in rng.sample(CAUSES + ["fibre_cut", "power_failure"], count):
        f = {"cause": cause, "variant": rng.random() < 0.5}
        if cause == "fibre_cut":
            routes = sorted({l["route"] for l in net["links"].values()})
            shared = [r for r in routes if sum(l["route"] == r for l in net["links"].values()) > 1]
            f["where"] = rng.choice(shared if rng.random() < 0.4 else routes)
            f["links"] = [k for k, l in net["links"].items() if l["route"] == f["where"]]
            ends = {e for k in f["links"] for e in net["links"][k]["ends"]}
            if set(f["links"]) & set(out):
                raise Unsuitable
            taken = ends - {net["core"]}
        else:
            f["where"] = rng.choice(sites)
            taken = {f["where"]}
        if taken & used:
            raise Unsuitable
        used |= taken
        faults.append(f)
    cut = {k for f in faults for k in f.get("links", [])}
    dark = {f["where"] for f in faults if f["cause"] == "power_failure" and f["variant"]}
    alive = reach(net, set(out) | cut, dark)
    lost = set(net["names"]) - alive - dark
    for f in faults:
        if f["cause"] != "fibre_cut" and f["where"] in lost:
            raise Unsuitable                       # its alarms would never arrive
        if f["cause"] == "fibre_cut":
            for k in f["links"]:
                ends = set(net["links"][k]["ends"])
                if ends & dark or not ends & alive:
                    raise Unsuitable               # nobody left to report the loss of light
    upset = dark | lost | {f["where"] for f in faults if f["cause"] in ("overheating", "bad_configuration")}
    for f in faults:
        if f["cause"] == "congestion" and set(near(net, f["where"])) & upset:
            raise Unsuitable                       # it could be displaced traffic
        alone_dark = {f["where"]} & dark
        f["impact"] = 20 - len(reach(net, set(out) | set(f.get("links", [])), alone_dark))
        f["action"] = action(net, f, alive)
        if f["cause"] == "power_failure":          # generators are scarce: only for a running site that others depend on
            needed = len(reach(net, out, {f["where"]})) < 19
            f["action"] = "dispatch_generator" if needed and not f["variant"] else "dispatch_power_technician"
    return faults, out, dark, lost, alive, upset, cut


def action(net, f, alive):
    v = f["variant"]
    if f["cause"] == "fibre_cut":
        ends = {e for k in f["links"] for e in net["links"][k]["ends"]}
        return "reroute_traffic" if ends <= alive else "dispatch_fibre_crew"
    if f["cause"] == "power_failure":
        return None                                # set in plan(), it depends on the map
    return {"overheating": ("dispatch_cooling_technician", "reduce_site_load"),
            "congestion": ("rebalance_traffic", "add_capacity"),
            "bad_configuration": ("roll_back_change", "correct_parameters")}[f["cause"]][0 if v else 1]


NOISE = ["Door open, closed again after {n} s", "Backup of settings completed", "Fan speed {n} percent, normal range",
         "Licence check passed", "Battery self-test passed, {v} V", "Room temperature {t} C", "Sector {s} load {p}%",
         "Link {l} use {p}%", "Software inventory sent", "Humidity {p}%, normal range", "Operator logged in for routine check",
         "Neighbour list refreshed", "Handover success {h}%, normal range", "GPS signal weak for {n} s, now normal",
         "Link {l} corrected {n} errors in 15 min, no loss", "Smoke detector test passed", "Performance file {n} min late",
         "Antenna tilt reading {d} degrees, as planned"]


def make_case(rng, net, count, level):
    faults, out, dark, lost, alive, upset, cut = plan(rng, net, count)
    p, t0 = LEVELS[level], datetime(2031, 3, 14, rng.randint(3, 19), rng.randint(0, 59))
    events, log = [], []        # event = [true time, site, severity, text, owner, direct]
    clears = []
    busy_sites = {f["where"] for f in faults} | dark | lost | {e for f in faults for k in f.get("links", []) for e in net["links"][k]["ends"]}
    quiet = [s for s in net["names"] if s not in busy_sites and s != net["core"]]
    rng.shuffle(quiet)
    ends_at = {}               # when a site falls silent

    def say(minute, site, severity, text, owner=None, direct=False):
        ev = [t0 + timedelta(minutes=minute, seconds=rng.randint(0, 25)), site, severity, text, owner, direct]
        events.append(ev)
        return ev

    starts = sorted(rng.sample(range(5, 80, 7), len(faults)))
    rng.shuffle(starts)
    for f, start in zip(faults, starts):
        f["start"] = start
    for i, f in enumerate(faults):
        w, s, v = f["where"], f["start"], f["variant"]
        if f["cause"] == "power_failure":
            volts = rng.uniform(47.5, 49.5)
            if level < 2 or rng.random() < 0.6:
                say(s, w, "major", rng.choice(["Mains input lost", "No mains supply on any phase"]), i, True)
            say(s + 1, w, "minor", f"Running on battery, {volts:.1f} V", i, True)
            if v:
                say(s + 12, w, "major", f"Battery {rng.uniform(42.5, 43.8):.1f} V, equipment shutting down", i, True)
                ends_at[w] = s + 13
            else:
                say(s + 15, w, "minor", f"Running on battery, {volts - rng.uniform(.6, 1.9):.1f} V", i, True)
            say(s + 9, w, "critical", f"Room temperature {rng.randint(47, 55)} C", i)
            say(s + 10, w, "major", "Cooling unit stopped", i)
        elif f["cause"] == "overheating":
            say(s, w, rng.choice(["major", "minor"]), f"Room temperature {rng.randint(47, 56)} C", i, True)
            supply = rng.randint(27, 34) if v else rng.randint(17, 20)
            say(s + 1, w, "minor", f"Cooling supply air {supply} C, set point 18 C", i, True)
            say(s + 2, w, "minor", f"Equipment load {rng.randint(48, 70) if v else rng.randint(93, 99)}% of rated heat load", i, True)
            say(s + 6, w, "major", "Radio output reduced to protect equipment", i)
        elif f["cause"] == "congestion":
            load = rng.sample([rng.randint(94, 99), rng.randint(24, 45), rng.randint(28, 48)], 3) if v else [rng.randint(89, 99) for _ in range(3)]
            say(s, w, "minor", "Sector loads {}%, {}%, {}% for 20 min".format(*load), i, True)
            say(s + 3, w, "minor", f"{rng.randint(60, 400)} calls refused, no free capacity", i, True)
            n = rng.choice(near(net, w))
            if n in alive:
                say(s + 5, n, "major", f"Handovers to {w} failing, target has no free capacity", i)
        elif f["cause"] == "bad_configuration":
            when = t0 + timedelta(minutes=s) - (timedelta(minutes=rng.randint(12, 900)) if v else timedelta(days=rng.randint(3, 300)))
            what = rng.choice(["Handover margin", "Neighbour list", "Transmit power", "Cell identity"])
            say(s, w, "minor", f"{what} differs from network plan, last changed {when:%Y-%m-%d %H:%M}", i, True)
            for n in near(net, w):
                if n in alive:
                    say(s + rng.randint(2, 6), n, "major", f"Handovers to {w} failing, target rejects the request", i)
        if f["cause"] in ("overheating", "bad_configuration") or w in dark:
            pushed = [n for n in near(net, w) if n in alive and n in quiet]
            for n in pushed[:2]:
                say(s + 16, n, "critical", "Sector loads {}%, {}%, {}% for 20 min".format(*[rng.randint(88, 99) for _ in range(3)]), i)
                say(s + 18, n, "major", f"{rng.randint(200, 900)} calls refused, no free capacity", i)
                quiet.remove(n)
    # Loss of light and lost contact, worked out in time order from what is really down.
    gone_l, gone_s, told = set(out), set(), set()
    steps = sorted([(f["start"], i) for i, f in enumerate(faults) if f["cause"] == "fibre_cut"] +
                   [(ends_at[f["where"]], i) for i, f in enumerate(faults) if f["where"] in ends_at])
    for minute, i in steps:
        f = faults[i]
        if f["cause"] == "fibre_cut":
            gone_l |= set(f["links"])
            hit = f["links"]
        else:
            gone_s.add(f["where"])
            hit = [k for k in links_of(net, f["where"]) if k not in gone_l]
        up = reach(net, gone_l, gone_s)
        for k in hit:
            seen_by = [e for e in net["links"][k]["ends"] if e in up]
            if not seen_by:
                raise Unsuitable
            if len(seen_by) == 2 and level >= 2 and rng.random() < 0.4:
                seen_by = [rng.choice(seen_by)]
            for e in seen_by:
                say(minute, e, rng.choice(["major", "critical"]), f"Loss of light on link {k}", i, f["cause"] == "fibre_cut")
        for s in sorted(set(net["names"]) - up - told):   # sorted, so every run builds the same cases
            told.add(s)
            ends_at[s] = min(ends_at.get(s, 999), minute)
            say(minute + 2, net["core"], "critical", f"No contact with site {s}", i)
    for f in faults:           # a fault that falls silent before its evidence is out would not be fair
        if f["cause"] != "fibre_cut" and f["where"] in lost:
            raise Unsuitable
    # Links that were out before this burst: planned work or an open ticket.
    for k in out:
        a, b = net["links"][k]["ends"]
        if rng.random() < 0.5:
            log.append(f"Planned work {t0 - timedelta(minutes=30):%H:%M} to {t0 + timedelta(hours=4):%H:%M}: link {k} out of service")
            say(rng.randint(0, 40), rng.choice([e for e in (a, b) if e in alive] or [net["core"]]), "critical", f"Loss of light on link {k}")
        else:
            log.append(f"Open ticket since {t0 - timedelta(days=rng.randint(2, 9)):%Y-%m-%d}: link {k} out of service, repair booked")
    # Events that look like faults and are not.
    kinds = ["mains", "light", "heat", "warm", "change", "load", "genset", "ended", "even"]
    for kind in (kinds * 2)[:p["traps"]] if p["traps"] > len(kinds) else rng.sample(kinds, p["traps"]):
        if not quiet:
            break
        s, m = quiet.pop(), rng.randint(0, 80)
        k = rng.choice([x for x in links_of(net, s) if x not in gone_l and not set(net["links"][x]["ends"]) & gone_s] or [None])
        if kind == "mains":
            clears.append((say(m, s, "critical", "Mains input lost"), rng.randint(2, 9)))
            clears.append((say(m + 1, s, "major", f"Running on battery, {rng.uniform(48, 50):.1f} V"), rng.randint(9, 11)))
        elif kind == "light" and k:
            clears.append((say(m, s, "critical", f"Loss of light on link {k}"), rng.randint(1, 4)))
        elif kind == "heat":
            clears.append((say(m, s, "critical", f"Room temperature {rng.randint(46, 49)} C"), rng.randint(5, 12)))
        elif kind == "warm":
            say(m, s, "major", f"Room temperature {rng.randint(41, 44)} C")
        elif kind == "change":
            say(m, s, "major", f"Settings changed at {t0 - timedelta(minutes=rng.randint(5, 90)):%H:%M}, checked against network plan, match")
        elif kind == "load":
            say(m, s, "major", "Sector loads {}%, {}%, {}% for 20 min".format(*[rng.randint(70, 84) for _ in range(3)]))
        elif kind == "genset":
            log.append(f"Planned work {t0 - timedelta(minutes=30):%H:%M} to {t0 + timedelta(hours=4):%H:%M}: mains switched off for generator test at {s}")
            say(m, s, "critical", "Mains input lost")
            say(m + 1, s, "major", f"Running on battery, {rng.uniform(47, 49):.1f} V")
        elif kind == "ended" and k:
            log.append(f"Planned work {t0 - timedelta(hours=2, minutes=30):%H:%M} to {t0 - timedelta(minutes=20):%H:%M}: link {k} out of service, finished and restored")
        elif kind == "even":
            say(m, s, "critical", f"Equipment load {rng.randint(90, 97)}% of rated heat load")
    if level >= 2 and faults:  # planned work that finished before a real cut does not explain it
        real = [k for k in cut]
        if real and rng.random() < 0.4:
            log.append(f"Planned work {t0 - timedelta(hours=2, minutes=30):%H:%M} to {t0 - timedelta(minutes=20):%H:%M}: link {rng.choice(sorted(real))} out of service, finished and restored")
    for _ in range(p["noise"] + rng.randint(-3, 6)):
        s = rng.choice(sorted(alive))
        m = rng.randint(0, 100)
        say(m, s, rng.choice(["minor", "minor", "warning", "warning", "major"]), rng.choice(NOISE).format(
            n=rng.randint(3, 58), v=round(rng.uniform(52, 54), 1), t=rng.randint(21, 35), s=rng.randint(1, 3), p=rng.randint(30, 74),
            h=rng.randint(96, 99), d=rng.randint(2, 7), l=rng.choice(links_of(net, s))))
    for ev, after in clears:
        events.append([ev[0] + timedelta(minutes=after), ev[1], "cleared", ev, None, False])
    # A site that is cut off or dark sends nothing more.
    core = net["core"]
    kept = [e for e in events if e[1] == core or e[1] not in ends_at or e[0] <= t0 + timedelta(minutes=ends_at[e[1]], seconds=30)]
    for i, f in enumerate(faults):
        if sum(e[4] == i and e[5] for e in events) != sum(e[4] == i and e[5] for e in kept):
            raise Unsuitable
    # One site may have a wrong clock. Alarms are listed by the time printed on them, right or wrong.
    kept.sort(key=lambda e: e[0])
    offset = {}
    if level >= 2 and rng.random() < 0.7:
        s = rng.choice([f["where"] for f in faults if f["cause"] != "fibre_cut"] or sorted(alive - {core}))
        minutes = rng.choice([-1, 1]) * rng.randint(25, 58)
        offset[s] = timedelta(minutes=minutes)
        log.append(f"Clock check: {s} clock is {abs(minutes)} min {'fast' if minutes > 0 else 'slow'}")
    stamped = sorted(kept, key=lambda e: (e[0] + offset.get(e[1], timedelta())))
    ids = {id(e): f"A{n:03}" for n, e in enumerate(stamped, 1)}
    alarms = []
    for e in stamped:
        text = e[3] if isinstance(e[3], str) else f"{ids[id(e[3])]} cleared: {e[3][3]}"
        alarms.append({"id": ids[id(e)], "time": f"{e[0] + offset.get(e[1], timedelta()):%H:%M:%S}", "site": e[1], "severity": e[2], "text": text})
    first = {i: min(e[0] for e in kept if e[4] == i and e[5]) for i in range(len(faults))}
    order = sorted(range(len(faults)), key=lambda i: (-faults[i]["impact"], first[i]))
    answer = [{"cause": faults[i]["cause"], "location": faults[i]["where"], "action": faults[i]["action"],
               "evidence": [ids[id(e)] for e in stamped if e[4] == i and e[5]],
               "side_effects": [ids[id(e)] for e in stamped if e[4] == i and not e[5]]} for i in order]
    rng.shuffle(log)
    case = {"core": core, "sites": net["names"], "links": {k: {"ends": list(l["ends"]), "route": l["route"]} for k, l in net["links"].items()},
            "date": f"{t0:%Y-%m-%d}", "log": log or ["Nothing to report"], "alarms": alarms}
    return case, answer


def build(seed, level, cases, net="first", prefix="c"):
    """Return {case id: (case, answer)}. The number of faults follows a fixed mix, so sets are comparable."""
    rng, net, out = random.Random(f"{seed}-{level}-{net}-{prefix}"), network(net), {}
    mix = [LEVELS[level]["faults"][i % len(LEVELS[level]["faults"])] for i in range(cases)]
    rng.shuffle(mix)
    for i, count in enumerate(mix, 1):
        while True:
            try:
                out[f"{prefix}{i:03}"] = make_case(rng, net, count, level)
                break
            except Unsuitable:
                continue
    return out


def text(case):
    lines = ["NETWORK", f"Core site: {case['core']}", "Sites: " + ", ".join(f"{k} {v}" for k, v in case["sites"].items()), "Links:"]
    lines += [f"{k}: {l['ends'][0]} - {l['ends'][1]}, cable route {l['route']}" for k, l in case["links"].items()]
    lines += ["", "OPERATIONS LOG"] + case["log"] + ["", f"ALARMS on {case['date']}"]
    return "\n".join(lines + [f"{a['id']}  {a['time']}  {a['site']}  {a['severity'].upper()}  {a['text']}" for a in case["alarms"]])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=2)
    ap.add_argument("--seed", default="21")
    ap.add_argument("--cases", type=int, default=1)
    ap.add_argument("--net", default="first", choices=NETWORKS)
    a = ap.parse_args()
    for cid, (case, answer) in build(a.seed, a.level, a.cases, a.net).items():
        print(f"===== {cid}\n{text(case)}\n\nANSWER")
        print("\n".join(map(str, answer)) or "No real fault")

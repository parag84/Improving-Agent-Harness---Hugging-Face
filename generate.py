"""Build invented alarm cases. Cases and answers go to separate folders.

python generate.py [--seed 7] [--level 1-5] [--out .]
Level 1: 3-6 noise alarms. Level 2: 7-10, including critical-looking decoys, with the
deciding alarm arriving after its knock-ons. Level 3: 11-14, and supporting alarms are lost.
Level 4: side effects look like faults of their own (a site that loses mains also overheats, its
neighbours fill up with its traffic), alarms give readings instead of verdicts, and the backup link
may be out of service. Level 5: the same, but the side effects are marked critical and the real
fault minor, with more noise.
"""
import argparse, json, random
from datetime import datetime, timedelta
from pathlib import Path

NETWORKS = [
    {"sites": {"ALD": "Alderwick", "BRK": "Brackmoor", "CRV": "Corvane", "DNM": "Dunmarrow",
               "ESK": "Eskerlow", "FNH": "Fennholt", "GLD": "Gildermere", "HRF": "Harrowfen"}, "core": "ALD",
     "parent": {"BRK": "ALD", "CRV": "ALD", "DNM": "ALD", "ESK": "BRK", "FNH": "BRK", "GLD": "CRV", "HRF": "DNM"},
     "backup": ("FNH", "GLD"), "stranded": ["DNM", "ESK", "HRF"]},
    # Used only for the fresh cases: other names, and longer chains than the first network.
    {"sites": {"MOR": "Morvenstead", "QUL": "Quillbeck", "RAV": "Ravensholm", "SEL": "Selwick",
               "TOR": "Torrindale", "UMB": "Umberleigh", "VEX": "Vexholme", "WYN": "Wynscar"}, "core": "MOR",
     "parent": {"QUL": "MOR", "RAV": "MOR", "SEL": "QUL", "TOR": "SEL", "UMB": "RAV", "VEX": "RAV", "WYN": "UMB"},
     "backup": ("TOR", "WYN"), "stranded": ["VEX"]}]
FAULTS = ["power_failure", "link_cut", "overheating", "congestion", "bad_configuration"]
ACTIONS = {"power_failure": ("dispatch_generator", "dispatch_power_technician"),
           "link_cut": ("reroute_traffic", "dispatch_fibre_crew"),
           "overheating": ("dispatch_cooling_technician", "reduce_site_load"),
           "congestion": ("rebalance_traffic", "add_capacity"),
           "bad_configuration": ("roll_back_change", "correct_parameters")}


def use_network(n):
    """STRANDED sites lose the core if their parent link is cut. REROUTABLE sites have the backup link."""
    global SITES, CORE, PARENT, BACKUP, STRANDED, REROUTABLE
    net = NETWORKS[n]
    SITES, CORE, PARENT, BACKUP, STRANDED = (net[k] for k in ("sites", "core", "parent", "backup", "stranded"))
    REROUTABLE = [s for s in PARENT if s not in STRANDED]


use_network(0)


def children(site):
    return [s for s, p in PARENT.items() if p == site]


def neighbours(site):
    out = children(site) + ([PARENT[site]] if site in PARENT else [])
    return out + [b for a, b in (BACKUP, BACKUP[::-1]) if a == site]


def below(site):
    out = []
    for c in children(site):
        out += [c] + below(c)
    return out


def fault_alarms(rng, fault, variant, x):
    """Returns (deciding alarms, supporting alarms, knock-on alarms) as (site, severity, text)."""
    kids, nbrs = below(x), neighbours(x)
    if fault == "power_failure":
        root = [(x, "critical", "Mains supply lost, input voltage 0 V")]
        if variant == 0:
            root.append((x, "major", f"Running on battery, {rng.randint(35, 92)}% charge remaining"))
            return root, [(x, "minor", "Non-essential radio units switched off to save power")], \
                [(n, "minor", f"Handover attempts from {x} above normal") for n in nbrs]
        root.append((x, "critical", rng.choice(["Rectifier module fault, no DC output",
                                                "Battery exhausted, DC bus voltage below cut-off"])))
        return root, [(x, "critical", "Site controller shutting down")], \
            [(n, "major", f"No signal received on link to {x}") for n in nbrs] + \
            [(k, "critical", "Heartbeat lost, site unreachable") for k in kids if k not in REROUTABLE]
    if fault == "link_cut":
        p = PARENT[x]
        root = [(p, "critical", f"Loss of light on fibre link to {x}"),
                (x, "critical", f"Loss of light on fibre link to {p}")]
        if variant == 0:
            knock = [(s, "minor", f"Round-trip delay to core raised to {rng.randint(48, 90)} ms") for s in [x] + kids]
        else:
            knock = [(s, "critical", "Heartbeat lost, site unreachable") for s in [x] + kids]
        return root, [(p, "major", f"Routing neighbour {x} down")], knock
    if fault == "overheating":
        temp = rng.randint(47, 58)
        root = [(x, "critical", f"Equipment room temperature {temp} C, limit 40 C")]
        root.append((x, "major", "Cooling unit 1 stopped, compressor not running") if variant == 0 else
                    (x, "major", f"Cooling units running normally, equipment load {rng.randint(94, 99)}% of rating"))
        return root, [(x, "major", "Radio output power reduced by thermal protection")], \
            [(n, "minor", f"Handover attempts from {x} above normal") for n in nbrs]
    if fault == "congestion":
        hi = [rng.randint(94, 99) for _ in range(3)]
        lo = [rng.randint(22, 45) for _ in range(3)]
        if variant == 0:
            i = rng.randrange(3)
            use = [hi[j] if j == i else lo[j] for j in range(3)]
        else:
            use = hi
        root = [(x, "major", "Radio resource use: " + ", ".join(f"sector {s} {u}%" for s, u in zip("ABC", use)))]
        return root, [(x, "major", f"Call set-up failures {rng.randint(9, 21)}%, admission limit reached")], \
            [(n, "minor", f"Handovers into {x} rejected, no free resources") for n in nbrs]
    root = [(x, "major", "Neighbour list and transmit settings do not match the network plan")]
    root.append((x, "info", f"Parameter change set CR-{rng.randint(1000, 9999)} applied {rng.randint(4, 14)} minutes before first alarm")
                if variant == 0 else (x, "info", f"Last parameter change was {rng.randint(120, 400)} days ago"))
    return root, [(x, "major", f"Handover failures {rng.randint(18, 40)}%")], \
        [(n, "minor", f"Handovers towards {x} failing, target cell not recognised") for n in nbrs]


def hard_alarms(rng, fault, variant, x, start, backup_up):
    """Levels 4 and 5. Returns (deciding alarms, lookalike side effects, quiet side effects)."""
    p, nbrs = PARENT[x], neighbours(x)
    stranded = [k for k in below(x) if k not in REROUTABLE or not backup_up]
    full = lambda s: (s, "Radio resource use: " + ", ".join(f"sector {c} {rng.randint(93, 99)}%" for c in "ABC"))
    ago = lambda **d: (start - timedelta(**d)).strftime("%Y-%m-%d %H:%M")
    change = f"Parameter change set CR-{rng.randint(1000, 9999)} applied at "
    crowded = [full(s) for s in rng.sample(nbrs, min(2, len(nbrs)))]
    if fault == "power_failure":
        volts = rng.uniform(48.5, 52) if variant == 0 else rng.uniform(40.5, 42.8)
        root = [(x, "Mains input voltage 0 V on all phases"),
                (x, f"Battery string voltage {volts:.1f} V, cut-off 43.2 V")]
        if variant == 0:
            return root, [(x, f"Equipment room temperature {rng.randint(43, 49)} C, limit 40 C")] + crowded, \
                [(n, f"Handover attempts from {x} above normal") for n in nbrs]
        return root, [(p, f"Loss of light on fibre link to {x}")] + crowded, \
            [(k, "Heartbeat lost, site unreachable") for k in [x] + stranded]
    if fault == "link_cut":
        root = [(p, f"Loss of light on fibre link to {x}")]
        if variant == 0:   # the far end can still report, over the backup link
            root.append((x, f"Loss of light on fibre link to {p}"))
            detour = [s for s in BACKUP if s != x]
            return root, [full(s) for s in detour], \
                [(s, f"Round-trip delay to core raised to {rng.randint(48, 90)} ms") for s in [x] + below(x)]
        return root, [full(p)], [(k, "Heartbeat lost, site unreachable") for k in [x] + stranded]
    if fault == "overheating":
        air, load = (rng.randint(29, 34), rng.randint(48, 63)) if variant == 0 else (18, rng.randint(95, 99))
        root = [(x, f"Equipment room temperature {rng.randint(47, 58)} C, limit 40 C"),
                (x, f"Cooling supply air {air} C, set point 18 C"), (x, f"Equipment load {load}% of rating")]
        return root, crowded, [(x, "Radio output power reduced by thermal protection")]
    if fault == "congestion":
        i = rng.randrange(3)
        use = [rng.randint(94, 99) if variant or j == i else rng.randint(22, 45) for j in range(3)]
        root = [(x, "Radio resource use: " + ", ".join(f"sector {s} {u}%" for s, u in zip("ABC", use)))]
        return root, [(x, f"Equipment room temperature {rng.randint(36, 39)} C, limit 40 C"),
                      (x, change + ago(minutes=rng.randint(5, 20)) + ", verified against the network plan")], \
            [(n, f"Handovers into {x} rejected, no free resources") for n in nbrs]
    when = ago(minutes=rng.randint(4, 14)) if variant == 0 else ago(days=rng.randint(120, 400))
    root = [(x, "Neighbour list and transmit settings differ from the network plan"), (x, change + when)]
    return root, crowded, [(n, f"Handovers towards {x} failing, target cell not recognised") for n in nbrs]


def hard_case(rng, fault, variant, level):
    backup_up = rng.random() < 0.6
    pool = [s for s in SITES if s != CORE]
    if fault == "link_cut":
        backup_up = variant == 0 or rng.random() < 0.5
        pool = REROUTABLE if variant == 0 or not backup_up else STRANDED
    x = rng.choice(pool)
    start = datetime(2031, rng.randint(1, 12), rng.randint(1, 28), rng.randint(1, 22), rng.randint(0, 59))
    root, lookalike, quiet = hard_alarms(rng, fault, variant, x, start, backup_up)
    high, low = ("major", "major") if level == 4 else ("minor", "critical")
    timed = [(rng.randint(60, 80), (s, high, t)) for s, t in root]
    timed += [(rng.randint(85, 170), (s, low, t)) for s, t in lookalike]
    timed += [(rng.randint(85, 200), (s, "minor", t)) for s, t in quiet]
    if not backup_up:
        timed.append((rng.randint(0, 200), (rng.choice(BACKUP), "info",
                      f"Backup link {BACKUP[0]} - {BACKUP[1]} out of service for planned work")))
    timed += [(rng.randint(0, 220), a) for a in noise_alarms(rng, level, x)]
    return x, start, timed


def noise_alarms(rng, level, x):
    others = [s for s in SITES if s != x]
    plain = [("minor", "Cabinet door open"), ("minor", "Cabinet door closed"),
             ("info", "Scheduled log backup finished"), ("minor", "Clock drift 2 ms, corrected"),
             ("info", "Security certificate expires in 41 days"), ("minor", "Fan 3 speed below nominal, temperature 24 C"),
             ("minor", "Aircraft warning lamp needs replacement"), ("info", "Routine battery self-test passed"),
             ("minor", "Ground-water sensor in cable pit wet"), ("info", "Operator login from maintenance terminal")]
    decoys = [("critical", "Mains supply dip for 2 s, supply now normal"),
              ("critical", "Equipment room temperature 41 C for 1 minute, now 27 C"),
              ("major", "Radio resource use: sector A 91% for 3 minutes, now 52%"),
              ("major", "Optical signal degraded for 5 s, now within limits"),
              ("major", "Parameter change CR-0417 applied and verified against the network plan"),
              ("major", "Cooling unit 2 stopped for planned filter change, room 23 C, unit 1 carrying load")]
    n = {1: (3, 6), 2: (7, 10), 3: (11, 14), 4: (8, 11), 5: (13, 16)}[level]
    count, picks = rng.randint(*n), []
    if level > 1:
        picks = rng.sample(decoys, 4 if level in (2, 4) else 6)
    pool = [(site, *a) for a in plain for site in others]
    chosen = [(rng.choice(others), *a) for a in picks]
    return chosen + rng.sample(pool, count - len(chosen))


def make_case(rng, fault, variant, level):
    if level > 3:
        x, start, timed = hard_case(rng, fault, variant, level)
        return pack(rng, start, timed), {"root_cause": fault, "affected_site": x, "next_action": ACTIONS[fault][variant]}
    if fault == "link_cut":
        pool = REROUTABLE if variant == 0 else STRANDED
    else:
        pool = [s for s in SITES if s != CORE]
    x = rng.choice(pool)
    root, support, knock = fault_alarms(rng, fault, variant, x)
    if level == 3:
        support, knock = [], rng.sample(knock, max(1, len(knock) - 1))
    start = datetime(2031, rng.randint(1, 12), rng.randint(1, 28), rng.randint(0, 22), rng.randint(0, 59))
    late = level > 1
    timed = [(rng.randint(60, 150) if late else rng.randint(0, 20), a) for a in root]
    timed += [(rng.randint(20, 90), a) for a in support]
    timed += [(rng.randint(0, 55) if late else rng.randint(25, 150), a) for a in knock]
    timed += [(rng.randint(0, 180), a) for a in noise_alarms(rng, level, x)]
    return pack(rng, start, timed), {"root_cause": fault, "affected_site": x, "next_action": ACTIONS[fault][variant]}


def pack(rng, start, timed):
    rng.shuffle(timed)
    timed.sort(key=lambda t: t[0])
    alarms = [{"time": (start + timedelta(seconds=s)).strftime("%Y-%m-%d %H:%M:%S"),
               "site": a[0], "severity": a[1], "text": a[2]} for s, a in timed]
    links = [{"from": p, "to": s, "type": "main"} for s, p in PARENT.items()]
    links.append({"from": BACKUP[0], "to": BACKUP[1], "type": "backup"})
    return {"site_map": {"core_site": CORE, "sites": SITES, "links": links}, "alarms": alarms}


def build(seed, level, per_fault):
    """per_fault maps split name to cases per fault. Variants alternate, so they stay balanced."""
    rng, seen, out = random.Random(seed), set(), {}
    for split, n in per_fault.items():
        rows = []
        for fault in FAULTS:
            for i in range(n):
                while True:
                    case, ans = make_case(rng, fault, i % 2, level)
                    key = json.dumps([(a["site"], a["text"]) for a in case["alarms"]])
                    if key not in seen:
                        seen.add(key)
                        break
                rows.append((case, ans))
        rng.shuffle(rows)
        out[split] = rows
    return out


def build_fresh(seed, level):
    """50 new cases: 25 on the first network and 25 on the second."""
    rows = build(seed, level, {"fresh": 5})["fresh"]
    use_network(1)
    try:
        rows += build(seed + 1, level, {"fresh": 5})["fresh"]
    finally:
        use_network(0)
    return {"fresh": rows}


def write(data, out):
    for split, rows in data.items():
        folder = Path(out) / "cases" / split
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.json"):
            old.unlink()
        answers = {}
        for i, (case, ans) in enumerate(rows, 1):
            cid = f"{split[0]}{i:02d}"
            (folder / f"{cid}.json").write_text(json.dumps(case, indent=1), encoding="utf-8")
            answers[cid] = ans
        adir = Path(out) / "answers"
        adir.mkdir(exist_ok=True)
        (adir / f"{split}.json").write_text(json.dumps(answers, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--level", type=int, default=1, choices=[1, 2, 3, 4, 5])
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    write(build(a.seed, a.level, {"practice": 4, "heldout": 2}), a.out)
    print(f"Wrote 20 practice and 10 held-out cases, seed {a.seed}, level {a.level}")

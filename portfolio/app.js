const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const NS = "http://www.w3.org/2000/svg";
function svg(parent, tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  return parent.appendChild(e);
}
function el(parent, tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return parent.appendChild(e);
}
// One pressed button per group
function group(attr, run) {
  const all = $$(`[data-${attr}]`);
  all.forEach(b => b.addEventListener("click", () => {
    all.forEach(x => x.setAttribute("aria-pressed", x === b));
    run(b.dataset[attr]);
  }));
}

/* The network map for case h009 */
const SITES = { IVY: [110, 30], LUM: [215, 30], OAK: [390, 30], NOR: [490, 30], JAR: [32, 120], BYL: [110, 120], ARD: [210, 120],
  EVO: [390, 120], FIR: [490, 120], KEL: [300, 205], SAB: [32, 290], CAX: [110, 290], DRU: [210, 290], HEL: [390, 290],
  GOS: [490, 290], TUR: [575, 290], MIR: [210, 375], PEL: [345, 375], QUA: [425, 375], RIS: [425, 440] };
const LINKS = ["KEL ARD", "ARD BYL", "BYL CAX", "CAX DRU", "DRU KEL", "KEL EVO", "EVO FIR", "FIR GOS", "GOS HEL", "HEL KEL", "CAX GOS",
  "BYL IVY", "BYL JAR", "IVY LUM", "DRU MIR", "FIR NOR", "NOR OAK", "HEL PEL", "HEL QUA", "QUA RIS", "CAX SAB", "GOS TUR"];
const NAMES = { ARD: "Ardmoss", DRU: "Drumlow", CAX: "Caxmere", MIR: "Mirefell" };
const DOES = { dispatch_generator: "send a generator", dispatch_power_technician: "send a power technician", reduce_site_load: "reduce its load",
  rebalance_traffic: "rebalance traffic", add_capacity: "add capacity" };
const CAUSE = { power_failure: "Power failure", overheating: "Overheating", congestion: "Overload" };
const map = $("#map"), CASE = DATA.case;
const linkPath = l => {
  const [a, b] = l.split(" "), [p, q] = [SITES[a], SITES[b]];
  return l === "CAX GOS" ? `M${p} V470 Q110 485 125 485 H475 Q490 485 490 470 V${q[1]}` : `M${p} L${q}`;
};
LINKS.forEach(l => svg(map, "path", { d: linkPath(l), class: "link" }));
["DRU CAX", "DRU MIR"].forEach(l => svg(map, "path", { d: linkPath(l), class: "spill-line" }));
const nodes = {};
for (const s in SITES) {
  const [x, y] = SITES[s], g = svg(map, "g", { class: "node" + (s === "KEL" ? " core" : ""), transform: `translate(${x} ${y})` });
  svg(g, "rect", { class: "halo", x: -33, y: -21, width: 66, height: 42, rx: 21 });
  svg(g, "rect", { x: -27, y: -15, width: 54, height: 30, rx: 15 });
  svg(g, "text", { y: 1 }, s);
  nodes[s] = g;
}
function judge(fault) {
  const want = CASE.answer.find(a => a.location === fault.location);
  const site = NAMES[fault.location], head = `${CAUSE[fault.cause]} at ${site}, ${DOES[fault.action]}.`;
  if (!want) return { ok: false, head, note: `False alarm. Its traffic is spilling over from ${NAMES.DRU}.` };
  if (want.action !== fault.action) return { ok: false, head, note: "Wrong action. No other site depends on it, so a technician is enough." };
  return { ok: true, head, note: "Correct." };
}
for (const state of ["before", "after"]) {
  const box = $(`.verdict[data-for=${state}]`), list = CASE[state].map(judge), good = list.filter(j => j.ok).length;
  el(box, "p", "", `${list.length} faults reported, ${good === list.length ? "both right" : good + " right"}`);
  const ul = el(box, "ul");
  list.forEach(j => {
    const li = el(ul, "li"), m = el(li, "span", "mark" + (j.ok ? "" : " bad"), j.ok ? "✓" : "×");
    m.setAttribute("aria-hidden", "true");
    const t = el(li, "span"); el(t, "b", "", j.head); t.append(" " + j.note);
  });
  if (state === "after") el(box, "p", "note", "It left out the overload at Caxmere and Mirefell, because that traffic is spilling over from Drumlow.");
}
function show(state) {
  $$(".verdict").forEach(v => v.classList.toggle("on", v.dataset.for === state));
  map.classList.toggle("after", state === "after");
  for (const s in nodes) nodes[s].classList.remove("right", "wrong", "spill");
  CASE[state].forEach(f => nodes[f.location].classList.add(judge(f).ok ? "right" : "wrong"));
  if (state === "after") ["CAX", "MIR"].forEach(s => nodes[s].classList.add("spill"));
}
group("state", show);
show("before");
const real = new Set(CASE.answer.map(a => a.location));
CASE.log.split("ALARMS on")[0].split("\n").slice(1).filter(Boolean).forEach(l => el($("#planned"), "li", "", l));
CASE.log.split("\n").filter(l => /^A\d/.test(l)).forEach(l => {
  const [, time, site, level, text] = l.split(/ {2,}/), tr = el($("#log tbody"), "tr");
  const own = { ARD: /Mains input lost|Running on battery/, DRU: /Room temperature 51|Cooling supply air|Equipment load/ }[site];
  if (real.has(site) && own.test(text)) tr.className = "real";
  [time, site, level[0] + level.slice(1).toLowerCase(), text].forEach(c => el(tr, "td", "", c));
});

/* The loop */
group("step", n => $$(".panel").forEach((p, i) => { p.hidden = i !== +n; }));

/* Practice scores */
DATA.practice.forEach((run, i) => {
  const fig = el($("#curves"), "figure");
  el(fig, "figcaption", "", `Loop ${i + 1}`);
  const s = svg(fig, "svg", { viewBox: "0 0 320 190", role: "img", "aria-label": `Loop ${i + 1}: ` + run.map((v, r) => `${r ? "round " + r : "start"} ${v}%`).join(", ") });
  const x = r => 45 + r * 115, y = v => 150 - (v - 50) * 2.2;
  [50, 75, 100].forEach(v => { svg(s, "line", { x1: 30, x2: 320, y1: y(v), y2: y(v), stroke: "#CDD5E3" }); svg(s, "text", { x: 0, y: y(v) + 5 }, v); });
  svg(s, "path", { d: "M" + run.map((v, r) => `${x(r)} ${y(v)}`).join(" L"), fill: "none", stroke: "#0B4FFF", "stroke-width": 3, "stroke-linejoin": "round" });
  run.forEach((v, r) => {
    svg(s, "circle", { cx: x(r), cy: y(v), r: 6, fill: r ? "#0B4FFF" : "#8A94A8", stroke: "#fff", "stroke-width": 2 });
    svg(s, "text", { x: x(r) + (r ? 0 : 14), y: y(v) + (r ? -14 : 10), class: "val", "text-anchor": r ? "middle" : "start" }, v === 100 ? "100%" : v.toFixed(1) + "%");
    svg(s, "text", { x: x(r), y: 178, "text-anchor": "middle" }, r ? `Round ${r}` : "Start");
  });
});

/* The final exam */
const ROWS = [["start", "First handbook", "Haiku, before any learning"], ["nofeedback", "Rewritten without feedback", "Haiku, coach saw no mistakes"],
  ["opus", "Bigger model, first handbook", "Opus in place of Haiku"], ["loop1", "Improved handbook, loop 1", "Haiku, learned from mistakes"],
  ["loop2", "Improved handbook, loop 2", "Haiku, learned from mistakes"], ["loop3", "Improved handbook, loop 3", "Haiku, learned from mistakes"],
  ["rulebook", "Full rulebook", "Haiku, given every rule"]];
const NOTE = { score: "Marks for the right cause, place and action. Missed faults and invented faults both lose marks.",
  right: "Share of answers with every fault found, nothing invented, and every action right." };
const fills = ROWS.map(([key, name, sub]) => {
  const row = el($("#bars"), "div", "bar"), n = el(row, "div", "bar-name");
  el(n, "b", "", name); el(n, "span", "", sub);
  const t = el(row, "div", "track"), f = el(t, "div", "fill" + (key.startsWith("loop") ? " hot" : ""));
  return [key, f, el(t, "output")];
});
function measure(m) {
  $("#measure-note").textContent = NOTE[m];
  fills.forEach(([k, f, o]) => { const v = DATA.runs[k][m]; f.style.width = v + "%"; o.textContent = v.toFixed(1) + "%"; });
}
group("measure", measure);
measure("score");

/* Mistakes */
const KINDS = [["invented", "false alarms, faults that did not exist"], ["wrong", "real faults with the wrong cause or action"], ["missed", "real faults missed"]];
function mistakes(run) {
  const dots = $("#dots"), tally = $("#tally"), r = DATA.runs[run];
  dots.replaceChildren(); tally.replaceChildren();
  KINDS.forEach(([k, label]) => {
    for (let i = 0; i < r[k]; i++) el(dots, "i", k);
    const d = el(tally, "div"); el(d, "dt", "", label); el(d, "dd", "", r[k]); el(d, "i", k);
  });
  if (run !== "start") el(dots, "p", "", `${KINDS.reduce((t, [k]) => t + r[k], 0)} mistakes left in 200 answers`);
}
group("run", mistakes);
mistakes("start");

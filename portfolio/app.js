const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
function svg(parent, tag, attrs, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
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
const plural = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
const pct = v => (v === 100 ? "100" : v.toFixed(1)) + "%", whole = v => Math.round(v).toLocaleString("en");
function count(node, to, format, ms = 700) {
  const from = node.val ?? to, t0 = performance.now(), run = node.run = (node.run || 0) + 1;
  node.val = to;
  if (still || from === to) { node.textContent = format(to); return; }
  const frame = t => {
    if (node.run !== run) return;
    const k = Math.min(1, Math.max(0, (t - t0) / ms));
    node.textContent = format(k === 1 ? to : from + (to - from) * (1 - (1 - k) ** 3));
    if (k < 1) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

/* ---------- The network of test case h009 ---------- */
const SITES = { IVY: [110, 30], LUM: [215, 30], OAK: [390, 30], NOR: [490, 30], JAR: [32, 120], BYL: [110, 120], ARD: [210, 120],
  EVO: [390, 120], FIR: [490, 120], KEL: [300, 205], SAB: [32, 290], CAX: [110, 290], DRU: [210, 290], HEL: [390, 290],
  GOS: [490, 290], TUR: [575, 290], MIR: [210, 375], PEL: [345, 375], QUA: [425, 375], RIS: [425, 440] };
const LINKS = ["KEL ARD", "ARD BYL", "BYL CAX", "CAX DRU", "DRU KEL", "KEL EVO", "EVO FIR", "FIR GOS", "GOS HEL", "HEL KEL", "CAX GOS",
  "BYL IVY", "BYL JAR", "IVY LUM", "DRU MIR", "FIR NOR", "NOR OAK", "HEL PEL", "HEL QUA", "QUA RIS", "CAX SAB", "GOS TUR"];
const ALARMS = DATA.case.log.split("\n").filter(l => /^A\d/.test(l)).map(l => {
  const [, time, site, level, text] = l.split(/ {2,}/);
  return { time: time.slice(0, 5), site, hot: /CRITICAL|MAJOR/.test(level), text };
});
const REAL = DATA.case.answer.map(a => a.location), place = id => DATA.sites[id] || id;
const linkPath = l => {
  const [a, b] = l.split(" "), p = SITES[a], q = SITES[b];
  return l === "CAX GOS" ? `M${p} V470 Q110 485 125 485 H475 Q490 485 490 470 V${q[1]}` : `M${p} L${q}`;
};
const TAGS = { ARD: "Mains power lost", DRU: "Overheating" };
function drawMap(map) {
  const nodes = {};
  LINKS.forEach(l => svg(map, "path", { d: linkPath(l), class: "link" }));
  ["DRU CAX", "DRU MIR"].forEach(l => svg(map, "path", { d: linkPath(l), class: "spill" }));
  for (const s in SITES) {
    const g = svg(map, "g", { class: "node" + (s === "KEL" ? " core" : ""), transform: `translate(${SITES[s]})`, "data-site": s });
    const r = s === "KEL" ? 31 : 27, hex = [[0, -1], [.866, -.5], [.866, .5], [0, 1], [-.866, .5], [-.866, -.5]].map(p => p.map(v => +(v * r).toFixed(1))).join(" ");
    svg(g, "circle", { class: "ring", r: 31 });
    svg(g, "polygon", { class: "body", points: hex });
    svg(g, "path", { class: "mast", d: "M0 -3V-18M-5 -3L0 -15L5 -3M-3 -8H3M-5 -16.5a4.5 4.5 0 0 1 0 -6M5 -16.5a4.5 4.5 0 0 0 0 -6" });
    svg(g, "text", { y: 11 }, s);
    if (TAGS[s]) svg(g, "text", { class: "tag", x: 31, y: 1 }, TAGS[s]);
    const b = svg(g, "g", { class: "badge", transform: "translate(22 -19)" });
    svg(b, "circle", { r: 9.5 }); svg(b, "text", { y: .5 }, "0");
    svg(g, "rect", { class: "hit", x: -36, y: -34, width: 72, height: 68, rx: 20 });
    nodes[s] = g;
  }
  return nodes;
}
function badges(nodes, upTo) {
  for (const s in nodes) {
    const n = ALARMS.slice(0, upTo).filter(a => a.site === s).length;
    nodes[s].classList.toggle("has", n > 0);
    $(".badge text", nodes[s]).textContent = n;
  }
}

/* ---------- Tiles: one square per test case ---------- */
function tiles(box) {
  const all = DATA.cases.start.map((_, i) => { const t = el(box, "i"); if (!still) t.style.transitionDelay = (i % 10 + Math.floor(i / 10)) * 18 + "ms"; return t; });
  return run => DATA.cases[run].forEach((v, i) => all[i].style.setProperty("--f", v + "%"));
}
tiles($("#hero-before"))("start");
tiles($("#hero-after"))("loop1");

/* ---------- Chapter 1: the map ---------- */
const storyMap = $("#story-map"), story = drawMap(storyMap);
badges(story, ALARMS.length);
const MAP_NOTE = ["20 sites, each linked back to a core site, KEL", "Number of alarms raised by each site, 13:54 to 15:31", "The two real faults",
  "The two real faults, and the overload they caused", "First instructions: four faults reported, two of them false", "Rewritten instructions: two faults reported, both right"];
/* The same 61 alarms as a strip: one square per alarm, stacked by minute */
const timeSvg = $("#story-time"), mins = t => +t.slice(0, 2) * 60 + +t.slice(3), T0 = mins(ALARMS[0].time), T1 = mins(ALARMS[ALARMS.length - 1].time);
const stack = {}, X = m => 8 + (m - T0) * 584 / (T1 - T0);
ALARMS.forEach(a => {
  const m = mins(a.time), k = stack[m] = (stack[m] || 0) + 1;
  const kind = REAL.includes(a.site) ? "t-real" : (a.site === "CAX" || a.site === "MIR") && m >= mins("14:49") ? "t-spill" : "";
  svg(timeSvg, "rect", { x: X(m) - 2.5, y: 58 - k * 10, width: 5, height: 8.5, class: kind });
});
svg(timeSvg, "path", { d: `M4 60H596`, class: "axis" });
[ALARMS[0].time, "14:30", "15:00", ALARMS[ALARMS.length - 1].time].forEach(t => svg(timeSvg, "text", { x: X(mins(t)), y: 74 }, t));
const FROM_REAL = ALARMS.filter(a => REAL.includes(a.site)).length;
const TIME_NOTE = ["", `${ALARMS.length} alarms in ${T1 - T0} minutes`, `Only ${FROM_REAL} of ${ALARMS.length} came from the two faulty sites`,
  "Hollow squares: overload at the two neighbours", "Red squares: overload mistaken for faults", `Only ${FROM_REAL} of ${ALARMS.length} came from the two faulty sites`];
function mapStep(i) {
  timeSvg.parentNode.classList.toggle("on", i >= 1);
  timeSvg.setAttribute("class", "time" + (i >= 2 ? " sorted" : "") + (i === 3 || i === 5 ? " spillon" : "") + (i === 4 ? " wasteon" : ""));
  $("#time-note").textContent = TIME_NOTE[i];
  storyMap.classList.toggle("counts", i === 1);
  storyMap.classList.toggle("solved", i === 3 || i === 5);
  for (const s in story) {
    const real = REAL.includes(s), near = s === "CAX" || s === "MIR", c = story[s].classList;
    c.toggle("real", i >= 2 && real && !(i === 4 && s === "ARD"));
    c.toggle("part", i === 4 && s === "ARD");
    c.toggle("waste", i === 4 && near);
    c.toggle("spilled", (i === 3 || i === 5) && near);
    c.toggle("dim", i >= 2 && !real && !(near && i >= 3));
  }
  $("#map-note").textContent = MAP_NOTE[i];
}

/* ---------- Chapter 2: the instructions ---------- */
const P = DATA.practice[0], W = DATA.words;
const BOOK = [[W.start, P[0]], [W.start, P[0]], [W.round1, P[0]], [W.round1, P[1]], [W.loop1, P[2]]];
function bookStep(i) {
  count($("#words"), BOOK[i][0], whole); count($("#practice"), BOOK[i][1], pct);
  $(".rail i").style.width = BOOK[i][1] + "%";
}

/* ---------- Chapter 3: the test, then the mistakes ---------- */
const examTiles = tiles($("#exam-tiles")), dots = $("#dots"), S = DATA.runs.start, L = DATA.runs.loop1, KINDS = ["missed", "invented", "wrong"];
KINDS.forEach(k => { for (let i = 0; i < S[k]; i++) el(dots, "i", k); });
const EXAM = [["start", "Small model, first instructions"], ["nofeedback", "Small model, instructions rewritten without feedback"],
  ["opus", "Larger model, first instructions"], ["loop1", "Small model, instructions rewritten from its mistakes"]];
function examStep(i) {
  const [run, who] = EXAM[Math.min(i, 3)];
  examTiles(run); $("#exam-who").textContent = who; count($("#exam-avg"), DATA.runs[run].score, pct);
  const fixed = i === 5;
  $$("i", dots).forEach((d, n) => { d.style.transitionDelay = still ? "" : (n * 37 % 533) * 1.4 + "ms"; });
  KINDS.forEach(k => $$("." + k, dots).forEach((d, n) => d.classList.toggle("gone", fixed && n >= L[k])));
  count($("#dots-n"), fixed ? L.invented : S.invented, whole, 1000);
  $("#dots-who").textContent = fixed ? EXAM[3][1] : EXAM[0][1];
}

$$(".bars [data-run]").forEach(r => $("i", r).style.setProperty("--w", DATA.runs[r.dataset.run].score + "%"));

/* ---------- Scroll drives every graphic ---------- */
const CHART = { map: mapStep, book: bookStep, exam: examStep };
const scrollies = $$(".scrolly").map(box => ({ box, graphic: $(".graphic", box), steps: $$(".steps article", box), now: -1 }));
function follow() {
  const wide = innerWidth > 860, lineY = innerHeight * (wide ? .55 : .85);
  scrollies.forEach(s => {
    let i = 0;
    s.steps.forEach((a, n) => { if (a.getBoundingClientRect().top + (wide ? a.offsetHeight * .3 : 0) < lineY) i = n; });
    if (i === s.now) return;
    s.now = i; s.graphic.dataset.step = i;
    s.steps.forEach((a, n) => a.classList.toggle("on", n === i));
    CHART[s.box.dataset.chart](i);
  });
}
addEventListener("scroll", follow, { passive: true }); addEventListener("resize", follow); follow();

/* ---------- Your turn: play the same case ---------- */
const stage = $("#play"), map = $("#map"), feed = $("#feed"), nodes = drawMap(map);
let seen = 0, timer, picked = null, crews = new Set();
for (const s in nodes) {
  nodes[s].addEventListener("click", () => look(s));
  nodes[s].addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); look(s); } });
}
function line(a, fresh) {
  const li = el(feed, "li", fresh ? "in" : "");
  el(li, "time", "", a.time); el(li, "b", "", a.site); el(li, "span", a.hot ? "hot" : "", a.text);
}
function drawFeed() {
  feed.replaceChildren();
  ALARMS.slice(0, seen).filter(a => !picked || a.site === picked).forEach(a => line(a));
  feed.scrollTop = picked ? 0 : feed.scrollHeight;
}
function counts() {
  $("#clock").textContent = seen ? ALARMS[seen - 1].time : "13:54";
  $("#count").textContent = `${seen} of ${ALARMS.length} alarms`;
  badges(nodes, seen);
  for (const s in nodes) nodes[s].setAttribute("aria-label", `${place(s)}, ${plural(+$(".badge text", nodes[s]).textContent, "alarm")}${crews.has(s) ? ", crew sent" : ""}`);
}
function tick() {
  const a = ALARMS[seen++], n = nodes[a.site];
  n.classList.remove("ping", "hot"); void n.getBoundingClientRect(); n.classList.add("ping"); n.classList.toggle("hot", a.hot);
  counts();
  if (!picked || picked === a.site) {
    const low = feed.scrollHeight - feed.scrollTop - feed.clientHeight < 40;
    line(a, true);
    if (low) feed.scrollTop = feed.scrollHeight;
  }
  if (seen === ALARMS.length) finish();
}
function finish() {
  clearInterval(timer);
  if (seen < ALARMS.length) { seen = ALARMS.length; counts(); drawFeed(); }
  $("#skip").hidden = true;
  $("#task").textContent = "All the alarms are in. Which two sites need a crew?";
}
function look(s) {
  if (stage.dataset.mode !== "play") return;
  picked = s;
  for (const k in nodes) nodes[k].classList.toggle("look", k === s);
  $("#picked").hidden = false;
  $("#picked-name").textContent = place(s);
  const next = LINKS.map(l => l.split(" ")).filter(l => l.includes(s)).map(l => l[0] === s ? l[1] : l[0]);
  $("#picked-links").textContent = `${s}, linked to ${next.join(", ")}`;
  sendLabel(); drawFeed();
}
function sendLabel() {
  const on = crews.has(picked), b = $("#send");
  b.textContent = on ? "Call crew back" : "Send a crew"; b.classList.toggle("on", on);
}
$("#send").addEventListener("click", () => {
  crews.has(picked) ? crews.delete(picked) : crews.add(picked);
  nodes[picked].classList.toggle("crew", crews.has(picked));
  $("#crews").textContent = crews.size ? "Crews to " + [...crews].join(", ") : "No crews sent yet";
  $("#done").disabled = !crews.size;
  sendLabel(); counts();
});
$("#all").addEventListener("click", () => {
  if (picked) nodes[picked].classList.remove("look");
  picked = null; $("#picked").hidden = true; drawFeed();
});
function clearMap() {
  for (const s in nodes) nodes[s].classList.remove("real", "waste", "miss", "crew", "look", "ping", "hot");
  map.classList.remove("solved", "playing");
}
function mode(m) {
  stage.dataset.mode = m;
  $(".intro-copy").hidden = m !== "intro"; $(".desk").hidden = m !== "play"; $("#result").hidden = m !== "result"; $("#legend").hidden = m !== "result";
  for (const s in nodes) m === "play" ? (nodes[s].setAttribute("tabindex", 0), nodes[s].setAttribute("role", "button")) : (nodes[s].removeAttribute("tabindex"), nodes[s].removeAttribute("role"));
}
function begin() {
  clearInterval(timer); clearMap();
  seen = 0; picked = null; crews = new Set();
  feed.replaceChildren(); $("#picked").hidden = true; $("#skip").hidden = false; $("#done").disabled = true;
  $("#crews").textContent = "No crews sent yet";
  $("#task").textContent = "Two sites have a real fault. Choose a site on the map to read its alarms.";
  map.classList.add("playing"); mode("play"); counts();
  stage.scrollIntoView({ block: "start" });
  $("#skip").focus({ preventScroll: true });
  still ? finish() : timer = setInterval(tick, 330);
}
$("#start").addEventListener("click", begin);
$("#again").addEventListener("click", begin);
$("#skip").addEventListener("click", () => { finish(); feed.focus({ preventScroll: true }); });

const WHY = { CAX: "was only carrying traffic spilled over from Drumlow", MIR: "was only carrying traffic spilled over from Drumlow",
  EVO: "was having a planned generator test", OAK: "had a power alarm that cleared by itself", SAB: "had a temperature alarm that cleared by itself",
  FIR: "had a cable alarm that cleared by itself", HEL: "had one high reading, which is not a fault alone", IVY: "had one high reading, which is not a fault alone" };
const TRUTH = "Ardmoss lost its mains power. Drumlow overheated at 14:33, and 16 minutes later its traffic spilled over and overloaded Caxmere and Mirefell.";
function outcome(sites) {
  const found = REAL.filter(s => sites.includes(s)), waste = sites.filter(s => !REAL.includes(s));
  return { found, waste, line: `${found.length} of 2 found, ${waste.length ? plural(waste.length, "crew") + " wasted" : "no crews wasted"}` };
}
$("#done").addEventListener("click", () => {
  finish();
  const you = outcome([...crews]), first = outcome(DATA.case.before.map(f => f.location)), better = outcome(DATA.case.after.map(f => f.location));
  $("#result-title").textContent = you.found.length === 2 && !you.waste.length ? "Perfect. You beat the model’s first attempt."
    : you.found.length === 2 && you.waste.length < first.waste.length ? "You beat the model’s first attempt."
    : you.found.length === 2 ? "You found both, at a cost." : you.found.length ? "You found one. This job is hard." : "The alarms won this time.";
  const wasted = you.waste.slice(0, 3).map(s => `${place(s)} ${WHY[s] || "only had routine messages"}.`).join(" ");
  const rows = [["You", you, `${TRUTH} ${wasted}`],
    ["Model, first instructions", first, "It sent crews to Caxmere and Mirefell, which were only overloaded by Drumlow’s traffic. It also chose a generator for Ardmoss when a technician was enough."],
    ["Model, rewritten instructions", better, "Same model, same alarms. It named both faults, chose the right action for each, and ignored the traffic displaced from Drumlow."]];
  const box = $("#scores"); box.replaceChildren();
  rows.forEach(([name, o, note]) => {
    const b = el(box, "button"); b.type = "button";
    el(b, "b", "", name); el(b, "em", "", o.line);
    b.addEventListener("click", () => {
      $$("button", box).forEach(x => x.setAttribute("aria-pressed", x === b)); clearMap(); map.classList.add("solved");
      o.found.forEach(s => nodes[s].classList.add("real")); o.waste.forEach(s => nodes[s].classList.add("waste"));
      REAL.filter(s => !o.found.includes(s)).forEach(s => nodes[s].classList.add("miss"));
      $("#result-note").textContent = note;
    });
  });
  mode("result"); box.firstChild.click();
  stage.scrollIntoView({ block: "start" }); $("#result").focus({ preventScroll: true });
});

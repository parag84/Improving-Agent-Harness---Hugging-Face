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
const press = (all, on) => all.forEach(b => b.setAttribute("aria-pressed", b === on));
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const place = id => DATA.sites[id] || (/^R\d/.test(id) ? "cable route " + id : id);
const CAUSE = { power_failure: "Power failure", fibre_cut: "Cable cut", overheating: "Overheating", congestion: "Overload", bad_configuration: "Wrong setting" };
const ACTION = { dispatch_generator: "send a generator", dispatch_power_technician: "send a power technician", reroute_traffic: "reroute traffic",
  dispatch_fibre_crew: "send a cable crew", dispatch_cooling_technician: "send a cooling technician", reduce_site_load: "reduce the load",
  rebalance_traffic: "rebalance traffic", add_capacity: "add capacity", roll_back_change: "undo the change", correct_parameters: "correct the setting" };

/* ---------- The shift: play case h009 ---------- */
const SITES = { IVY: [110, 30], LUM: [215, 30], OAK: [390, 30], NOR: [490, 30], JAR: [32, 120], BYL: [110, 120], ARD: [210, 120],
  EVO: [390, 120], FIR: [490, 120], KEL: [300, 205], SAB: [32, 290], CAX: [110, 290], DRU: [210, 290], HEL: [390, 290],
  GOS: [490, 290], TUR: [575, 290], MIR: [210, 375], PEL: [345, 375], QUA: [425, 375], RIS: [425, 440] };
const LINKS = ["KEL ARD", "ARD BYL", "BYL CAX", "CAX DRU", "DRU KEL", "KEL EVO", "EVO FIR", "FIR GOS", "GOS HEL", "HEL KEL", "CAX GOS",
  "BYL IVY", "BYL JAR", "IVY LUM", "DRU MIR", "FIR NOR", "NOR OAK", "HEL PEL", "HEL QUA", "QUA RIS", "CAX SAB", "GOS TUR"];
const stage = $("#stage"), map = $("#map"), feed = $("#feed"), nodes = {};
const ALARMS = DATA.case.log.split("\n").filter(l => /^A\d/.test(l)).map(l => {
  const [id, time, site, level, text] = l.split(/ {2,}/);
  return { id, time: time.slice(0, 5), site, hot: /CRITICAL|MAJOR/.test(level), text: text[0] + text.slice(1).replace(/^(\d+) cleared:/, "$1 cleared:") };
});
const REAL = DATA.case.answer.map(a => a.location);
const linkPath = l => {
  const [a, b] = l.split(" "), p = SITES[a], q = SITES[b];
  return l === "CAX GOS" ? `M${p} V470 Q110 485 125 485 H475 Q490 485 490 470 V${q[1]}` : `M${p} L${q}`;
};
LINKS.forEach(l => svg(map, "path", { d: linkPath(l), class: "link" }));
["DRU CAX", "DRU MIR"].forEach(l => svg(map, "path", { d: linkPath(l), class: "spill" }));
for (const s in SITES) {
  const g = svg(map, "g", { class: "node" + (s === "KEL" ? " core" : ""), transform: `translate(${SITES[s]})`, "data-site": s });
  svg(g, "rect", { class: "ring", x: -29, y: -17, width: 58, height: 34, rx: 17 });
  svg(g, "rect", { class: "body", x: -27, y: -15, width: 54, height: 30, rx: 15 });
  svg(g, "text", { y: 1 }, s);
  const b = svg(g, "g", { class: "badge", transform: "translate(25 -15)" });
  svg(b, "circle", { r: 9.5 }); svg(b, "text", { y: .5 }, "0");
  svg(g, "rect", { class: "hit", x: -36, y: -26, width: 72, height: 52, rx: 20 });
  nodes[s] = g;
  g.addEventListener("click", () => look(s));
  g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); look(s); } });
}
let seen = 0, timer, picked = null, crews = new Set();
function ping(site, hot) {
  const n = nodes[site];
  n.classList.remove("ping", "hot"); void n.getBoundingClientRect();
  n.classList.add("ping"); n.classList.toggle("hot", hot);
}
// Quiet background activity before the shift starts
let idle = 0, idleTimer = still ? 0 : setInterval(() => { const a = ALARMS[idle++ % ALARMS.length]; if (!document.hidden) ping(a.site, a.hot); }, 420);

function line(a, fresh) {
  const li = el(feed, "li", fresh ? "in" : "");
  el(li, "time", "", a.time); el(li, "b", "", a.site); el(li, "span", a.hot ? "hot" : "", a.text);
}
function drawFeed() {
  feed.replaceChildren();
  ALARMS.slice(0, seen).filter(a => !picked || a.site === picked).forEach(a => line(a));
  if (!feed.children.length) el(el(feed, "li"), "span", "", "").textContent = "";
  feed.scrollTop = picked ? 0 : feed.scrollHeight;
}
function counts() {
  const a = ALARMS[seen - 1];
  $("#clock").textContent = a ? a.time : "13:54";
  $("#count").textContent = `${seen} of ${ALARMS.length} alarms`;
  for (const s in nodes) {
    const n = ALARMS.slice(0, seen).filter(x => x.site === s).length;
    nodes[s].classList.toggle("has", n > 0);
    $(".badge text", nodes[s]).textContent = n;
    nodes[s].setAttribute("aria-label", `${place(s)}, ${plural(n, "alarm")}${crews.has(s) ? ", crew sent" : ""}`);
  }
}
function tick() {
  const a = ALARMS[seen++];
  ping(a.site, a.hot); counts();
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
  clearInterval(idleTimer); clearInterval(timer); clearMap();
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
  return { sites, found, waste, line: `${found.length} of 2 found, ${waste.length ? plural(waste.length, "crew") + " wasted" : "no crews wasted"}` };
}
$("#done").addEventListener("click", () => {
  finish();
  const you = outcome([...crews]), first = outcome(DATA.case.before.map(f => f.location)), better = outcome(DATA.case.after.map(f => f.location));
  const perfect = you.found.length === 2 && !you.waste.length;
  $("#result-title").textContent = perfect ? "Perfect. You beat the AI’s first try." : you.found.length === 2 && you.waste.length < first.waste.length ? "You beat the AI’s first try."
    : you.found.length === 2 ? "You found both, at a cost." : you.found.length ? "You found one. This job is hard." : "The storm won this time.";
  const wasted = you.waste.slice(0, 3).map(s => `${place(s)} ${WHY[s] || "only had routine messages"}.`).join(" ");
  const rows = [["You", you, `${TRUTH} ${wasted}`],
    ["AI with its first handbook", first, "It sent crews to Caxmere and Mirefell, which were only overloaded by Drumlow’s traffic. It also chose a generator for Ardmoss when a technician was enough."],
    ["AI with the improved handbook", better, "Same AI, same alarms. It named both faults, chose the right action for each, and ignored the overflow from Drumlow."]];
  const box = $("#scores"); box.replaceChildren();
  rows.forEach(([name, o, note]) => {
    const b = el(box, "button"); b.type = "button";
    el(b, "b", "", name); el(b, "em", "", o.line);
    b.addEventListener("click", () => {
      press($$("button", box), b); clearMap(); map.classList.add("solved");
      o.found.forEach(s => nodes[s].classList.add("real")); o.waste.forEach(s => nodes[s].classList.add("waste"));
      REAL.filter(s => !o.found.includes(s)).forEach(s => nodes[s].classList.add("miss"));
      $("#result-note").textContent = note;
    });
  });
  mode("result"); box.firstChild.click();
  stage.scrollIntoView({ block: "start" }); $("#result").focus({ preventScroll: true });
});
$("#map").setAttribute("aria-label", "Map of the invented network with 20 sites");

/* ---------- The loop: the handbook changes as you scroll ---------- */
const book = $(".book"), steps = $$(".steps article");
const STEP = [[DATA.words.start, DATA.practice[0][0]], [DATA.words.start, DATA.practice[0][0]], [DATA.words.round1, DATA.practice[0][0]],
  [DATA.words.round1, DATA.practice[0][1]], [DATA.words.loop1, DATA.practice[0][2]]];
function count(node, to, format, ms = 700) {
  const from = node.val ?? to, t0 = performance.now(), run = node.run = (node.run || 0) + 1;
  node.val = to;
  if (still || from === to) { node.textContent = format(to); return; }
  const frame = t => {
    if (node.run !== run) return;
    const k = Math.min(1, Math.max(0, (t - t0) / ms)), e = 1 - (1 - k) ** 3;
    node.textContent = format(k === 1 ? to : from + (to - from) * e);
    if (k < 1) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}
const pct = v => (v === 100 ? "100" : v.toFixed(1)) + "%", whole = v => Math.round(v).toLocaleString("en");
let now = -1;
function follow() {
  const lineY = innerHeight * (innerWidth > 860 ? .55 : .8);
  let i = 0;
  steps.forEach((s, n) => { if (s.getBoundingClientRect().top + (innerWidth > 860 ? s.offsetHeight * .3 : 0) < lineY) i = n; });
  if (i === now) return;
  now = i; book.dataset.step = i;
  count($("#words"), STEP[i][0], whole); count($("#practice"), STEP[i][1], pct);
  $(".rail i").style.width = STEP[i][1] + "%";
}
addEventListener("scroll", follow, { passive: true }); addEventListener("resize", follow); follow();

/* ---------- The exam: 100 cases ---------- */
const RUNS = [["start", "First handbook", "Haiku, before any learning"], ["nofeedback", "Rewritten without feedback", "Haiku, coach saw no mistakes"],
  ["opus", "Bigger AI, first handbook", "Opus takes the exam instead"], ["loop1", "Improved handbook, loop 1", "Haiku, learned from mistakes"],
  ["loop2", "Improved handbook, loop 2", "Haiku, learned from mistakes"], ["loop3", "Improved handbook, loop 3", "Haiku, learned from mistakes"],
  ["rulebook", "Full rulebook", "Haiku, given every rule"]];
const tiles = $("#tiles"), avg = $("#avg");
let run = "start", chosen = DATA.cases.findIndex(c => c.id === DATA.case.id);
RUNS.forEach(([key, name, sub]) => {
  const b = el($("#runs"), "button", key.startsWith("loop") ? "hot" : ""); b.type = "button"; b.dataset.key = key;
  const n = el(b, "span"); el(n, "b", "", name); el(n, "small", "", sub);
  el(b, "output", "", pct(DATA.runs[key].score)); el(b, "i").style.width = DATA.runs[key].score + "%";
  b.addEventListener("click", () => exam(key));
});
DATA.cases.forEach((c, i) => {
  const b = el(tiles, "button"); b.type = "button"; b.tabIndex = i === chosen ? 0 : -1;
  el(b, "i").style.transitionDelay = still ? "" : (i % 10 + Math.floor(i / 10)) * 22 + "ms";
  b.addEventListener("click", () => { open(i); $("#case").scrollIntoView({ block: "nearest" }); });
});
tiles.addEventListener("keydown", e => {
  const d = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 10, ArrowUp: -10 }[e.key];
  if (!d || !tiles.children[chosen + d]) return;
  e.preventDefault(); open(chosen + d); tiles.children[chosen].focus();
});
function exam(key) {
  run = key; press($$("#runs button"), $(`#runs [data-key=${key}]`));
  DATA.cases.forEach((c, i) => {
    const b = tiles.children[i];
    b.firstChild.style.transform = `scaleY(${c.runs[key][0] / 100})`;
    b.setAttribute("aria-label", `Case ${i + 1}, ${c.runs[key][0]}%`);
  });
  const r = DATA.runs[key];
  count(avg, r.score, pct);
  $("#avg-note").textContent = `average score. Every fault was right in ${pct(r.right)} of answers.`;
  open(chosen);
}
function verdicts(box, title, faults, truth) {
  const d = el(box, "div"); el(d, "h4", "", title);
  const ul = el(d, "ul"), left = [...truth];
  const row = (ok, text, note) => { const li = el(ul, "li"); el(li, "span", "mark" + (ok ? "" : " bad"), ok ? "✓" : "×").setAttribute("aria-hidden", "true"); const s = el(li, "span"); el(s, "b", "", text); if (note) s.append(" " + note); };
  const say = ([c, l, a]) => `${CAUSE[c] || c} at ${place(l)}, ${ACTION[a] || a}.`;
  faults.forEach(f => {
    const i = left.findIndex(t => t[1] === f[1]);
    if (i < 0) return row(false, say(f), "False alarm.");
    const t = left.splice(i, 1)[0];
    const ok = t[0] === f[0] && t[2] === f[2];
    row(ok, say(f), ok ? "Correct." : t[0] !== f[0] ? `Wrong cause. It was: ${say(t)}` : `Wrong action. It should ${ACTION[t[2]]}.`);
  });
  left.forEach(t => row(false, say(t), "Missed."));
  if (!ul.children.length) row(true, "No fault reported.", "Correct, there was none.");
}
function open(i) {
  tiles.children[chosen].tabIndex = -1; chosen = i; tiles.children[i].tabIndex = 0;
  press([...tiles.children], tiles.children[i]);
  const c = DATA.cases[i], box = $("#case"), other = run === "start" ? "loop1" : run, name = RUNS.find(r => r[0] === other)[1];
  box.replaceChildren();
  el(box, "h3", "", `Case ${i + 1}: ${c.answer.length ? plural(c.answer.length, "real fault") : "no real fault"}`);
  verdicts(box, `First handbook, average ${c.runs.start[0]}%`, c.runs.start[1], c.answer);
  verdicts(box, `${name}, average ${c.runs[other][0]}%`, c.runs[other][1], c.answer);
  el(box, "small", "", "Each list shows the first answer. Averages use every answer to the case.").style.gridColumn = "1/-1";
}
exam("start");

/* ---------- Wasted crews ---------- */
const dots = $("#dots"), S = DATA.runs.start, L = DATA.runs.loop1, KINDS = ["missed", "invented", "wrong"];
KINDS.forEach(k => { for (let i = 0; i < S[k]; i++) el(dots, "i", k); });
let fixed = false;
$("#waste-n").val = S.invented;
function waste() {
  $$("i", dots).forEach((d, i) => { d.style.transitionDelay = still ? "" : (fixed ? (i * 37 % 533) : i / 2) * 1.6 + "ms"; });
  KINDS.forEach(k => $$("." + k, dots).forEach((d, i) => d.classList.toggle("gone", fixed && i >= L[k])));
  count($("#waste-n"), fixed ? L.invented : S.invented, whole, 1100);
  const left = L.invented + L.wrong + L.missed;
  $("#waste-note").textContent = fixed
    ? `The same AI took the same exam with the handbook from loop 1. Only ${plural(left, "mistake")} remained across all 200 answers: ${plural(L.missed, "missed fault")}. Loops 2 and 3 left ${DATA.runs.loop2.wrong + DATA.runs.loop2.missed} and ${DATA.runs.loop3.wrong + DATA.runs.loop3.missed}, with no false alarms.`
    : "Each dot is one mistake the AI made with its first handbook, across 200 exam answers. On a real network, every false alarm could be a crew driving to a site with nothing to fix.";
  $("#swap").textContent = fixed ? "Go back to the first handbook" : "Give it the improved handbook";
}
$("#swap").addEventListener("click", () => { fixed = !fixed; waste(); });
waste();

/* ---------- Quiz ---------- */
const pill = (s, x, y, t, fill = "#101B3B", cls = "inv") => { svg(s, "rect", { x: x - 30, y: y - 17, width: 60, height: 34, rx: 17, fill }); svg(s, "text", { x, y: y + 1, class: cls }, t); };
const wire = (s, d, extra = {}) => svg(s, "path", { d, fill: "none", stroke: "#8A94A8", "stroke-width": 5, ...extra });
const note = (s, x, y, t) => svg(s, "text", { x, y, class: "sub" }, t);
const QUIZ = [
  { q: "A overheats at 14:33. Next door, B overloads at 14:49. Who gets a crew?", options: ["Only A", "Both A and B"], right: 0,
    why: "Only A. B is just carrying traffic that A can no longer handle, so fixing A fixes both.",
    draw: s => { wire(s, "M90 80 H310"); pill(s, 90, 80, "A", "#D1341F"); pill(s, 310, 80, "B", "#8A5E00"); note(s, 90, 122, "Overheats, 14:33"); note(s, 310, 122, "Overloads, 14:49"); } },
  { q: "A loses mains power. B and C can still reach the core another way. What do you send?", options: ["Generator", "Power technician"], right: 1,
    why: "A technician. A generator is for a site that others depend on. The first handbook led the AI to send 73 generators that were not needed.",
    draw: s => { wire(s, "M200 36 L90 80 L140 136 H260 L310 80 Z"); pill(s, 200, 36, "Core"); pill(s, 90, 80, "A", "#D1341F"); pill(s, 140, 136, "B"); pill(s, 260, 136, "C"); pill(s, 310, 80, "D"); } },
  { q: "The only cable to C is cut. What is the right move?", options: ["Reroute traffic", "Send a cable crew"], right: 1,
    why: "Send the crew. There is no other way round. If every site still had a path to the core, rerouting would be enough.",
    draw: s => { wire(s, "M70 80 H230"); wire(s, "M230 80 H340", { "stroke-dasharray": "10 9", stroke: "#D1341F" }); pill(s, 70, 80, "Core"); pill(s, 200, 80, "B"); pill(s, 340, 80, "C"); svg(s, "path", { d: "M263 70 l20 20 m0 -20 l-20 20", stroke: "#D1341F", "stroke-width": 6, "stroke-linecap": "round" }); note(s, 273, 122, "Cable cut"); } },
  { q: "A critical 48 °C alarm arrives, then clears itself nine minutes later. What now?", options: ["Ignore it", "Send a crew"], right: 0,
    why: "Ignore it. Problems that clear by themselves are noise, even when they are marked critical.",
    draw: s => { wire(s, "M30 110 H110 V50 H250 V110 H370", { stroke: "#101B3B", "stroke-linejoin": "round" }); svg(s, "circle", { cx: 110, cy: 50, r: 8, fill: "#D1341F" }); svg(s, "circle", { cx: 250, cy: 110, r: 8, fill: "#0B4FFF" }); note(s, 110, 24, "13:54, critical"); note(s, 290, 140, "14:03, cleared"); } },
];
let asked = 0, correct = 0;
QUIZ.forEach(c => {
  const card = el($("#cards"), "article", "card");
  c.draw(svg(card, "svg", { viewBox: "0 0 400 165", "aria-hidden": "true" }));
  el(card, "h3", "", c.q);
  const row = el(card, "div", "choices"), why = el(card, "p", "why"); why.setAttribute("aria-live", "polite");
  c.options.forEach((o, i) => {
    const b = el(row, "button", "", o); b.type = "button";
    b.addEventListener("click", () => {
      $$("button", row).forEach((x, n) => { x.disabled = true; if (n === c.right) x.classList.add("right"); else if (n === i) x.classList.add("no"); });
      asked++; correct += i === c.right;
      why.textContent = (i === c.right ? "Correct. " : "Not this time. ") + c.why;
      if (asked === QUIZ.length) $("#quiz-score").textContent = `You got ${correct} of 4. You just learned what the AI learned, in the same way: by being marked.`;
    });
  });
});

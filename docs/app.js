"use strict";
(function () {
  const data = window.MASAR;
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const ar = () => root.lang === "ar";
  const both = (a, e) => (ar() ? a : e);
  const number = (v, digits = 0) =>
    new Intl.NumberFormat(ar() ? "ar-EG" : "en", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
  const share = (v) => new Intl.NumberFormat(ar() ? "ar-EG" : "en", { style: "percent", maximumFractionDigits: 0 }).format(v);

  function make(tag, about = {}, ...inside) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(about)) {
      if (k === "class") e.className = v;
      else if (k === "on") e.addEventListener("click", v);
      else e.setAttribute(k, v);
    }
    e.append(...inside.filter((i) => i !== null));
    return e;
  }
  const NS = "http://www.w3.org/2000/svg";
  function shape(tag, about, text) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(about)) e.setAttribute(k, v);
    if (text !== undefined) e.textContent = text;
    return e;
  }

  const now = data.plans["Today"], plan = data.plans["Service moved and new lines"];
  const moved = data.plans["Service moved"], simple = data.plans["New lines between the busiest pairs"];
  const map = window.makeMap($("canvas"), data);

  /* Facts, painted on the road */
  function facts() {
    const change = (a, b) => [make("s", {}, number(a, 1)), number(b, 1)];
    const rows = [
      [change(now.minutes, plan.minutes), both("دقيقة في الرحلة المتوسطة، من الباب إلى الباب", "minutes for the average trip, door to door")],
      [change(now.waiting, plan.waiting), both("دقيقة منها انتظار في الشارع", "of them spent waiting in the street")],
      [[number(data.lines.length)], both("خطًا جديدًا لا يسيّره أحد اليوم", "new lines that nobody runs today")],
      [[number(0)], both("عربية إضافية", "vehicles added")],
    ];
    $("facts").replaceChildren(...rows.map(([big, words]) => make("div", { class: "fact" }, make("b", {}, ...big), make("span", {}, words))));
  }

  /* The fleet, on number plates */
  const KINDS = {
    microbus: ["ميكروباص", "14 places, orange plates", "١٤ راكبًا، لوحات برتقالية"],
    suzuki: ["سوزوكي", "8 places, blue plates", "٨ ركاب، لوحات زرقاء"],
    cooperative: ["أتوبيس الجمعيات", "29 places, grey plates", "٢٩ راكبًا، لوحات رمادية"],
    box: ["بوكس", "12 places", "١٢ راكبًا"],
    bus: ["أتوبيس", "public, 80 places", "هيئة النقل العام، ٨٠ راكبًا"],
    minibus: ["ميني باص", "33 places", "٣٣ راكبًا"],
    "private bus": ["أتوبيس شركات", "49 places", "٤٩ راكبًا"],
  };
  const kindName = (k) => (ar() ? KINDS[k][0] : k);
  /* Arabic counts one, two, a few and many differently. */
  function every(minutes) {
    if (!ar()) return minutes < 1.25 ? "every minute" : `every ${number(minutes, minutes < 3 && minutes % 1 ? 1 : 0)} min`;
    if (minutes < 1.25) return "كل دقيقة";
    if (minutes < 1.75) return "كل دقيقة ونصف";
    if (minutes < 2.5) return "كل دقيقتين";
    const n = Math.round(minutes);
    return `كل ${number(n)} ${n <= 10 ? "دقائق" : "دقيقة"}`;
  }
  function fleet() {
    $("plates").replaceChildren(...Object.keys(KINDS).map((k) =>
      make("li", { class: k.replace(" ", "-") },
        make("header", {}, make("span", {}, both("مصر", "EGYPT")), make("span", {}, kindName(k))),
        make("strong", {}, number(data.vehicles[k])),
        make("small", {}, both(KINDS[k][2], KINDS[k][1])))));
  }

  /* New lines, on tickets */
  const FIRST = 6;
  let open = false, chosen = -1;
  function tickets() {
    const all = data.lines, shown = open ? all : all.slice(0, FIRST);
    const last = all[all.length - 1];
    $("lines-lead").textContent = both(
      `بعد نقل الخدمة بين الخطوط، بحث مسار عن خطوط مباشرة تسير في شوارع تسير فيها العربيات اليوم. وجد ${number(all.length)} خطًا يوفّر كل منها وقتًا، بعربيات مأخوذة من خطوط أقل نفعًا. اضغط تذكرة لترى خطها على الخريطة.`,
      `With service moved between routes, Masar looked for direct lines along streets that vehicles already drive. It found ${all.length} that each save time, with vehicles taken from where they help less. Choose a ticket to see its line on the map.`);
    $("tickets").replaceChildren(...shown.map((l, i) => {
      const box = (v, words) => make("span", {}, v, make("small", {}, words));
      return make("li", {}, make("button", { class: "ticket", type: "button", "aria-pressed": String(i === chosen), on: () => choose(i, true) },
        make("span", { class: "frame" },
          make("span", { class: "edge" }, both("خط مقترح", "Proposed line")),
          make("span", {},
            make("span", { class: "row ends" }, make("span", {}, l[root.lang][0]), make("span", {}, l[root.lang][1])),
            make("span", { class: "row worth" },
              make("span", { class: "number" }, `${String(i + 1).padStart(2, "0")}`),
              make("span", {}, kindName(l.kind) + both("، ", ", ") + every(l.every)),
              make("span", { class: "ring" })),
            make("span", { class: "boxes" },
              box(number(l.km), both("كم", "km")), box(number(l.minutes), both("دقيقة", "min")), box(number(l.stops), both("محطة", "stops")),
              box(number(l.vehicles), both("عربية", "vehicles")), box(number((l.saved / gained) * 100), both("٪ من التوفير", "% of saving")))))));
    }));
    $("more").hidden = all.length <= FIRST;
    $("more").textContent = open ? both("أظهر أقل", "Show fewer") : both(`أظهر كل الخطوط، ${number(all.length)}`, `Show all ${all.length} lines`);
  }
  const gained = data.lines.reduce((t, l) => t + l.saved, 0);
  function choose(i, scroll) {
    chosen = i === chosen ? -1 : i;
    if (chosen >= FIRST) open = true;
    if (chosen >= 0 && map.showing === "today") look("plan");
    tickets();
    map.line(chosen);
    legend();
    if (chosen >= 0 && scroll) $("map").scrollIntoView({ block: "center" });
  }
  $("more").addEventListener("click", () => { open = !open; tickets(); });
  $("canvas").addEventListener("line", (e) => choose(e.detail, false));

  /* What the map shows */
  function look(name) {
    map.show(name);
    for (const b of document.querySelectorAll("[data-view]")) b.setAttribute("aria-pressed", String(b.dataset.view === name));
    legend();
  }
  function legend() {
    const key = (c, words) => make("span", {}, make("i", { class: c }), words);
    const line = data.lines[chosen];
    const rows = {
      today: [key("", both("كلما زاد السمك زادت العربيات في الساعة", "The wider the paint, the more vehicles an hour"))],
      plan: [key("", both("عربيات أكثر في الساعة: خط أعرض", "More vehicles an hour: wider paint")), key("new", both("خط جديد", "New line"))],
      change: [key("more", both("خدمة أكثر", "More service")), key("less", both("خدمة أقل", "Less service")), key("new", both("خط جديد", "New line"))],
    }[map.showing];
    $("legend").replaceChildren(...(line ? [key("more", line[root.lang].join(both(" ← ", " → ")))] : rows),
      make("span", {}, both("النقط الرمادية: أين يسكن الناس", "The grey grain is where people live")));
  }
  for (const b of document.querySelectorAll("[data-view]")) b.addEventListener("click", () => { if (chosen >= 0) choose(chosen); look(b.dataset.view); });
  for (const b of document.querySelectorAll("[data-zoom]")) b.addEventListener("click", () => map.zoom(+b.dataset.zoom));

  let asked = 0;
  /* A trip: minutes between every area and every job centre, a byte each */
  const pairs = {};
  for (const [k, v] of Object.entries(window.MASAR_PAIRS)) pairs[k] = Uint8Array.from(atob(v), (c) => c.charCodeAt(0));
  const areaName = (a) => both(a.ar, a.en || a.ar);
  const districtName = (d) => both(d[0], d[1] || d[0]);
  const workName = (w) => both(w.ar, w.en || w.ar) + (w.n > 1 ? ` ${number(w.n)}` : "");
  const homes = data.districts.map((d, i) => ({
    name: d, areas: data.areas.map((a, k) => [a, k]).filter(([a]) => a.in === i).sort((p, q) => q[0].people - p[0].people),
  }));
  const jobs = [];
  data.works.forEach((w, k) => {
    let g = jobs.find((j) => j.name[0] === w.in[0]);
    if (!g) jobs.push((g = { name: w.in, areas: [] }));
    g.areas.push([w, k]);
  });
  const order = (list) => list.map((g, i) => [districtName(g.name), i]).sort((p, q) => p[0].localeCompare(q[0], root.lang, { numeric: true }));
  const pickers = { from: [homes, areaName], to: [jobs, workName] };
  const selects = { from: ["from-district", "from-area"], to: ["to-district", "to-centre"] };
  const held = { from: 0, to: 0 }; // positions in data.areas and data.works
  const groupOf = (side) => pickers[side][0].findIndex((g) => g.areas.some(([, k]) => k === held[side]));

  function fill(side) {
    const [groups, name] = pickers[side], [first, second] = selects[side].map($), g = groupOf(side);
    first.replaceChildren(...order(groups).map(([text, i]) => make("option", { value: i }, text)));
    first.value = g;
    second.replaceChildren(...groups[g].areas.map(([a, k]) => make("option", { value: k }, name(a))));
    second.value = held[side];
  }
  for (const side of ["from", "to"]) {
    const [first, second] = selects[side].map($);
    first.addEventListener("change", () => { held[side] = pickers[side][0][first.value].areas[0][1]; fill(side); answer(true); });
    second.addEventListener("change", () => { held[side] = +second.value; answer(true); });
  }

  function answer(move) {
    const a = data.areas[held.from], w = data.works[held.to], at = held.to * data.areas.length + held.from;
    const [m, p] = [pairs.now[at], pairs.plan[at]];
    const box = $("answer");
    map.pins([[...a.at, areaName(a)], [...w.at, workName(w)]]);
    if (move) map.fit([a.at, w.at], 0.55);
    if (m === 255 && p === 255) {
      asked++;
      box.replaceChildren(make("p", {}, both("أغلب سكان هذه المنطقة لا يصلون إلى هناك بالخطوط المسجّلة، لا اليوم ولا مع الخطة.", "Most people here cannot get there on the recorded routes, today or with the plan.")));
      return;
    }
    const d = m - p;
    const words = m === 255 ? both("لم يكن أغلب السكان يصلون إلى هناك من قبل.", "Most people here could not get there before.")
      : d > 0 ? both(`أسرع بـ ${number(d)} دقيقة في المتوسط، انتظارًا ومشيًا وركوبًا.`, `${number(d)} minutes sooner on average: waiting, walking and riding.`)
      : d < 0 ? both(`أبطأ بـ ${number(-d)} دقيقة في المتوسط. الخطة تأخذ من مكان لتعطي مكانًا آخر، وهذه الرحلة ممن تخسر.`, `${number(-d)} minutes slower on average. The plan takes from one place to give to another, and this trip is one that loses.`)
      : both("لا يتغيّر زمن هذه الرحلة.", "This trip takes as long as it does today.");
    box.replaceChildren(
      make("div", { class: "big" }, ...(m === 255 || d === 0 ? [] : [make("s", {}, number(m))]), make("span", {}, number(p)), make("small", {}, both("دقيقة", "min"))),
      make("div", {}, make("p", {}, words),
        make("p", {}, both(
          `كل رحلات الصباح من هذه المنطقة: ${number(a.trip[0])} دقيقة اليوم، ${number(a.trip[1])} مع الخطة. وظائف يمكن الوصول إليها خلال ساعة: ${share(a.hour[0])} اليوم، ${share(a.hour[1])} مع الخطة.`,
          `All morning trips from this area: ${number(a.trip[0])} minutes today, ${number(a.trip[1])} with the plan. Jobs within an hour: ${share(a.hour[0])} today, ${share(a.hour[1])} with the plan.`))));
    directions(a, w);
  }
  $("trip").addEventListener("submit", (e) => e.preventDefault());

  /* Served by "masar serve", the page can also say which vehicles to take. */
  async function directions(a, w) {
    if (!("live" in root.dataset)) return;
    const turn = ++asked, box = make("div", { class: "ways" }, both("جارٍ البحث عن الطريق…", "Looking for the way…"));
    $("answer").append(box);
    let found;
    try {
      const reply = await fetch(`api/trip?${new URLSearchParams({ from: a.ar, to: w.ar })}`);
      found = await reply.json();
      if (!reply.ok) throw new Error(found.error);
    } catch (problem) {
      if (turn === asked) box.textContent = problem.message;
      return;
    }
    if (turn !== asked) return;
    const min = (v) => both(`${number(v)} دقيقة`, `${number(v)} min`);
    const stop = (s) => (s === "work" ? workName(w) : s === "home" ? areaName(a) : s);
    const step = (l) => {
      if ("walk" in l) return l.walk < 0.5 ? null : make("li", { class: "walk" }, both(`امشِ ${min(l.walk)} إلى `, `Walk ${min(l.walk)} to `), make("bdi", {}, stop(l.to)));
      const first = l.lines[0], more = l.lines.length - 1 + l.others;
      const kind = first.kind === "metro" ? both("المترو", "metro") : kindName(first.kind);
      return make("li", {}, both(`انتظر ${min(l.wait)}، ثم اركب ${kind} `, `Wait ${min(l.wait)}, then take the ${kind} `), make("bdi", {}, first.name),
        more ? both(` أو واحدًا من ${number(more)} غيره`, ` or one of ${number(more)} others`) : null,
        both(`، ${min(l.ride)} إلى `, `, ${min(l.ride)} to `), make("bdi", {}, stop(l.to)));
    };
    const way = (title, told) => make("section", {}, make("h3", {}, title, told ? ` ${min(told.minutes)}` : ""),
      told ? make("ol", {}, ...told.legs.map(step)) : make("p", {}, both("لا طريق بالخطوط المسجّلة.", "No way there on the recorded routes.")));
    box.replaceChildren(way(both("اليوم:", "Today:"), found.today), way(both("مع الخطة:", "With the plan:"), found.plan),
      make("p", {}, both("الطريق الأرجح من بيت متوسط في المنطقة. أسماء المواقف كما سُجّلت بالإنجليزية.", "The likeliest way from a typical home in the area.")));
  }

  /* Charts */
  function table(head, rows) {
    return make("details", {}, make("summary", {}, both("الأرقام في جدول", "The figures in a table")),
      make("table", {}, make("thead", {}, make("tr", {}, ...head.map((h) => make("th", { scope: "col" }, h)))),
        make("tbody", {}, ...rows.map((r) => make("tr", {}, ...r.map((c) => make("td", {}, c)))))));
  }
  function canvasFor(id, height, wide) {
    const width = Math.max(300, Math.min($(id).clientWidth || 640, wide));
    const svg = shape("svg", { viewBox: `0 0 ${width} ${height}`, role: "img" });
    return [svg, width, (x) => (ar() ? width - x : x), ar() ? ["start", "end"] : ["start", "end"]];
  }

  function steps() {
    const marks = [now.weighted, moved.weighted, ...data.lines.map((l) => l.total)];
    const H = 250, [svg, W, flip] = canvasFor("steps", H, 1100);
    const low = Math.floor(Math.min(...marks) / 2) * 2 - 2, high = Math.ceil(Math.max(...marks) / 2) * 2;
    const left = 46, y = (v) => 18 + ((high - v) / (high - low)) * (H - 58);
    const x = (i) => left + 18 + (i / (marks.length - 1)) * (W - left - 40);
    for (let v = low; v <= high; v += 4) {
      svg.append(shape("line", { x1: flip(left), x2: flip(W), y1: y(v), y2: y(v), stroke: "#1f262926" }));
      svg.append(shape("text", { x: flip(left - 10), y: y(v) + 4, "text-anchor": "end", "font-size": 13, fill: "#4d5a58" }, number(v)));
    }
    const path = marks.map((v, i) => `${i ? "L" : "M"}${flip(x(i)).toFixed(1)} ${y(v).toFixed(1)}`).join("");
    svg.append(shape("path", { d: path, fill: "none", stroke: "#1f4b92", "stroke-width": 2.5 }));
    marks.forEach((v, i) => {
      const dot = shape("circle", { cx: flip(x(i)), cy: y(v), r: i < 2 ? 6 : 4.5, fill: i === 0 ? "#e6ebe4" : "#1f4b92", stroke: "#1f4b92", "stroke-width": 2.5 });
      const what = i === 0 ? both("اليوم", "Today") : i === 1 ? both("بعد نقل الخدمة", "Service moved") : data.lines[i - 2][root.lang].join(both(" ← ", " → "));
      dot.append(shape("title", {}, `${what}: ${number(v, 1)}`));
      svg.append(dot);
    });
    svg.append(shape("text", { x: flip(x(0) + 13), y: y(marks[0]) + 5, "font-size": 14, "font-weight": 700, fill: "#1f2629" }, `${both("اليوم", "Today")} ${number(marks[0], 1)}`));
    svg.append(shape("text", { x: flip(x(1) + 13), y: y(marks[1]) - 5, "font-size": 14, "font-weight": 700, fill: "#1f2629" }, `${both("بعد نقل الخدمة", "Service moved")} ${number(marks[1], 1)}`));
    svg.append(shape("text", { x: flip(W - 4), y: H - 10, "text-anchor": "end", "font-size": 14, "font-weight": 700, fill: "#1f2629" },
      `${both(`بعد ${number(data.lines.length)} خطًا`, `After ${data.lines.length} lines`)} ${number(marks[marks.length - 1], 1)}`));
    $("steps").replaceChildren(svg, table([both("الخطوة", "Step"), both("الدقائق", "Minutes")],
      marks.map((v, i) => [i === 0 ? both("اليوم", "Today") : i === 1 ? both("بعد نقل الخدمة", "Service moved") : data.lines[i - 2][root.lang].join(both(" ← ", " → ")), number(v, 2)])));
  }

  function fifths() {
    const rows = data.fifths, names = ar()
      ? ["ينقصهم الأقل", "الخُمس الثاني", "الخُمس الثالث", "الخُمس الرابع", "ينقصهم الأكثر"]
      : ["Lack least", "Second fifth", "Third fifth", "Fourth fifth", "Lack most"];
    const line = 50, H = rows.length * line + 6, [svg, W, flip] = canvasFor("fifths", H, 620);
    const most = Math.max(...rows.map((r) => r.saved)), left = 118, scale = (W - left - 60) / most;
    rows.forEach((r, i) => {
      const y = i * line + 8, w = r.saved * scale;
      svg.append(shape("text", { x: flip(left - 12), y: y + 21, "text-anchor": "end", "font-size": 14.5, fill: "#f0ece0" }, names[i]));
      const bar = shape("rect", { x: ar() ? flip(left + w) : left, y, width: w, height: 30, rx: 3, fill: "#ffcc33" });
      bar.append(shape("title", {}, both(`${number(r.minutes, 1)} دقيقة اليوم`, `${number(r.minutes, 1)} minutes today`)));
      svg.append(bar, shape("text", { x: flip(left + w + 9), y: y + 21, "font-size": 16, "font-weight": 700, fill: "#f0ece0" }, number(r.saved, 1)));
    });
    $("fifths").replaceChildren(svg, table([both("الخُمس", "Fifth"), both("دقائق اليوم", "Minutes today"), both("توفير", "Saved")],
      rows.map((r, i) => [names[i], number(r.minutes, 1), number(r.saved, 1)])));
    const [a, b] = [rows[0].saved, rows[4].saved];
    const less = b >= a - 0.5 ? "" : both(
      " من ينقصهم الأكثر يكسبون أقل: قليل من الخطوط المسجّلة يصل إليهم، والخطة لا تنقل إلا ما هو مسجّل.",
      " Those who lack most gain less: few recorded routes reach them, and the plan can only move what was recorded.");
    $("who-lead").textContent = both(
      `الخطة لا تعرف شيئًا عن دخل الناس، ومع ذلك يهم من يستفيد. من ينقص بيوتهم الأكثر توفّر رحلتهم ${number(b, 1)} دقيقة، ومن ينقصهم الأقل ${number(a, 1)}.${less} ووظائف المدينة التي يصل إليها الشخص المتوسط خلال ساعة ترتفع من ${share(data.jobs_within_an_hour[0])} إلى ${share(data.jobs_within_an_hour[1])}.`,
      `The plan knows nothing of people’s income, but who benefits still matters. Where homes lack most, a trip gets ${number(b, 1)} minutes shorter; where they lack least, ${number(a, 1)}.${less} The share of the city’s jobs an average person can reach within an hour goes from ${share(data.jobs_within_an_hour[0])} to ${share(data.jobs_within_an_hour[1])}.`);
  }

  function wrong() {
    const rows = [{ ar: "كما في الخطة", en: "As planned", today: now.minutes, plan: plan.minutes }, ...data.wrong];
    const line = 58, H = rows.length * line + 30, [svg, W, flip] = canvasFor("wrong", H, 620);
    const all = rows.flatMap((r) => [r.today, r.plan]);
    const low = Math.floor(Math.min(...all) / 10) * 10, high = Math.ceil(Math.max(...all) / 10) * 10;
    const x = (v) => 24 + ((v - low) / (high - low)) * (W - 60);
    for (let v = low; v <= high; v += 10) {
      svg.append(shape("line", { x1: flip(x(v)), x2: flip(x(v)), y1: 6, y2: H - 26, stroke: "#f0ece022" }));
      svg.append(shape("text", { x: flip(x(v)), y: H - 6, "text-anchor": "middle", "font-size": 13, fill: "#cfcabd" }, number(v)));
    }
    rows.forEach((r, i) => {
      const y = i * line + 42;
      svg.append(shape("text", { x: flip(24), y: y - 16, "font-size": 14.5, "font-weight": i ? 400 : 700, fill: "#f0ece0" }, r[root.lang]));
      svg.append(shape("line", { x1: flip(x(r.today)), x2: flip(x(r.plan)), y1: y, y2: y, stroke: "#f0ece088", "stroke-width": 3 }));
      const a = shape("circle", { cx: flip(x(r.today)), cy: y, r: 6, fill: "#2f3032", stroke: "#f0ece0", "stroke-width": 2.5 });
      const b = shape("circle", { cx: flip(x(r.plan)), cy: y, r: 7, fill: "#ffcc33", stroke: "#2f3032", "stroke-width": 2 });
      a.append(shape("title", {}, `${both("اليوم", "Today")}: ${number(r.today, 1)}`));
      b.append(shape("title", {}, `${both("الخطة", "The plan")}: ${number(r.plan, 1)}`));
      svg.append(a, b);
      if (!i) {
        svg.append(shape("text", { x: flip(x(r.today) + 12), y: y + 5, "font-size": 13, fill: "#f0ece0" }, both("اليوم", "today")));
        svg.append(shape("text", { x: flip(x(r.plan) - 12), y: y + 5, "text-anchor": "end", "font-size": 13, "font-weight": 700, fill: "#ffcc33" }, both("الخطة", "plan")));
      }
    });
    $("wrong").replaceChildren(svg, table([both("الافتراض", "Assumption"), both("اليوم", "Today"), both("الخطة", "Plan")],
      rows.map((r) => [r[root.lang], number(r.today, 1), number(r.plan, 1)])));
    const least = Math.min(...data.wrong.map((r) => r.today - r.plan));
    $("wrong-lead").textContent = both(
      `الخطة وُضعت على رحلات محسوبة، فاختبرناها على رحلات أخرى لم تُوضع لها. في أسوأ حالة توفّر ${number(least, 1)} دقيقة في الرحلة. وللمقارنة، إضافة نفس عدد الخطوط بين أكثر الأماكن ازدحامًا بالرحلات تصل إلى ${number(simple.minutes, 1)} دقيقة، والخطة إلى ${number(plan.minutes, 1)}.`,
      `The plan was made for modelled trips, so it was tested on trips it was not made for. In the worst case it still saves ${number(least, 1)} minutes a trip. For comparison, adding as many lines between the busiest pairs of places reaches ${number(simple.minutes, 1)} minutes; the plan reaches ${number(plan.minutes, 1)}.`);
  }

  /* Photographs */
  const PHOTOS = [
    ["Jorge Láscar", "6th of October Bridge", "كوبري ٦ أكتوبر", "CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Traffic_on_the_6th_of_October_Bridge_(14608723147).jpg"],
    ["Marsupium", "Bus ticket", "تذكرة أتوبيس", "CC0", "https://commons.wikimedia.org/wiki/File:Cairo_bus_ticket_December_2021.jpg"],
    ["David Evers", "Downtown minibus", "ميني باص وسط البلد", "CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Flickr_-_Daveness_98_-_Downtown_public_transport.jpg"],
    ["Ad Meskens", "Ring Road", "الطريق الدائري", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Cairo_ring_road.JPG"],
    ["ToadetteEdit", "Ramses Square", "ميدان رمسيس", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Cairo_bus_with_GEM_advertising,_Ramses_Square.jpg"],
    ["Sherif Alyamany", "Street signs, Darb El Ahmar", "لافتات الدرب الأحمر", "Public domain", "https://commons.wikimedia.org/wiki/File:%D9%84%D8%A7%D9%81%D8%AA%D8%A7%D8%AA_%D8%A7%D9%84%D8%B4%D9%88%D8%A7%D8%B1%D8%B9_%D8%A8%D8%A7%D9%84%D8%AF%D8%B1%D8%A8_%D8%A7%D9%84%D8%A3%D8%AD%D9%85%D8%B1_01.jpg"],
  ];
  function credits() {
    $("credits").replaceChildren(...PHOTOS.map(([who, en, a, licence, url]) =>
      make("li", {}, make("a", { href: url }, both(a, en)), ` — ${who}, ${licence}`)));
  }

  function everything() {
    facts(); fleet(); tickets(); legend(); fill("from"); fill("to"); answer(false); steps(); fifths(); wrong(); credits(); map.draw();
  }
  function speak(lang) {
    root.lang = lang; root.dir = lang === "ar" ? "rtl" : "ltr";
    $("lang").textContent = lang === "ar" ? "English" : "العربية";
    document.title = both("مسار: مواصلات القاهرة بنفس العربيات", "Masar: Cairo’s transport with the vehicles it has");
    everything();
  }
  $("lang").addEventListener("click", () => {
    const next = ar() ? "en" : "ar";
    try { localStorage.setItem("masar-lang", next); } catch { /* private window */ }
    speak(next);
  });
  let kept = null;
  try { kept = localStorage.getItem("masar-lang"); } catch { /* private window */ }

  /* Start with the most populous area, going to the job centre nearest Tahrir. */
  const tahrir = data.labels.find((l) => l.en === "Tahrir");
  const far = (p) => Math.hypot(p.at[0] - tahrir.x, p.at[1] - tahrir.y);
  data.areas.forEach((a, i) => { if (a.people > data.areas[held.from].people) held.from = i; });
  data.works.forEach((w, i) => { if (far(w) < far(data.works[held.to])) held.to = i; });
  let width = innerWidth;
  addEventListener("resize", () => { if (innerWidth !== width) { width = innerWidth; steps(); fifths(); wrong(); } });
  speak(kept === "en" ? "en" : "ar");
})();

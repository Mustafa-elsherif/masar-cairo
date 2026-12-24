"use strict";
/* The map: three painted layers over the asphalt, the new lines drawn on top, two pins. */
window.makeMap = function (canvas, data, number) {
  const { wide, tall } = data.map;
  const pen = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const layers = {};
  const view = { x: 1130, y: 830, k: 1 }; // the middle of the canvas, in map pixels
  const state = { show: "plan", mix: { today: 0, plan: 1, change: 0 }, line: -1, hover: -1, pins: [] };
  let W = 0, H = 0, ratio = 1, asked = false, least = 0.1;

  const lines = data.lines.map((l) => {
    const p = [];
    for (let i = 0, x = 0, y = 0; i < l.way.length; i += 2) {
      x += l.way[i]; y += l.way[i + 1];
      p.push([x / 10, y / 10]);
    }
    return p;
  });

  for (const name of ["ground", "today", "plan", "change"]) {
    const image = new Image();
    image.decoding = "async";
    image.onload = () => { layers[name] = image; draw(); };
    image.src = `map/${name}.webp`;
  }

  function resize() {
    const box = canvas.getBoundingClientRect();
    const fresh = W === 0;
    W = box.width; H = box.height;
    ratio = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(W * ratio); canvas.height = Math.round(H * ratio);
    least = Math.min(W / wide, H / tall) * 0.98;
    if (fresh) view.k = Math.max(least, Math.min(W / 1330, H / 1010));
    hold();
    draw();
  }

  function hold() {
    view.k = Math.min(6, Math.max(least, view.k));
    const w = W / view.k / 2, h = H / view.k / 2;
    view.x = w * 2 >= wide ? wide / 2 : Math.min(wide - w, Math.max(w, view.x));
    view.y = h * 2 >= tall ? tall / 2 : Math.min(tall - h, Math.max(h, view.y));
  }

  const toX = (x) => (x - view.x) * view.k + W / 2;
  const toY = (y) => (y - view.y) * view.k + H / 2;

  function draw() {
    if (!asked) { asked = true; requestAnimationFrame(paint); }
  }

  function paint() {
    asked = false;
    pen.setTransform(ratio, 0, 0, ratio, 0, 0);
    pen.fillStyle = "#2f3032";
    pen.fillRect(0, 0, W, H);
    const at = [toX(0), toY(0), wide * view.k, tall * view.k];
    pen.imageSmoothingQuality = "high";
    if (layers.ground) pen.drawImage(layers.ground, ...at);
    if (state.mix.change > 0) {
      pen.fillStyle = `rgba(24,25,27,${0.3 * state.mix.change})`;
      pen.fillRect(0, 0, W, H);
    }
    for (const name of ["today", "plan", "change"]) {
      if (layers[name] && state.mix[name] > 0) {
        pen.globalAlpha = state.mix[name] * (state.line >= 0 ? 0.35 : 1);
        pen.drawImage(layers[name], ...at);
      }
    }
    pen.globalAlpha = 1;
    const fresh = 1 - state.mix.today;
    if (fresh > 0) {
      lines.forEach((_, i) => {
        if (i !== state.line) trace(i, i === state.hover ? 1 : (state.line >= 0 ? 0.25 : 0.95) * fresh, i === state.hover);
      });
    }
    if (state.line >= 0) trace(state.line, 1, true);
    names(state.line >= 0 ? [] : state.pins.map(([x, y]) => [toX(x), toY(y) - 22, 60]));
    if (state.line >= 0) ends(state.line);
    else state.pins.forEach(pin);
  }

  function trace(i, alpha, strong) {
    const width = Math.max(2, Math.min(6, 2.4 * Math.sqrt(view.k))) * (strong ? 1.7 : 1);
    pen.beginPath();
    for (const [x, y] of lines[i]) pen.lineTo(toX(x), toY(y));
    pen.lineJoin = pen.lineCap = "round";
    pen.globalAlpha = alpha;
    pen.strokeStyle = "#1a1b1d"; pen.lineWidth = width + 3; pen.stroke();
    pen.strokeStyle = strong ? "#ffcc33" : "#ff9b4a"; pen.lineWidth = width; pen.stroke();
    pen.globalAlpha = 1;
  }

  function words(text, x, y, size, colour = "#f0ece0", align = "center") {
    pen.font = `700 ${size}px Cairo, sans-serif`;
    pen.textAlign = align; pen.textBaseline = "middle"; pen.lineJoin = "round";
    pen.strokeStyle = "#1f2022"; pen.lineWidth = 4; pen.strokeText(text, x, y);
    pen.fillStyle = colour; pen.fillText(text, x, y);
  }

  function names(taken) {
    const speech = document.documentElement.lang;
    for (const p of data.labels) {
      if (p.close && view.k < 0.75) continue;
      const x = toX(p.x), y = toY(p.y);
      if (x < 30 || y < (Math.abs(x - W / 2) > W / 2 - 330 ? 76 : 10) || x > W - 30 || y > H - 40) continue;
      const size = p.close ? 12.5 : 14;
      pen.font = `700 ${size}px Cairo, sans-serif`;
      const w = pen.measureText(p[speech]).width / 2 + 5;
      if (taken.some((t) => Math.abs(t[0] - x) < t[2] + w && Math.abs(t[1] - y) < 19)) continue;
      taken.push([x, y, w]);
      words(p[speech], x, y, size, p.close ? "#d6d2c6" : "#ffffff");
    }
  }

  function ends(i) {
    const way = lines[i], speech = document.documentElement.lang;
    [way[0], way[way.length - 1]].forEach(([x, y], k) => {
      pen.beginPath(); pen.arc(toX(x), toY(y), 7, 0, 7);
      pen.fillStyle = "#ffcc33"; pen.fill(); pen.lineWidth = 3; pen.strokeStyle = "#1a1b1d"; pen.stroke();
      const px = Math.min(W - 90, Math.max(90, toX(x)));
      words(data.lines[i][speech][k], px, toY(y) - 20, 14, "#ffcc33");
    });
  }

  function pin([x, y, text], i) {
    const px = toX(x), py = toY(y);
    pen.font = "700 14px Cairo, sans-serif";
    const w = pen.measureText(text).width + 22;
    const left = Math.min(W - w - 6, Math.max(6, px - w / 2));
    pen.fillStyle = i ? "#a5323f" : "#1f4b92";
    pen.fillRect(left, py - 45, w, 29);
    pen.strokeStyle = "#f3efe4"; pen.lineWidth = 1.5; pen.strokeRect(left + 3, py - 42, w - 6, 23);
    pen.beginPath(); pen.moveTo(px - 6, py - 16); pen.lineTo(px + 6, py - 16); pen.lineTo(px, py - 4); pen.fill();
    pen.fillStyle = "#f3efe4"; pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.fillText(text, left + w / 2, py - 30);
    pen.beginPath(); pen.arc(px, py, 4, 0, 7); pen.fill();
  }

  function glide(change, time = 420) {
    const start = performance.now();
    if (still) { change(1); draw(); return; }
    (function step(now) {
      const t = Math.min(1, Math.max(0, (now - start) / time));
      change(t * t * (3 - 2 * t)); draw();
      if (t < 1) requestAnimationFrame(step);
    })(start);
  }

  function show(name) {
    const from = { ...state.mix };
    state.show = name;
    glide((t) => {
      for (const n of Object.keys(from)) state.mix[n] = from[n] + ((n === name ? 1 : 0) - from[n]) * t;
    });
  }

  function fit(points, room = 0.72) {
    const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const k = Math.min(3, Math.min((W * room) / (x1 - x0 + 40), (H * room) / (y1 - y0 + 40)));
    const from = { ...view }, to = { x: (x0 + x1) / 2, y: (y0 + y1) / 2, k: Math.max(least, k) };
    glide((t) => {
      view.k = from.k * (to.k / from.k) ** t;
      view.x = from.x + (to.x - from.x) * t; view.y = from.y + (to.y - from.y) * t;
      hold();
    });
  }

  function zoom(by, x = W / 2, y = H / 2) {
    if (!by) { fit([[0, 0], [wide, tall]], 1); return; }
    const from = view.k, mx = view.x + (x - W / 2) / from, my = view.y + (y - H / 2) / from;
    const to = Math.min(6, Math.max(least, from * by));
    glide((t) => {
      view.k = from * (to / from) ** t;
      view.x = mx - (x - W / 2) / view.k; view.y = my - (y - H / 2) / view.k;
      hold();
    }, 220);
  }

  function pick(x, y) { // the new line under the pointer, if any
    if (state.mix.today > 0.5) return -1;
    let best = -1, near = 10;
    lines.forEach((way, i) => {
      for (let k = 1; k < way.length; k++) {
        const ax = toX(way[k - 1][0]), ay = toY(way[k - 1][1]);
        const bx = toX(way[k][0]) - ax, by = toY(way[k][1]) - ay;
        const t = Math.min(1, Math.max(0, ((x - ax) * bx + (y - ay) * by) / (bx * bx + by * by || 1)));
        const d = Math.hypot(ax + t * bx - x, ay + t * by - y);
        if (d < near) { near = d; best = i; }
      }
    });
    return best;
  }

  const down = new Map();
  let moved = 0, gap = 0;
  const place = (e) => { const b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
  canvas.addEventListener("pointerdown", (e) => {
    down.set(e.pointerId, place(e)); moved = 0; gap = 0;
    if (e.pointerType === "mouse") canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    const [x, y] = place(e);
    if (!down.has(e.pointerId)) {
      const i = pick(x, y);
      if (i !== state.hover) { state.hover = i; canvas.style.cursor = i >= 0 ? "pointer" : ""; draw(); }
      return;
    }
    const [ox, oy] = down.get(e.pointerId);
    down.set(e.pointerId, [x, y]);
    moved += Math.abs(x - ox) + Math.abs(y - oy);
    if (down.size === 1 && e.pointerType !== "mouse") return; // one finger scrolls the page
    canvas.classList.add("moving");
    view.x -= (x - ox) / view.k / down.size; view.y -= (y - oy) / view.k / down.size;
    if (down.size === 2) {
      const [a, b] = [...down.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (gap) {
        const cx = (a[0] + b[0]) / 2 - W / 2, cy = (a[1] + b[1]) / 2 - H / 2, k = view.k;
        view.k = Math.min(6, Math.max(least, k * d / gap));
        view.x += cx / k - cx / view.k; view.y += cy / k - cy / view.k;
      }
      gap = d;
    }
    hold(); draw();
  });
  const up = (e) => {
    if (down.delete(e.pointerId) && e.type === "pointerup" && moved < 6) {
      const i = pick(...place(e));
      if (state.line >= 0 || i >= 0) canvas.dispatchEvent(new CustomEvent("line", { detail: i }));
    }
    canvas.classList.remove("moving"); gap = 0;
  };
  for (const kind of ["pointerup", "pointercancel"]) canvas.addEventListener(kind, up);
  canvas.addEventListener("pointerleave", () => { if (state.hover >= 0) { state.hover = -1; draw(); } });
  canvas.addEventListener("dblclick", (e) => zoom(1.8, ...place(e)));
  canvas.addEventListener("wheel", (e) => {
    if (!e.ctrlKey && !e.metaKey) return; // a plain wheel scrolls the page
    e.preventDefault();
    const [x, y] = place(e), k = view.k;
    view.k = Math.min(6, Math.max(least, k * Math.exp(-e.deltaY / 240)));
    view.x += (x - W / 2) * (1 / k - 1 / view.k); view.y += (y - H / 2) * (1 / k - 1 / view.k);
    hold(); draw();
  }, { passive: false });
  canvas.addEventListener("keydown", (e) => {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (step) { view.x += (step[0] * 60) / view.k; view.y += (step[1] * 60) / view.k; hold(); draw(); }
    else if (e.key === "+" || e.key === "=") zoom(1.6);
    else if (e.key === "-") zoom(0.625);
    else if (e.key === "Escape") canvas.dispatchEvent(new CustomEvent("line", { detail: -1 }));
    else return;
    e.preventDefault();
  });

  new ResizeObserver(resize).observe(canvas);
  document.fonts.ready.then(draw);
  return {
    draw, show, zoom, fit,
    line(i) { state.line = i; if (i >= 0) fit(lines[i]); draw(); },
    pins(list) { state.pins = list; draw(); },
    get showing() { return state.show; },
  };
};

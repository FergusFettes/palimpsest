// The map of Britain for choosing a place. Positions are metres on the British grid.
"use strict";
class Picker {
  constructor(el) {
    this.el = el; this.x = el.getContext("2d"); this.box = [327000, 507000, 337000, 517000]; this.cell = 100; this.fixed = false; this.pin = null; this.changed = () => {}; this.cam = null; let d = null;
    const at = e => { const R = el.getBoundingClientRect(); return [e.clientX - R.left, e.clientY - R.top]; };
    el.onpointerdown = e => { if (!this.img) return; const [px, py] = at(e); d = {px, py, part: this.part(px, py), box: [...this.box], cam: {...this.cam}, m: false}; el.setPointerCapture(e.pointerId); };
    el.onpointermove = e => {
      if (!this.img) return; const [px, py] = at(e); if (!d) { const p = this.part(px, py); el.style.cursor = !p ? "grab" : p === "in" ? "move" : p === "00" || p === "11" ? "nesw-resize" : "nwse-resize"; return; }
      const dx = (px - d.px) / this.cam.s, dy = (d.py - py) / this.cam.s; if (Math.hypot(px - d.px, py - d.py) > 4) d.m = true; if (!d.m) return;
      if (!d.part) { this.cam.x = d.cam.x - dx; this.cam.y = d.cam.y - dy; } else if (d.part === "in") this.move(d.box[0] + dx, d.box[1] + dy, d.box);
      else { const b = [...d.box], i = d.part[0] === "1" ? 2 : 0, j = d.part[1] === "1" ? 3 : 1, k = this.snap(); b[i] = Math.round((b[i] + dx) / k) * k; b[j] = Math.round((b[j] + dy) / k) * k; const least = 10 * this.cell; if (i) b[2] = Math.max(b[0] + least, b[2]); else b[0] = Math.min(b[2] - least, b[0]); if (j === 3) b[3] = Math.max(b[1] + least, b[3]); else b[1] = Math.min(b[3] - least, b[1]); this.box = this.inside(b); this.changed(); }
      this.draw();
    };
    el.onpointerup = e => { const o = d; d = null; if (!o || o.m) return; const [x, y] = this.toMap(...at(e)); this.centre(x, y); this.changed(true); this.draw(); };
    el.addEventListener("wheel", e => { e.preventDefault(); if (this.img) this.zoom(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .002)), ...at(e)); }, {passive: false});
    el.onkeydown = e => { const k = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}[e.key]; if (k) { e.preventDefault(); this.move(this.box[0] + k[0] * 1000, this.box[1] + k[1] * 1000); this.changed(); this.draw(); } else if (e.key === "+" || e.key === "=" || e.key === "-") this.zoom(e.key === "-" ? .75 : 1.33, el.clientWidth / 2, el.clientHeight / 2); };
  }
  snap() { return Math.max(1000, this.cell); }
  load({nx, ny, x0, y1}, z, land) {
    Object.assign(this, {nx, ny, x0, y1}); const c = document.createElement("canvas"); c.width = nx; c.height = ny; const g = c.getContext("2d"), m = g.createImageData(nx, ny), P = [[203, 207, 153], [212, 196, 148], [189, 168, 138], [204, 199, 189]], H = [0, 220, 520, 950];
    for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) {
      const i = y * nx + x, h = z[i] - 100, l = land[i] / 255, q = z[i + (x < nx - 1 ? 1 : 0)] - z[i - (x ? 1 : 0)], r = z[i + (y < ny - 1 ? nx : 0)] - z[i - (y ? nx : 0)], sh = Math.max(.62, Math.min(1.2, 1 + (q + r) / 900));
      let k = 0; while (k < 2 && h > H[k + 1]) k++; const f = Math.max(0, Math.min(1, (h - H[k]) / (H[k + 1] - H[k]))); for (let j = 0; j < 3; j++) m.data[4 * i + j] = l * sh * (P[k][j] + (P[k + 1][j] - P[k][j]) * f) + (1 - l) * [148, 188, 205][j]; m.data[4 * i + 3] = 255;
    }
    g.putImageData(m, 0, 0); this.img = c; this.z = z; this.land = land;
  }
  fit() { const w = this.el.clientWidth, h = this.el.clientHeight, W = this.nx * 1000, H = this.ny * 1000; this.min = Math.min(w / W, h / H) * .96; if (!this.cam) this.cam = {x: this.x0 + W / 2, y: this.y1 - H / 2, s: this.min}; }
  look(km = 60) { const b = this.box, w = Math.max(b[2] - b[0], b[3] - b[1]); this.fit(); this.cam = {x: (b[0] + b[2]) / 2, y: (b[1] + b[3]) / 2, s: Math.min(this.el.clientWidth, this.el.clientHeight) / Math.max(km * 1000, 2.4 * w)}; this.draw(); }
  toMap(px, py) { const c = this.cam; return [c.x + (px - this.el.clientWidth / 2) / c.s, c.y - (py - this.el.clientHeight / 2) / c.s]; }
  toPx(x, y) { const c = this.cam; return [(x - c.x) * c.s + this.el.clientWidth / 2, (c.y - y) * c.s + this.el.clientHeight / 2]; }
  zoom(f, px, py) { const [x, y] = this.toMap(px, py), c = this.cam; c.s = Math.max(this.min, Math.min(.03, c.s * f)); c.x = x - (px - this.el.clientWidth / 2) / c.s; c.y = y + (py - this.el.clientHeight / 2) / c.s; this.draw(); }
  part(px, py) { if (this.fixed) return null; const [a, b] = this.toPx(this.box[0], this.box[1]), [c, d] = this.toPx(this.box[2], this.box[3]), n = (u, v) => Math.abs(u - v) < 9; for (const [i, x] of [[0, a], [1, c]]) for (const [j, y] of [[0, b], [1, d]]) if (n(px, x) && n(py, y)) return `${i}${j}`; return px > a && px < c && py > d && py < b ? "in" : null; }
  inside(b) { return [Math.max(this.x0, b[0]), Math.max(this.y1 - this.ny * 1000, b[1]), Math.min(this.x0 + this.nx * 1000, b[2]), Math.min(this.y1, b[3])]; }
  move(x, y, of = this.box) { const k = this.snap(), w = of[2] - of[0], h = of[3] - of[1], X = Math.max(this.x0, Math.min(this.x0 + this.nx * 1000 - w, Math.round(x / k) * k)), Y = Math.max(this.y1 - this.ny * 1000, Math.min(this.y1 - h, Math.round(y / k) * k)); this.box = [X, Y, X + w, Y + h]; }
  centre(x, y) { const b = this.box; this.move(x - (b[2] - b[0]) / 2, y - (b[3] - b[1]) / 2); }
  size(w, h) { const b = this.box, k = this.snap(), W = Math.round(w * 1000 / k) * k, H = Math.round(h * 1000 / k) * k, x = Math.round(((b[0] + b[2] - W) / 2) / k) * k, y = Math.round(((b[1] + b[3] - H) / 2) / k) * k; this.box = [x, y, x + W, y + H]; this.move(x, y); this.draw(); }
  draw() {
    if (!this.img || !this.el.clientWidth) return; const r = Math.min(2, devicePixelRatio || 1), w = this.el.clientWidth, h = this.el.clientHeight, x = this.x, c = this.cam; if (this.el.width !== Math.round(w * r)) this.el.width = Math.round(w * r); if (this.el.height !== Math.round(h * r)) this.el.height = Math.round(h * r);
    x.setTransform(r, 0, 0, r, 0, 0); x.fillStyle = "#94bccd"; x.fillRect(0, 0, w, h); x.imageSmoothingEnabled = c.s < .02; x.imageSmoothingQuality = "high"; const [a, b] = this.toPx(this.x0, this.y1); x.drawImage(this.img, a, b, this.nx * 1000 * c.s, this.ny * 1000 * c.s);
    if (!this.fixed) { const B = this.box, [l, t] = this.toPx(B[0], B[3]), W = (B[2] - B[0]) * c.s, H = (B[3] - B[1]) * c.s; x.fillStyle = "#b0134f22"; x.fillRect(l, t, W, H); x.lineWidth = 4; x.strokeStyle = "#f7f6f0"; x.strokeRect(l, t, W, H); x.lineWidth = 2; x.strokeStyle = "#b0134f"; x.strokeRect(l, t, W, H); if (W > 26) for (const [i, j] of [[0, 0], [W, 0], [0, H], [W, H]]) { x.fillStyle = "#f7f6f0"; x.fillRect(l + i - 4.5, t + j - 4.5, 9, 9); x.strokeRect(l + i - 4.5, t + j - 4.5, 9, 9); } }
    if (this.pin) { const [q, s] = this.toPx(this.pin.x, this.pin.y); x.beginPath(); x.arc(q, s, 4, 0, 7); x.fillStyle = "#1c2733"; x.fill(); x.font = "600 13px 'Gill Sans','Gill Sans MT',sans-serif"; x.lineWidth = 3.5; x.strokeStyle = "#f7f6f0e0"; x.lineJoin = "round"; x.strokeText(this.pin.n, q + 8, s + 4); x.fillText(this.pin.n, q + 8, s + 4); }
    const k = [1, 2, 5, 10, 20, 50, 100, 200].findLast(k => k * 1000 * c.s < 120) || 1; x.fillStyle = "#1c2733"; x.fillRect(12, h - 14, k * 1000 * c.s, 2); x.font = "500 11.5px 'Avenir Next',sans-serif"; x.fillText(`${k} km`, 12, h - 19);
  }
}

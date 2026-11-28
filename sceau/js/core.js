/* Sceau — noyau : espace de noms, géométrie, aides de tracé.
 * Tous les fichiers s'attachent à l'objet global SC, ce qui permet de les
 * charger tels quels dans le navigateur (file://) et dans Node (outils d'audit).
 */
(function (root) {
  'use strict';
  const SC = (root.SC = root.SC || {});

  const r2 = (n) => Math.round(n * 100) / 100;
  const rad = (deg) => (deg * Math.PI) / 180;
  const pt = (cx, cy, r, deg) => [r2(cx + r * Math.cos(rad(deg))), r2(cy + r * Math.sin(rad(deg)))];

  // ---- Aides de tracé (coordonnées d'un glyphe : boîte [-50, 50]²) ----
  const P = {
    pt,
    line: (x1, y1, x2, y2) => `M${r2(x1)} ${r2(y1)}L${r2(x2)} ${r2(y2)}`,
    poly(pts, close = true) {
      return 'M' + pts.map((p) => `${r2(p[0])} ${r2(p[1])}`).join('L') + (close ? 'Z' : '');
    },
    circle(cx, cy, r) {
      return `M${r2(cx - r)} ${r2(cy)}a${r2(r)} ${r2(r)} 0 1 0 ${r2(2 * r)} 0a${r2(r)} ${r2(r)} 0 1 0 ${r2(-2 * r)} 0Z`;
    },
    ellipse(cx, cy, rx, ry) {
      return `M${r2(cx - rx)} ${r2(cy)}a${r2(rx)} ${r2(ry)} 0 1 0 ${r2(2 * rx)} 0a${r2(rx)} ${r2(ry)} 0 1 0 ${r2(-2 * rx)} 0Z`;
    },
    // arc de a0 à a1 (degrés, sens horaire à l'écran si a1 > a0)
    arc(cx, cy, r, a0, a1) {
      const p0 = pt(cx, cy, r, a0);
      const p1 = pt(cx, cy, r, a1);
      const large = Math.abs(a1 - a0) > 180 ? 1 : 0;
      const sweep = a1 > a0 ? 1 : 0;
      return `M${p0[0]} ${p0[1]}A${r2(r)} ${r2(r)} 0 ${large} ${sweep} ${p1[0]} ${p1[1]}`;
    },
    // pointe de flèche : sommet (x, y), direction deg
    head(x, y, deg, len = 14, spread = 32) {
      const a = pt(x, y, len, deg + 180 - spread);
      const b = pt(x, y, len, deg + 180 + spread);
      return `M${a[0]} ${a[1]}L${r2(x)} ${r2(y)}L${b[0]} ${b[1]}`;
    },
    // flèche courbe le long d'un arc, pointe à la fin
    arcArrow(cx, cy, r, a0, a1, len = 13) {
      const end = pt(cx, cy, r, a1);
      const dir = a1 > a0 ? a1 + 90 : a1 - 90;
      return P.arc(cx, cy, r, a0, a1) + P.head(end[0], end[1], dir, len);
    },
    ngon(n, r, rot = -90, cx = 0, cy = 0) {
      const out = [];
      for (let i = 0; i < n; i++) out.push(pt(cx, cy, r, rot + (360 * i) / n));
      return out;
    },
    star(n, r1, r2_, rot = -90, cx = 0, cy = 0) {
      const out = [];
      for (let i = 0; i < 2 * n; i++) out.push(pt(cx, cy, i % 2 ? r2_ : r1, rot + (180 * i) / n));
      return out;
    },
    rect: (x, y, w, h) => `M${r2(x)} ${r2(y)}h${r2(w)}v${r2(h)}h${r2(-w)}Z`,
  };
  SC.P = P;
  SC.r2 = r2;
  SC.rad = rad;

  // ---- Parties de glyphe ----
  // S : trait, F : plein, D : trait en pointillés, K : trait "évidé" (couleur du fond),
  // KF : plein évidé, W : trait fin.
  SC.part = {
    S: (d) => ({ d, t: 's' }),
    F: (d) => ({ d, t: 'f' }),
    D: (d) => ({ d, t: 'd' }),
    K: (d) => ({ d, t: 'k' }),
    KF: (d) => ({ d, t: 'kf' }),
    W: (d) => ({ d, t: 'w' }),
  };

  SC.esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  SC.clone = (o) => JSON.parse(JSON.stringify(o));

  // JSON stable (clés triées) pour comparer deux figures
  SC.stable = function stable(v) {
    if (Array.isArray(v)) return '[' + v.map(stable).join(',') + ']';
    if (v && typeof v === 'object') {
      return '{' + Object.keys(v).sort().filter((k) => v[k] !== undefined).map((k) => JSON.stringify(k) + ':' + stable(v[k])).join(',') + '}';
    }
    return JSON.stringify(v);
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC;
})(typeof window !== 'undefined' ? window : globalThis);

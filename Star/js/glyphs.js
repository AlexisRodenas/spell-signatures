/* Star — dessin des glyphes, chiffres cisterciens et dés. */
(function (root) {
  'use strict';
  const SC = root.SC;
  const p = SC.P;
  const r2 = SC.r2;

  // ---------- Thèmes ----------
  // Star : papier blanc et encre noire, comme les figures du spell signature.
  SC.themes = {
    light: { paper: '#ffffff', paper2: '#ffffff', ink: '#141414', faint: '#c4c4c4', hi: '#e0a400' },
    dark: { paper: '#131217', paper2: '#131217', ink: '#ece8df', faint: '#4b4853', hi: '#ffcc33' },
  };

  // éclaircit une couleur pour le thème sombre
  function lighten(hex, k) {
    const n = parseInt(hex.slice(1), 16);
    const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.round(v + (255 - v) * k));
    return '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('');
  }
  SC.tone = function tone(color, theme) {
    if (!color) return theme.ink;
    return theme === SC.themes.dark ? lighten(color, 0.35) : color;
  };

  // ---------- Chiffres cisterciens ----------
  // Une seule figure pour 1 à 9999 : une hampe verticale, les unités en haut à
  // droite, les dizaines en haut à gauche, les centaines en bas à droite, les
  // milliers en bas à gauche.
  const CW = 26; // largeur d'un bras
  const TOP = -46;
  const BOT = 46;
  function quadrant(digit, sx, sy) {
    const y0 = sy > 0 ? TOP : BOT;
    const y1 = sy > 0 ? TOP + CW : BOT - CW;
    const x1 = sx * CW;
    let d = '';
    if ([1, 5, 7, 9].includes(digit)) d += p.line(0, y0, x1, y0);
    if ([2, 8, 9].includes(digit)) d += p.line(0, y1, x1, y1);
    if (digit === 3) d += p.line(0, y0, x1, y1);
    if (digit === 4 || digit === 5) d += p.line(0, y1, x1, y0);
    if ([6, 7, 8, 9].includes(digit)) d += p.line(x1, y0, x1, y1);
    return d;
  }
  SC.cistercian = function cistercian(n) {
    n = Math.max(0, Math.floor(n));
    let d = p.line(0, TOP, 0, BOT);
    if (n === 0) return d + p.circle(0, 0, 8);
    const u = n % 10, t = Math.floor(n / 10) % 10, h = Math.floor(n / 100) % 10, k = Math.floor(n / 1000) % 10;
    d += quadrant(u, 1, 1) + quadrant(t, -1, 1) + quadrant(h, 1, -1) + quadrant(k, -1, -1);
    return d;
  };

  // largeur (en fraction de la hauteur) d'un nombre selon le mode d'affichage
  SC.numAspect = function numAspect(n, mode) {
    if (mode === 'arabic') return 0.56 * String(SC.numText(n)).length + 0.06;
    return 0.62;
  };
  SC.numText = function numText(n) {
    return Number.isInteger(n) ? String(n) : String(r2(n));
  };
  // intervalle de valeurs (issue d'un tirage, « 2-6 ») : deux nombres reliés par un tiret
  const RANGE_GAP = 0.46;
  SC.rangeAspect = (a, b, mode) => SC.numAspect(a, mode) + RANGE_GAP + SC.numAspect(b, mode);

  // ---------- Dés ----------
  SC.diePath = function diePath(d) {
    switch (d) {
      case 4: return p.poly(p.ngon(3, 46, -90, 0, 8));
      case 6: return p.rect(-34, -34, 68, 68);
      case 8: return p.poly([[0, -46], [34, 0], [0, 46], [-34, 0]]);
      case 10: return p.poly([[0, -46], [38, -6], [0, 46], [-38, -6]]) + p.line(-38, -6, 38, -6);
      case 12: return p.poly(p.ngon(5, 44, -90, 0, 3));
      case 20: return p.poly(p.ngon(6, 44, 0)) + p.poly(p.ngon(3, 26, -90, 0, 4));
      case 100: return p.circle(0, 0, 38) + p.circle(0, 0, 24);
      default: return p.circle(0, 0, 36);
    }
  };
  SC.dieAspect = (d) => (d === 10 ? 0.86 : d === 20 ? 0.92 : 0.8);

  // ---------- Rendu d'un glyphe ----------
  // parts : liste de {d, t}. (x, y) = centre, size = hauteur en px du viewBox.
  // Options d'une partie (glyphes composés) : tf = {x, y, k} la place et
  // l'échelle d'un sous-glyphe dans la boîte ; sw = facteur d'épaisseur du trait.
  SC.drawParts = function drawParts(parts, x, y, size, color, theme, extra = '') {
    const s = size / 100;
    const px = Math.max(1.4, Math.min(5.6, 0.07 * size));
    const sw0 = px / s;
    let out = `<g transform="translate(${r2(x)} ${r2(y)}) scale(${r2(s * 1000) / 1000})"${extra}>`;
    for (const q of parts) {
      const k = q.tf ? q.tf.k : 1;
      const sw = r2((sw0 * (q.sw || 1)) / k);
      let el = '';
      if (q.t === 's') el = `<path d="${q.d}" fill="none" stroke="${color}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`;
      else if (q.t === 'w') el = `<path d="${q.d}" fill="none" stroke="${color}" stroke-width="${r2(sw * 0.62)}" stroke-linecap="round" stroke-linejoin="round"/>`;
      else if (q.t === 'd') el = `<path d="${q.d}" fill="none" stroke="${color}" stroke-width="${sw}" stroke-dasharray="${r2(sw * 1.5)} ${r2(sw * 1.25)}" stroke-linecap="butt" stroke-linejoin="round"/>`;
      else if (q.t === 'f') el = `<path d="${q.d}" fill="${color}" fill-rule="evenodd" stroke="${color}" stroke-width="${r2(sw * 0.4)}" stroke-linejoin="round"/>`;
      else if (q.t === 'k') el = `<path d="${q.d}" fill="none" stroke="${theme.paper}" stroke-width="${r2(sw * 1.3)}" stroke-linecap="round" stroke-linejoin="round"/>`;
      else if (q.t === 'kf') el = `<path d="${q.d}" fill="${theme.paper}" stroke="none"/>`;
      out += q.tf ? `<g transform="translate(${r2(q.tf.x)} ${r2(q.tf.y)}) scale(${r2(k * 1000) / 1000})">${el}</g>` : el;
    }
    return out + '</g>';
  };

  // Rendu d'un « jeton » positionné par la mise en page
  // tok : {kind:'g'|'num'|'die', id|n|d, x, y, h, color}
  SC.drawToken = function drawToken(tok, theme, mode) {
    const color = tok.color || theme.ink;
    const attrs = (tok.ref ? ` data-ref="${SC.esc(tok.ref)}"` : '') + (tok.tok != null ? ` data-tok="${tok.tok}"` : '');
    if (tok.kind === 'num') {
      if (mode === 'arabic') {
        const fs = tok.h * 0.92;
        return `<text x="${r2(tok.x)}" y="${r2(tok.y + fs * 0.35)}" font-size="${r2(fs)}" text-anchor="middle" fill="${color}" font-family="Georgia, 'Times New Roman', serif" font-weight="600"${attrs}>${SC.numText(tok.n)}</text>`;
      }
      return SC.drawParts([{ d: SC.cistercian(tok.n), t: 's' }], tok.x, tok.y, tok.h, color, theme, attrs);
    }
    if (tok.kind === 'frac') {
      // fraction (FP 1/4…) : deux petits nombres de part et d'autre d'une barre
      const hh = tok.h * 0.46;
      const top = Object.assign({}, tok, { kind: 'num', n: tok.a, y: tok.y - tok.h * 0.27, h: hh, ref: null, tok: null });
      const bot = Object.assign({}, tok, { kind: 'num', n: tok.b, y: tok.y + tok.h * 0.27, h: hh, ref: null, tok: null });
      const bar = `<path d="M${r2(tok.x - tok.w * 0.45)} ${r2(tok.y)}L${r2(tok.x + tok.w * 0.45)} ${r2(tok.y)}" stroke="${color}" stroke-width="${r2(Math.max(1.4, tok.h * 0.05))}"/>`;
      return `<g${attrs}>${SC.drawToken(top, theme, mode)}${bar}${SC.drawToken(bot, theme, mode)}</g>`;
    }
    if (tok.kind === 'die') {
      return SC.drawParts([{ d: SC.diePath(tok.d), t: 's' }], tok.x, tok.y, tok.h, color, theme, attrs);
    }
    if (tok.kind === 'range') {
      // « a–b » : le premier nombre, un tiret, le second (même hauteur que le jeton)
      const h = tok.h;
      const wa = SC.numAspect(tok.a, mode) * h;
      const wb = SC.numAspect(tok.b, mode) * h;
      const x0 = tok.x - (wa + RANGE_GAP * h + wb) / 2;
      const left = Object.assign({}, tok, { kind: 'num', n: tok.a, x: x0 + wa / 2, w: wa, ref: null, tok: null });
      const right = Object.assign({}, tok, { kind: 'num', n: tok.b, x: x0 + wa + RANGE_GAP * h + wb / 2, w: wb, ref: null, tok: null });
      const xm = x0 + wa + (RANGE_GAP * h) / 2;
      const dash = `<path d="M${r2(xm - 0.15 * h)} ${r2(tok.y)}L${r2(xm + 0.15 * h)} ${r2(tok.y)}" stroke="${color}" stroke-width="${r2(Math.max(1.4, 0.07 * h))}" stroke-linecap="round"/>`;
      return `<g${attrs}>${SC.drawToken(left, theme, mode)}${dash}${SC.drawToken(right, theme, mode)}</g>`;
    }
    const it = SC.lex.get(tok.id);
    if (!it) return '';
    return SC.drawParts(it.parts, tok.x, tok.y, tok.h, color, theme, attrs);
  };

  // Petit SVG autonome d'un glyphe (pour le lexique et l'éditeur)
  SC.glyphIcon = function glyphIcon(id, size, theme, colorOverride) {
    const it = SC.lex.get(id);
    if (!it) return '';
    const w = Math.ceil(size * Math.max(1, it.aspect));
    const color = colorOverride || SC.tone(it.color || (SC.lex.cats[it.cat] || {}).color, theme);
    return `<svg class="ico" viewBox="0 0 ${w} ${size}" width="${w}" height="${size}">${SC.drawParts(it.parts, w / 2, size / 2, size * 0.86, color, theme)}</svg>`;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC;
})(typeof window !== 'undefined' ? window : globalThis);

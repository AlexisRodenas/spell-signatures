/* Star — rendu : scène → SVG. Fonction pure (même arbre = même image). */
(function (root) {
  'use strict';
  const SC = root.SC;
  const r2 = SC.r2;

  // probe : la figure de l'application porte en plus, pour le survol, l'indice
  // du jeton de chaque perle (data-tok) et le sens de chaque trait (data-say)
  function shapeSVG(s, probe) {
    let ref = s.ref ? ` data-ref="${SC.esc(s.ref)}"` : '';
    if (probe) ref += (s.tok != null ? ` data-tok="${s.tok}"` : '') + (s.say ? ` data-say="${SC.esc(s.say)}"` : '');
    const cls = s.cell ? ' class="cell"' : '';
    const dash = s.dash ? ` stroke-dasharray="${s.dash}"` : '';
    const fill = s.fill || 'none';
    const stroke = s.stroke || 'none';
    if (s.type === 'circle') return `<circle cx="${r2(s.cx)}" cy="${r2(s.cy)}" r="${r2(s.r)}" fill="${fill}" stroke="${stroke}" stroke-width="${s.width || 1}"${dash}${ref}${cls}/>`;
    return `<path d="${s.d}" fill="${fill}" stroke="${stroke}" stroke-width="${s.width || 1}" stroke-linejoin="round" stroke-linecap="round"${dash}${ref}${cls}/>`;
  }

  // opt : { theme, numerals, mono, size, standalone, title, probe, out }
  //   out : objet qui reçoit la scène (out.scene) pour relier le survol aux jetons
  SC.renderSVG = function renderSVG(sp, opt = {}) {
    const theme = opt.theme || SC.themes.light;
    const scene = SC.layout(sp, { theme, numerals: opt.numerals, mono: opt.mono });
    if (opt.out) opt.out.scene = scene;
    const vb = scene.view.join(' ');
    const size = opt.size ? ` width="${opt.size}" height="${opt.size}"` : '';
    const xmlns = opt.standalone ? ' xmlns="http://www.w3.org/2000/svg"' : '';
    let out = `<svg${xmlns} viewBox="${vb}" data-vb="${vb}"${size} class="sigil" role="img" aria-label="${SC.esc(opt.title || 'Star')}">`;
    if (opt.standalone) out += `<rect x="${scene.view[0]}" y="${scene.view[1]}" width="${scene.view[2]}" height="${scene.view[3]}" fill="${theme.paper}"/>`;
    out += '<g class="shapes">' + scene.shapes.map((s) => shapeSVG(s, opt.probe)).join('') + '</g>';
    out += '<g class="tokens">' + scene.tokens.map((t, i) => SC.drawToken(opt.probe ? Object.assign({}, t, { tok: i }) : t, theme, scene.mode)).join('') + '</g>';
    return out + '</svg>';
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.renderSVG;
})(typeof window !== 'undefined' ? window : globalThis);

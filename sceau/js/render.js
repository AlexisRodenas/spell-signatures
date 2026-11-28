/* Sceau — rendu : scène → SVG. Fonction pure (même arbre = même image). */
(function (root) {
  'use strict';
  const SC = root.SC;
  const r2 = SC.r2;

  function shapeSVG(s) {
    const ref = s.ref ? ` data-ref="${SC.esc(s.ref)}"` : '';
    const cls = s.cell ? ' class="cell"' : '';
    const dash = s.dash ? ` stroke-dasharray="${s.dash}"` : '';
    const fill = s.fill || 'none';
    const stroke = s.stroke || 'none';
    if (s.type === 'circle') return `<circle cx="${r2(s.cx)}" cy="${r2(s.cy)}" r="${r2(s.r)}" fill="${fill}" stroke="${stroke}" stroke-width="${s.width || 1}"${dash}${ref}${cls}/>`;
    return `<path d="${s.d}" fill="${fill}" stroke="${stroke}" stroke-width="${s.width || 1}" stroke-linejoin="round" stroke-linecap="round"${dash}${ref}${cls}/>`;
  }

  // opt : { theme, numerals, size, standalone, title }
  SC.renderSVG = function renderSVG(sp, opt = {}) {
    const theme = opt.theme || SC.themes.light;
    const scene = SC.layout(sp, { theme, numerals: opt.numerals });
    const size = opt.size ? ` width="${opt.size}" height="${opt.size}"` : '';
    const xmlns = opt.standalone ? ' xmlns="http://www.w3.org/2000/svg"' : '';
    let out = `<svg${xmlns} viewBox="-500 -500 1000 1000"${size} class="sigil" role="img" aria-label="${SC.esc(opt.title || 'Sceau')}">`;
    if (opt.standalone) out += `<rect x="-500" y="-500" width="1000" height="1000" fill="${theme.paper}"/>`;
    out += '<g class="shapes">' + scene.shapes.map(shapeSVG).join('') + '</g>';
    out += '<g class="tokens">' + scene.tokens.map((t) => SC.drawToken(t, theme, scene.mode)).join('') + '</g>';
    return out + '</svg>';
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.renderSVG;
})(typeof window !== 'undefined' ? window : globalThis);

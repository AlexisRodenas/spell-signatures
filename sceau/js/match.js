/* Sceau — identification : quelle(s) figure(s) connue(s) ressemble(nt) le plus
 * à la figure courante ? On compare l'en-tête champ par champ, puis le
 * programme bloc par bloc (chaque effet avec son contexte : portée, branche du
 * jet, moment). */
(function (root) {
  'use strict';
  const SC = root.SC;

  const eq = (a, b) => SC.stable(a) === SC.stable(b);

  // ressemblance de deux programmes : chaque trait cherche son meilleur jumeau
  function featureSim(A, B) {
    if (!A.length && !B.length) return 1;
    const used = new Set();
    let tot = 0;
    for (const a of A) {
      let best = 0;
      let bi = -1;
      B.forEach((b, j) => {
        if (used.has(j)) return;
        let v = 0;
        if (a.verb === b.verb) {
          v = 0.3;
          if (a.objects === b.objects) v = 0.55;
          if (a.objects === b.objects && a.qty === b.qty) v = 0.75;
          if (a.objects === b.objects && a.qty === b.qty && a.entity === b.entity) v = 0.85;
          if (v >= 0.85 && a.ctx === b.ctx) v = 1;
        }
        if (v > best) { best = v; bi = j; }
      });
      if (bi >= 0) used.add(bi);
      tot += best;
    }
    return tot / Math.max(A.length, B.length);
  }

  // Détail de la comparaison (utilisé aussi pour l'affichage des écarts)
  SC.compareFields = function compareFields(x0, y0) {
    const x = SC.prog.normalize(SC.prog.ensure(x0));
    const y = SC.prog.normalize(SC.prog.ensure(y0));
    return {
      level: x.level === y.level ? 1 : Math.abs(x.level - y.level) === 1 ? 0.4 : 0,
      casting: eq(x.casting, y.casting) ? 1 : x.casting.unit === y.casting.unit ? 0.6 : 0,
      components: eq(x.components, y.components) ? 1 : 0.5 * (x.components.v === y.components.v) + 0.25 * (x.components.s === y.components.s) + 0.25 * (x.components.m === y.components.m) - 0.3,
      range: eq(x.range, y.range) ? 1 : x.range.kind === y.range.kind ? 0.5 : 0,
      duration: eq(x.duration, y.duration) ? 1 : x.duration.kind === y.duration.kind ? 0.5 : 0,
      upcast: x.upcast === y.upcast ? 1 : 0,
      program: eq(x.program, y.program) ? 1 : featureSim(SC.prog.features(x), SC.prog.features(y)),
    };
  };
  const W = { level: 9, casting: 5, components: 3, range: 6, duration: 6, upcast: 1, program: 70 };
  SC.similarity = function similarity(a, b) {
    const f = SC.compareFields(a, b);
    let s = 0;
    let w = 0;
    for (const k of Object.keys(W)) { s += W[k] * Math.max(0, f[k]); w += W[k]; }
    return s / w;
  };

  // candidats : [{key, name, ast, sig}] ; renvoie les n meilleurs
  SC.identify = function identify(sp, candidates, n = 5) {
    const sig = SC.prog.signature(sp);
    return candidates
      .map((c) => ({ c, score: c.sig === sig ? 1 : Math.min(0.99, SC.similarity(sp, c.ast)) }))
      .sort((a, b) => b.score - a.score)
      .slice(0, n);
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.identify;
})(typeof window !== 'undefined' ? window : globalThis);

/* Sceau — versions : un sort qui laisse un choix devient une figure par choix.
 *
 * Dimensions de choix (combinables) :
 *   - options d'un paragraphe « choisissez l'une des options suivantes »
 *   - objets au choix (« acid, cold, fire… ») : un même ensemble d'options
 *     reste lié d'une clause à l'autre (le type choisi est le même partout)
 *   - formes d'une entité invoquée (Air / Land / Water…)
 *   - type ou élément de la créature invoquée (céleste, fée ou fiélon…)
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const MAX = 24;

  const label = (id) => { const it = SC.lex.get(id); return it ? it.fr : id; };

  SC.expandVersions = function expandVersions(base) {
    const dims = [];
    const clauses = base.clauses || [];

    // objets au choix : ensembles liés (le même ensemble = le même choix partout)
    const sets = new Map();
    clauses.forEach((c) => {
      if (c.op === 'or' && c.objects.length > 1) {
        const k = c.objects.slice().sort().join('|');
        if (!sets.has(k)) sets.set(k, { objs: c.objects.slice(), where: new Set() });
        sets.get(k).where.add((c.choice || 0) + ':' + (c.opt || 0));
      }
    });
    const pickObj = (k, o) => (sp) => {
      for (const c of sp.clauses) if (c.op === 'or' && c.objects.slice().sort().join('|') === k) { c.objects = [o]; c.op = 'and'; }
    };
    // un ensemble propre à une seule option se choisit à l'intérieur de cette option
    const nested = new Map();
    for (const [k, s] of sets) {
      if (s.where.size === 1) {
        const w = [...s.where][0];
        if (!w.startsWith('0:')) { nested.set(w, (nested.get(w) || []).concat([[k, s.objs]])); sets.delete(k); }
      }
    }

    // 1) options de paragraphes
    const groups = [...new Set(clauses.filter((c) => c.choice).map((c) => c.choice))];
    for (const g of groups) {
      const opts = [...new Set(clauses.filter((c) => c.choice === g).map((c) => c.opt))];
      if (opts.length < 2) continue;
      const dim = [];
      for (const o of opts) {
        const title = (clauses.find((c) => c.choice === g && c.opt === o) || {}).optTitle || 'option ' + (opts.indexOf(o) + 1);
        const keep = (sp) => { sp.clauses.forEach((c) => { if (c.choice === g && c.opt !== o) c._drop = true; }); };
        const inner = nested.get(g + ':' + o);
        if (!inner) { dim.push({ label: title, apply: keep }); continue; }
        // sous-choix à l'intérieur de l'option (premier ensemble seulement)
        const [k, objs] = inner[0];
        for (const ob of objs) dim.push({ label: title + ' · ' + label(ob), apply: (sp) => { keep(sp); pickObj(k, ob)(sp); } });
      }
      dims.push(dim);
    }
    // 2) objets au choix communs à tout le sort
    for (const [k, { objs }] of sets) {
      dims.push(objs.map((o) => ({
        label: label(o),
        apply: (sp) => {
          for (const c of sp.clauses) {
            if (c.op === 'or' && c.objects.slice().sort().join('|') === k) { c.objects = [o]; c.op = 'and'; }
          }
        },
      })));
    }
    // 3) formes d'entité, 4) type ou élément de l'entité
    clauses.forEach((c, i) => {
      const e = c.entity;
      if (!e) return;
      if (c.entityForms && c.entityForms.length > 1) {
        dims.push(c.entityForms.map((f) => ({ label: f, apply: (sp) => { sp.clauses[i].entity = SC.entities.fromBlock(c.entityBlock, f); } })));
      }
      if (e.kindChoice && e.kindChoice.length > 1) {
        dims.push(e.kindChoice.map((k) => ({
          label: label(k),
          apply: (sp) => {
            const cc = sp.clauses[i];
            cc.objects = [...new Set(cc.objects.filter((o) => !e.kindChoice.includes(o)).concat([k]))];
            cc.entity.plane = SC.entities.KIND_PLANE[k] || cc.entity.plane;
          },
        })));
      }
      if (e.planeChoice && e.planeChoice.length > 1) {
        dims.push(e.planeChoice.map((pl) => ({ label: label(pl), apply: (sp) => { sp.clauses[i].entity.plane = pl; } })));
      }
    });

    // produit cartésien (borné)
    let combos = [[]];
    for (const d of dims) {
      const next = [];
      for (const c of combos) for (const o of d) if (next.length < MAX) next.push(c.concat([o]));
      combos = next;
    }
    const out = [];
    const seen = new Set();
    for (const combo of combos) {
      const sp = SC.clone(base);
      // les index de clauses restent stables : les options écartées sont
      // seulement marquées, puis retirées à la fin
      for (const o of combo) o.apply(sp);
      sp.clauses = sp.clauses.filter((c) => !c._drop);
      for (const c of sp.clauses) {
        delete c.choice; delete c.opt; delete c.optTitle; delete c.entityBlock; delete c.entityForms;
        if (c.entity) { delete c.entity.kindChoice; delete c.entity.planeChoice; }
      }
      const ast = SC.model.normalize(sp);
      const sig = SC.model.signature(ast);
      if (seen.has(sig)) continue; // deux choix qui donnent la même figure n'en font qu'une
      seen.add(sig);
      out.push({ label: combo.map((o) => o.label).join(' · '), ast });
    }
    return out;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.expandVersions;
})(typeof window !== 'undefined' ? window : globalThis);

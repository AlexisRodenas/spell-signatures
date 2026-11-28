// Affiche l'arbre encodé (toutes les versions) : node tools/peek.js "Fireball" "Bless"
const SC = require('./load')();
const S = globalThis.SCEAU_SPELLS;
const h = (o) => JSON.stringify(o).replace(/"(\w+)":/g, '$1:');
for (const n of process.argv.slice(2)) {
  const r = S.find((s) => s.name.toLowerCase() === n.toLowerCase()) || S.find((s) => s.name.toLowerCase().includes(n.toLowerCase()));
  if (!r) { console.log('?', n); continue; }
  const { versions } = SC.encodeAll(r);
  console.log(`== ${r.name} (${versions.length} version${versions.length > 1 ? 's' : ''})`);
  versions.forEach((v, i) => {
    const a = v.ast;
    if (i === 0) console.log('   tg', h(a.targets), '| area', h(a.area), '| res', h(a.resolution), a.upcast ? '| upcast' : '');
    console.log(`   [${i + 1}] ${v.label || '—'}`);
    for (const c of a.clauses) console.log('      ', c.verb, c.objects.join(c.op === 'or' ? '|' : '+'), c.qty ? h(c.qty) : '', c.gate !== 'default' ? 'gate=' + c.gate : '', c.timing !== 'cast' ? '@' + c.timing : '', c.repeatSave ? '↻save' : '', c.recipient !== 'target' ? '→' + c.recipient : '', c.dur ? 'dur=' + h(c.dur) : '', c.entity ? 'ENT ' + h(c.entity) : '');
  });
}

// Fiches des entités invoquées dont le sort renvoie à un bloc de statistiques
// (« … uses the Lantern Wisp stat block »). Ce sont des DONNÉES : le code les
// lit toutes de la même façon. Pour un nouveau sort d'invocation, ajouter sa
// fiche ici (ou coller le bloc de statistiques dans la description du sort).
// Des fiches locales peuvent s'y ajouter dans data/statblocks.full.js (non publié).
//
// Champs : size (T S M L H G), type (glyphe d'être), plane (glyphe de plan),
// base (niveau du sort de base), ac {n, lvl: + niveau du sort},
// hp {n, per: par niveau au-dessus de base}, speed {walk, fly, swim, climb, burrow},
// senses {darkvision, telepathy}, multi ('half' = moitié du niveau du sort),
// attacks [{kind melee|ranged, range, dice [n, d], bonus, lvl, type, plus: {dice, type}}],
// resist / immune (énergies), condImmune (états),
// traits [{verb, objects, qty}] (capacités, écrites avec le vocabulaire des clauses),
// forms { NomDeForme: champs qui remplacent ceux de base }.
(typeof window !== 'undefined' ? window : globalThis).SCEAU_STATBLOCKS = {
  // Créature originale du sort de test « Call Lantern Wisp » (data/test_spells.json).
  'lantern wisp': {
    size: 'T', type: 'celestial', base: 3,
    ac: { n: 13, lvl: true }, hp: { n: 20, per: 10 }, speed: { walk: 0, fly: 40 }, senses: { darkvision: 60 }, multi: 'half',
    resist: ['radiant'], condImmune: ['blinded'],
    attacks: [{ kind: 'ranged', range: 60, dice: [1, 8], bonus: 3, lvl: true, type: 'radiant' }],
    traits: [{ verb: 'advantage', objects: ['save', 'magic'] }],
  },
};

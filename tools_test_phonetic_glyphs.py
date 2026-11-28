# -*- coding: utf-8 -*-
import unittest
from pathlib import Path
import tempfile

import phonetic_glyphs as phonetic
import signatures_wizard_V6 as renderer
from spell_symbols import get_french_symbol_name


class PhoneticGlyphTests(unittest.TestCase):
    def test_french_inventory_and_visual_patterns_are_unique(self):
        self.assertEqual(23, len(phonetic.CONSONANTS))
        self.assertEqual(22, len(phonetic.VOWELS))
        self.assertTrue(phonetic.inventory_is_unique())

    def test_grouping_is_lossless(self):
        samples = (
            ("k", "a"),
            ("ɔ", "ʁ", "b", "e"),
            ("t", "ʁ", "ɑ̃", "s", "m", "y"),
            ("a", "i"),
        )
        for phones in samples:
            with self.subTest(phones=phones):
                glyphs = phonetic.group_phonemes(phones)
                self.assertEqual(phones, phonetic.decode_glyphs(glyphs))

    def test_manual_glyph_order(self):
        self.assertEqual(("k", "a"), phonetic.make_glyph("k", "a", "CV").phonemes)
        self.assertEqual(("a", "k"), phonetic.make_glyph("k", "a", "VC").phonemes)
        self.assertEqual(("k",), phonetic.make_glyph("k", None).phonemes)
        self.assertEqual(("a",), phonetic.make_glyph(None, "a").phonemes)

    def test_espeak_french_text_round_trip(self):
        words = phonetic.phonemize_french("orbe chromatique")
        self.assertEqual(("orbe", "chromatique"), tuple(word.text for word in words))
        self.assertEqual(("ɔ", "ʁ", "b"), words[0].phonemes)
        self.assertEqual(("k", "ʁ", "o", "m", "a", "t", "i", "k"), words[1].phonemes)
        self.assertEqual("eSpeak NG", phonetic.phonetic_backend_name())
        for word in words:
            self.assertEqual(word.phonemes, phonetic.decode_glyphs(word.glyphs))

    def test_custom_asset_template_and_discovery(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            guide = phonetic.create_glyph_asset_template(root)
            self.assertTrue(guide.is_file())
            self.assertTrue((root / "consonnes").is_dir())
            self.assertTrue((root / "voyelles").is_dir())
            image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            image.putpixel((32, 32), (0, 0, 0, 255))
            image.save(root / "consonnes" / "sh.png")
            self.assertEqual(root / "consonnes" / "sh.png", phonetic.glyph_asset_path(root, "ʃ"))
            self.assertEqual((1, 45), phonetic.glyph_asset_summary(root))

    def test_d20_models_use_visible_edges_and_unique_patterns(self):
        for model, definition in phonetic.MODEL_PATHS.items():
            with self.subTest(model=model):
                projection = phonetic.d20.project_d20(definition["mode"])
                visible_names = {
                    frozenset((
                        phonetic.d20.VERTEX_NAMES[first],
                        phonetic.d20.VERTEX_NAMES[second],
                    ))
                    for first, second in projection.visible_edges
                }
                for path in (*definition["vowels"], *definition["consonants"]):
                    for first, second in zip(path, path[1:]):
                        self.assertIn(frozenset((first, second)), visible_names)
                for component in ("vowels", "consonants"):
                    masks = tuple(phonetic.MODEL_MASKS[model][component].values())
                    self.assertEqual(len(masks), len(set(masks)))

    def test_semantic_symbol_uses_french_pronunciation(self):
        self.assertEqual("créature", get_french_symbol_name("CRE"))
        self.assertEqual("sauvegarde", get_french_symbol_name("SV"))
        self.assertIsNone(get_french_symbol_name("+"))
        self.assertTrue(phonetic.french_text_glyphs("créature"))

    def test_french_to_latin_pipeline_is_regular_and_reversible(self):
        words = phonetic.phonemize_french_to_latin("créature magie")
        self.assertEqual(("créature", "magie"), tuple(word.source_text for word in words))
        self.assertEqual(("creatura", "magia"), tuple(word.text for word in words))
        self.assertEqual(("k", "ʁ", "e", "a", "t", "u", "ʁ", "a"), words[0].phonemes)
        self.assertEqual(
            (("creatura", "créature"), ("magia", "magie")),
            phonetic.french_from_latin_text("creatura magia"),
        )
        self.assertTrue(phonetic.latin_text_glyphs("creatura"))

    def test_latin_classical_reading_has_qu_v_and_diphthongs(self):
        words = phonetic.phonemize_latin("vita quaerere aurum")
        self.assertEqual(("w", "i", "t", "a"), words[0].phonemes)
        self.assertEqual(("kw", "ae", "ʁ", "e", "ʁ", "e"), words[1].phonemes)
        self.assertEqual(("au", "ʁ", "u", "m"), words[2].phonemes)

    def test_plus_symbol_uses_grant_image(self):
        image_path = renderer._find_symbol_file("+")
        self.assertIsNotNone(image_path)
        self.assertEqual("grant.svg", image_path.name.casefold())

    def test_ranged_symbol_image_is_discovered(self):
        image_path = renderer._find_symbol_file("ranged")
        self.assertIsNotNone(image_path)
        self.assertEqual("ranged.svg", image_path.name.casefold())

    def test_d20_vowels_start_with_opposed_large_arcs(self):
        masks = tuple(phonetic.MODEL_MASKS["model3"]["vowels"].values())
        full_mask = (1 << len(phonetic.MODEL_PATHS["model3"]["vowels"])) - 1
        missing = tuple(full_mask ^ mask for mask in masks[:2])
        self.assertEqual((1 << 0, 1 << 3), missing)

    def test_matplotlib_glyph_segments_do_not_overlap(self):
        glyphs = phonetic.french_text_glyphs("créature")
        gap_ratio = phonetic.MATPLOTLIB_GLYPH_GAP_RATIO
        previous_right = None
        for index, glyph in enumerate(glyphs):
            segments = phonetic._matplotlib_glyph_segments(glyph, "model3", 1.0)
            xs = [point[0] for segment in segments for point in segment]
            offset = index * (1.0 + gap_ratio)
            left, right = min(xs) + offset, max(xs) + offset
            if previous_right is not None:
                self.assertLess(previous_right, left)
            previous_right = right

    def test_matplotlib_curved_text_uses_an_arc_mask(self):
        from matplotlib.figure import Figure

        figure = Figure(figsize=(2, 2))
        axis = figure.subplots()
        artists = phonetic.draw_french_text_matplotlib(
            axis,
            "créature",
            (0.0, 1.0),
            0.15,
            model="model3",
            expanded=True,
            mask_color="white",
            curve_center=(0.0, 0.0),
        )
        self.assertIsNotNone(artists)
        self.assertGreater(len(artists[0].get_xy()), 10)

    def test_signature_svg_exports_do_not_embed_raster_images(self):
        import csv
        import matplotlib.pyplot as plt

        # Spells of the SRD 5.1, so the test also runs on the published data
        wanted = {"fire bolt", "magic missile", "minor illusion"}
        rows = {}
        with open(renderer.spells_csv, newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle, delimiter=";"):
                name = str(row.get("spell_name", "")).strip().casefold()
                if name in wanted:
                    rows[name] = row

        self.assertEqual(wanted, set(rows))
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name, row in rows.items():
                with self.subTest(spell=name):
                    fig, _axis = renderer.generate_signature_spell(
                        row,
                        style={
                            "phonetic_glyph_model": "model3",
                            "organ_border": False,
                            "nerve_border": False,
                        },
                    )
                    try:
                        out = root / f"{name.replace(' ', '_')}.svg"
                        with plt.rc_context({"svg.fonttype": "none"}):
                            fig.savefig(out, format="svg", facecolor="white", edgecolor="none")
                        self.assertNotIn("<image", out.read_text(encoding="utf-8"))
                    finally:
                        plt.close(fig)


if __name__ == "__main__":
    unittest.main()

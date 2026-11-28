"""The shared test spells (data/test_spells.json) must all draw a signature.

Run: python tools_test_test_spells.py
"""
import csv
import io
import json
import os
import unittest
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import signatures_wizard_V6 as wiz  # noqa: E402
import tools_build_test_spells_csv as builder  # noqa: E402

ROOT = Path(__file__).resolve().parent


class TestSpellsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spells = json.loads((ROOT / "data" / "test_spells.json").read_text(encoding="utf-8"))
        cls.df = pd.read_csv(ROOT / "data" / "spells_test.csv", sep=";", engine="python", encoding="utf-8-sig")

    def test_csv_is_up_to_date(self):
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=builder.COLUMNS, delimiter=";")
        writer.writeheader()
        for spell in self.spells:
            writer.writerow(builder.row(spell))
        expected = buffer.getvalue().replace("\r\n", "\n")
        actual = (ROOT / "data" / "spells_test.csv").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        self.assertEqual(actual, expected, "Run: python tools_build_test_spells_csv.py")

    def test_every_mechanic_is_covered(self):
        levels = {s["level"] for s in self.spells}
        self.assertIn(0, levels, "a cantrip")
        self.assertIn(9, levels, "a 9th-level spell")
        self.assertTrue(any(s["ritual"] for s in self.spells), "a ritual")
        self.assertTrue(any(s["concentration"] for s in self.spells), "a concentration spell")
        self.assertTrue(any(s["trigger"] for s in self.spells), "a reaction with a trigger")
        self.assertTrue(any("stat block" in s["description"] for s in self.spells), "a summoning")
        areas = {s["area"].split()[0] for s in self.spells if s["area"]}
        self.assertGreaterEqual(areas, {"sphere", "cone", "line", "cube"})

    def test_every_test_spell_draws_a_signature(self):
        for _, spell in self.df.iterrows():
            with self.subTest(spell=spell["spell_name"]):
                fig, ax = wiz.generate_signature_spell(spell.to_dict(), color_mode="color", style={})
                try:
                    drawn = len(ax.patches) + len(ax.lines) + len(ax.texts) + len(ax.collections)
                    self.assertGreater(drawn, 10)
                finally:
                    plt.close(fig)


if __name__ == "__main__":
    unittest.main()

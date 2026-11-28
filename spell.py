# -*- coding: utf-8 -*-
import os
import re
import json
import csv
import logging
import math
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import matplotlib.pyplot as plt

import signatures_wizard_V6 as wiz
import spell_logic_graph as logic_graph
import phonetic_glyphs as phonetic
import d20_geometry as d20
import machimi_v2 as machimi

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

SETTINGS_FILENAME = "settings.json"
DESCRIPTIONS_FILENAME = "spells_with_descriptions.csv"
SIGNATURE_RENDER_DELAY_MS = 120
CREATE_PREVIEW_DELAY_MS = 180
SETTINGS_SAVE_DELAY_MS = 700
SIGNATURE_PREVIEW_MIN_SIZE = 720
SIGNATURE_PREVIEW_DEFAULT_SIZE = 1100

UI_THEMES = {
    "Brume": {
        "background": "#eef2f4", "surface": "#ffffff", "surface_alt": "#f7f9fa",
        "text": "#172126", "muted": "#59686f", "border": "#c9d3d8",
        "accent": "#0f766e", "accent_hover": "#0b5f59", "accent_soft": "#dcefeb",
        "selection": "#d8ebe7", "consonant": "#0f766e", "vowel": "#c2415d",
    },
    "Encre": {
        "background": "#242725", "surface": "#303431", "surface_alt": "#393e3a",
        "text": "#f3f6f4", "muted": "#b5c0ba", "border": "#59615c",
        "accent": "#e05f5f", "accent_hover": "#c94e4e", "accent_soft": "#49393a",
        "selection": "#415d55", "consonant": "#52b69a", "vowel": "#ff7b72",
    },
    "Iris": {
        "background": "#f0f1f5", "surface": "#ffffff", "surface_alt": "#f7f6fa",
        "text": "#20232a", "muted": "#646875", "border": "#cdd0da",
        "accent": "#6f4777", "accent_hover": "#57345f", "accent_soft": "#eee3f0",
        "selection": "#e2e6f2", "consonant": "#3569a8", "vowel": "#a2467a",
    },
    "Forêt": {
        "background": "#edf2ec", "surface": "#ffffff", "surface_alt": "#f4f7f3",
        "text": "#19241d", "muted": "#5d6d62", "border": "#c6d1c7",
        "accent": "#3f6b45", "accent_hover": "#315537", "accent_soft": "#dfeadf",
        "selection": "#d8e7db", "consonant": "#2f6f4e", "vowel": "#a64b3c",
    },
}
DEFAULT_UI_THEME = "Brume"


def _csv_bool(value):
    return str(value).strip().casefold() in {"true", "1", "yes", "y", "vrai", "oui"}


def _normalized_level(value):
    text = str(value).strip()
    return text[:-2] if text.endswith(".0") else text


ADVANCED_FILTER_FIELDS = (
    "Niveau",
    "Element",
    "Concentration",
    "Ecole",
    "Rituel",
    "Type",
    "Tag",
)


def _spell_matches_filters(
    row,
    name_col,
    query="",
    filters=None,
    level="Tous",
    concentration="Toutes",
    fire_only=False,
):
    name = str(row.get(name_col, ""))
    if str(query).strip().casefold() not in name.casefold():
        return False

    if level != "Tous" and _normalized_level(row.get("level", "")) != str(level):
        return False

    if concentration != "Toutes":
        expected = concentration == "Oui"
        if _csv_bool(row.get("concentration", False)) != expected:
            return False

    if fire_only:
        fire_blob = " ".join(
            str(row.get(column, ""))
            for column in ("spell_name", "type", "tag", "description")
        ).casefold()
        if re.search(r"\bfire\b", fire_blob) is None:
            return False

    for field, selected in filters or ():
        value = str(selected).strip()
        if not value or value == "Tous":
            continue
        wanted = value.casefold()
        if field == "Niveau":
            if _normalized_level(row.get("level", "")) != value:
                return False
        elif field == "Concentration":
            if _csv_bool(row.get("concentration", False)) != (value == "Oui"):
                return False
        elif field == "Rituel":
            if _csv_bool(row.get("ritual", False)) != (value == "Oui"):
                return False
        elif field == "Ecole":
            if str(row.get("school", "")).strip().casefold() != wanted:
                return False
        elif field == "Element":
            blob = " ".join(
                str(row.get(column, ""))
                for column in ("type", "tag", "description")
            ).casefold()
            if re.search(rf"\b{re.escape(wanted)}\b", blob) is None:
                return False
        elif field == "Type":
            if wanted not in str(row.get("type", "")).casefold():
                return False
        elif field == "Tag":
            if wanted not in str(row.get("tag", "")).casefold():
                return False

    return True

def _settings_path():
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base = os.getcwd()
    return os.path.join(base, SETTINGS_FILENAME)


def _descriptions_path():
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base = os.getcwd()
    path = os.path.join(base, DESCRIPTIONS_FILENAME)
    if not os.path.exists(path):
        # Free SRD 5.1 spells shipped with the project
        path = os.path.join(base, "data", "spells_srd.csv")
    return path


class SpellApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.ui_theme_name = DEFAULT_UI_THEME
        self.phonetic_glyph_folder = ""
        self.phonetic_split_colors = False
        self.phonetic_glyph_model = "model1"
        self.phonetic_glyph_language = "latin"
        self._load_bootstrap_preferences()
        self._configure_theme()
        self.title("Signature Spells - Wizard V6")
        self.geometry("1750x1050")

        self.current_spell = None
        self.canvas_widget = None
        self.create_canvas_widget = None
        self.toolbar = None
        self._render_job = None
        self._create_render_job = None
        self._phonetic_render_job = None
        self._phonetic_speech_thread = None
        self._phonetic_speech_result = None
        self._last_phonetic_words = ()
        self.phonetic_asset_cache = {}
        self._save_settings_job = None
        self._scroll_cid = None
        self._signature_motion_cid = None
        self._signature_leave_cid = None
        self._logic_hover_key = None
        self._logic_text_ranges = {}
        self._create_preview_dirty = False
        self.signature_view_mode = "lisible"
        self.signature_popup_window = None
        self.signature_popup_canvas = None

        # images
        self.point_image_path = None

        # style (inclut facteur police tags)
        self.style = {
            "point_radius": 0.12,  # default (graph reset)
            "triangle_radius": 0.18,  # default (graph reset)
            "triangle_angle_offset_deg": 0.0,
            "lines_are_arcs": True,
            "circles_linewidth": 1.5,
            "diam_points": None,
            "diam_tri_base": None,
            "diam_outer": None,
            "diam_lines": None,
            "auto_adjust_triangles": False,
            "auto_tri_touch_base": False,
            "auto_adjust_circles": False,
            "force_all_black": False,
            "tag_font_scale": 1.0,
            "organ_border": False,
            "nerve_border": False,
        }
        # Police runique désactivée (V6)

        self.path_spells_csv = _descriptions_path() if os.path.exists(_descriptions_path()) else wiz.spells_csv
        self.path_attrs_csv  = wiz.attributes_csv

        self._load_settings_safely()

        self.df_spells = self._load_csv_safe(self.path_spells_csv)
        self.df_attrs  = self._load_csv_safe(self.path_attrs_csv)
        self.df_spell_descriptions = self._load_csv_safe(_descriptions_path())

        # Notebook
        self.nb = ttk.Notebook(self); self.nb.pack(fill="both", expand=True)
        self.tab_main = ttk.Frame(self.nb); self.nb.add(self.tab_main, text="Signature")
        self.tab_create = ttk.Frame(self.nb); self.nb.add(self.tab_create, text="Créer un sort")
        self.tab_phonetic = ttk.Frame(self.nb); self.nb.add(self.tab_phonetic, text="Glyphe")
        self.tab_machimi = ttk.Frame(self.nb); self.nb.add(self.tab_machimi, text="Machimi")
        self.tab_params = ttk.Frame(self.nb); self.nb.add(self.tab_params, text="Paramètres")
        self.tab_params_adv = ttk.Frame(self.nb); self.nb.add(self.tab_params_adv, text="Paramètres avancés")

        self._build_main_tab()
        self._build_params_tab()
        self._build_params_adv_tab()
        self._build_create_tab()   # <— NOUVEL ONGLET
        self._build_phonetic_tab()
        self._build_machimi_tab()

        self._refresh_spell_list()
        self._populate_tree(self.tree_spells, self.df_spells)
        self._populate_tree(self.tree_attrs, self.df_attrs)

        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _load_bootstrap_preferences(self):
        path = _settings_path()
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except Exception:
            return
        theme = str(data.get("ui_theme", DEFAULT_UI_THEME))
        self.ui_theme_name = theme if theme in UI_THEMES else DEFAULT_UI_THEME
        self.phonetic_glyph_folder = str(data.get("phonetic_glyph_folder", "") or "")
        self.phonetic_split_colors = bool(data.get("phonetic_split_colors", False))
        model = str(data.get("phonetic_glyph_model", "model1"))
        self.phonetic_glyph_model = (
            model if model in phonetic.GLYPH_MODEL_LABELS else "model1"
        )
        language = str(data.get("phonetic_glyph_language", "latin"))
        self.phonetic_glyph_language = (
            language if language in phonetic.GLYPH_LANGUAGE_LABELS else "latin"
        )

    def _configure_theme(self, theme_name=None):
        if theme_name in UI_THEMES:
            self.ui_theme_name = theme_name
        colors = dict(UI_THEMES.get(self.ui_theme_name, UI_THEMES[DEFAULT_UI_THEME]))
        self.ui_colors = colors
        self.configure(background=colors["background"])
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=("Segoe UI", 10), foreground=colors["text"])
        style.configure("TFrame", background=colors["background"])
        style.configure("TLabel", background=colors["background"], foreground=colors["text"])
        style.configure(
            "TLabelframe",
            background=colors["background"],
            bordercolor=colors["border"],
            relief="solid",
        )
        style.configure(
            "TLabelframe.Label",
            background=colors["background"],
            foreground=colors["text"],
            font=("Segoe UI Semibold", 10),
        )
        style.configure(
            "TButton",
            background=colors["surface"],
            foreground=colors["text"],
            bordercolor=colors["border"],
            padding=(9, 5),
            focusthickness=1,
            focuscolor=colors["accent"],
        )
        style.map(
            "TButton",
            background=[("active", colors["accent_soft"]), ("pressed", colors["selection"])],
            bordercolor=[("focus", colors["accent"]), ("active", colors["accent"])],
        )
        style.configure(
            "Accent.TButton",
            background=colors["accent"],
            foreground="white",
            bordercolor=colors["accent"],
            padding=(10, 6),
        )
        style.map(
            "Accent.TButton",
            background=[("active", colors["accent_hover"]), ("pressed", colors["accent_hover"])],
            foreground=[("disabled", "#d9e5e3")],
        )
        style.configure(
            "TEntry", fieldbackground=colors["surface"], foreground=colors["text"],
            bordercolor=colors["border"], insertcolor=colors["accent"], padding=4,
        )
        style.configure(
            "TCombobox", fieldbackground=colors["surface"], foreground=colors["text"],
            bordercolor=colors["border"], arrowcolor=colors["text"], padding=3,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", colors["surface"])],
            foreground=[("readonly", colors["text"])],
        )
        style.configure("TCheckbutton", background=colors["background"], foreground=colors["text"])
        style.configure("TRadiobutton", background=colors["background"], foreground=colors["text"])
        style.map(
            "TCheckbutton",
            background=[("active", colors["accent_soft"])],
            indicatorcolor=[("selected", colors["accent"])],
        )
        style.map(
            "TRadiobutton",
            background=[("active", colors["accent_soft"])],
            indicatorcolor=[("selected", colors["accent"])],
        )
        style.configure("TNotebook", background=colors["background"], borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=colors["surface_alt"],
            foreground=colors["muted"],
            padding=(13, 7),
            bordercolor=colors["border"],
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", colors["surface"]), ("active", colors["accent_soft"])],
            foreground=[("selected", colors["accent"]), ("active", colors["text"])],
        )
        style.configure(
            "Treeview",
            background=colors["surface"],
            fieldbackground=colors["surface"],
            foreground=colors["text"],
            bordercolor=colors["border"],
            rowheight=27,
        )
        style.map("Treeview", background=[("selected", colors["selection"])], foreground=[("selected", colors["text"])])
        style.configure(
            "Treeview.Heading",
            background=colors["surface_alt"],
            foreground=colors["text"],
            font=("Segoe UI Semibold", 9),
            padding=(6, 5),
        )
        style.configure("TPanedwindow", background=colors["border"], sashwidth=7)
        self.option_add("*Text.background", colors["surface"])
        self.option_add("*Text.foreground", colors["text"])
        self.option_add("*Text.insertBackground", colors["accent"])
        self.option_add("*Listbox.background", colors["surface"])
        self.option_add("*Listbox.foreground", colors["text"])
        self.option_add("*Listbox.selectBackground", colors["selection"])
        self.option_add("*Listbox.selectForeground", colors["text"])

    # -------------------- Persistence --------------------
    def _load_settings_safely(self):
        path = _settings_path()
        if not os.path.exists(path): 
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            logging.warning(f"Impossible de lire {path}: {e}")
            return

        self.path_spells_csv = data.get("spells_csv", self.path_spells_csv)
        self.path_attrs_csv  = data.get("attributes_csv", self.path_attrs_csv)
        self.point_image_path = data.get("point_image_path", None)
        theme = str(data.get("ui_theme", self.ui_theme_name))
        self.ui_theme_name = theme if theme in UI_THEMES else DEFAULT_UI_THEME
        self.phonetic_glyph_folder = str(
            data.get("phonetic_glyph_folder", self.phonetic_glyph_folder) or ""
        )
        self.phonetic_split_colors = bool(
            data.get("phonetic_split_colors", self.phonetic_split_colors)
        )
        model = str(data.get("phonetic_glyph_model", self.phonetic_glyph_model))
        self.phonetic_glyph_model = (
            model if model in phonetic.GLYPH_MODEL_LABELS else "model1"
        )
        language = str(data.get("phonetic_glyph_language", self.phonetic_glyph_language))
        self.phonetic_glyph_language = (
            language if language in phonetic.GLYPH_LANGUAGE_LABELS else "latin"
        )

        st = data.get("style", {})
        if isinstance(st, dict):
            def _v(x, d): return d if x is None else x
            self.style.update({
                "point_radius": float(_v(st.get("point_radius"), self.style["point_radius"])),
                "triangle_radius": float(_v(st.get("triangle_radius"), self.style["triangle_radius"])),
                "triangle_angle_offset_deg": float(_v(st.get("triangle_angle_offset_deg"), self.style["triangle_angle_offset_deg"])),

                "lines_are_arcs": bool(_v(st.get("lines_are_arcs"), self.style["lines_are_arcs"])),
                "circles_linewidth": float(_v(st.get("circles_linewidth"), self.style["circles_linewidth"])),

                "diam_points": (None if st.get("diam_points", None) in (None, "", 0, 0.0) else float(st.get("diam_points"))),
                "diam_tri_base": (None if st.get("diam_tri_base", None) in (None, "", 0, 0.0) else float(st.get("diam_tri_base"))),
                "diam_outer": (None if st.get("diam_outer", None) in (None, "", 0, 0.0) else float(st.get("diam_outer"))),
                "diam_lines": (None if st.get("diam_lines", None) in (None, "", 0, 0.0) else float(st.get("diam_lines"))),

                "auto_adjust_triangles": bool(_v(st.get("auto_adjust_triangles"), self.style["auto_adjust_triangles"])),
                "auto_tri_touch_base": bool(_v(st.get("auto_tri_touch_base"), self.style["auto_tri_touch_base"])),
                "auto_adjust_circles": bool(_v(st.get("auto_adjust_circles"), self.style["auto_adjust_circles"])),
                "force_all_black": bool(_v(st.get("force_all_black"), self.style["force_all_black"])),
                "tag_font_scale": float(_v(st.get("tag_font_scale"), self.style["tag_font_scale"])),
                "tag_font_path": st.get("tag_font_path", self.style.get("tag_font_path")),
                "organ_border": bool(_v(st.get("organ_border"), self.style["organ_border"])),
                "nerve_border": bool(_v(st.get("nerve_border"), self.style["nerve_border"])),
            })
        logging.info(f"Settings chargés depuis {path}")

    def _save_settings_safely(self):
        if self._save_settings_job is not None:
            try:
                self.after_cancel(self._save_settings_job)
            except Exception:
                pass
            self._save_settings_job = None
        data = {
            "spells_csv": self.path_spells_csv,
            "attributes_csv": self.path_attrs_csv,
            "point_image_path": self.point_image_path,
            "ui_theme": self.ui_theme_name,
            "phonetic_glyph_folder": self.phonetic_glyph_folder,
            "phonetic_split_colors": self.phonetic_split_colors,
            "phonetic_glyph_model": self.phonetic_glyph_model,
            "phonetic_glyph_language": self.phonetic_glyph_language,
            "style": self.style,
        }
        path = _settings_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logging.info(f"Settings sauvegardés dans {path}")
        except Exception as e:
            logging.warning(f"Impossible d'écrire {path}: {e}")

    def _queue_settings_save(self, delay_ms=SETTINGS_SAVE_DELAY_MS):
        if self._save_settings_job is not None:
            try:
                self.after_cancel(self._save_settings_job)
            except Exception:
                pass
        self._save_settings_job = self.after(delay_ms, self._flush_queued_settings_save)

    def _flush_queued_settings_save(self):
        self._save_settings_job = None
        self._save_settings_safely()

    def _on_close(self):
        for job_attr in ("_render_job", "_create_render_job", "_phonetic_render_job"):
            job = getattr(self, job_attr, None)
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
                setattr(self, job_attr, None)
        self._save_settings_safely()
        self.destroy()

    # -------------------- UI: onglet Signature --------------------
    def _build_main_tab(self):
        split = ttk.Panedwindow(self.tab_main, orient="horizontal")
        split.pack(fill="both", expand=True)
        left = ttk.Frame(split, padding=6)
        center = ttk.Frame(split, padding=6)
        right = ttk.Frame(split, padding=6)
        split.add(left, weight=1)
        split.add(center, weight=5)
        split.add(right, weight=2)

        ttk.Label(left, text="Rechercher un sort").pack(anchor="w")

        search_row = ttk.Frame(left)
        search_row.pack(fill="x", pady=(4, 3))
        self.var_spell_search = tk.StringVar()
        search_entry = ttk.Entry(search_row, textvariable=self.var_spell_search, width=27)
        search_entry.pack(side="left", fill="x", expand=True)
        ttk.Button(
            search_row,
            text="X",
            width=3,
            command=lambda: self.var_spell_search.set(""),
        ).pack(side="left", padx=(3, 0))

        self.advanced_search_open = False
        self.advanced_search_button = ttk.Button(
            left,
            text="Recherche avancée ▸",
            command=self._toggle_advanced_search,
        )
        self.advanced_search_button.pack(fill="x", pady=(0, 4))
        advanced = ttk.LabelFrame(left, text="Filtres")
        self.advanced_search_panel = advanced
        advanced_header = ttk.Frame(advanced)
        advanced_header.pack(fill="x", padx=3, pady=(3, 1))
        ttk.Label(advanced_header, text="Filtres").pack(side="left")
        ttk.Button(
            advanced_header,
            text="+",
            width=3,
            command=self._add_advanced_filter,
        ).pack(side="right")
        self.advanced_filters_container = ttk.Frame(advanced)
        self.advanced_filters_container.pack(fill="x", padx=3, pady=(1, 3))
        self.advanced_filter_rows = []

        self.spell_list = tk.Listbox(left, height=30, width=36)
        self.spell_list.pack(fill="y", expand=True)
        self.spell_list.bind("<<ListboxSelect>>", self.on_spell_select)
        self.spell_count = ttk.Label(left, text="")
        self.spell_count.pack(anchor="w", pady=(3, 0))

        self.var_spell_search.trace_add("write", lambda *_: self._refresh_spell_list())
        self._add_advanced_filter()

        self.toolbar_frame = ttk.Frame(center)
        self.toolbar_frame.pack(side="bottom", fill="x")
        self.signature_view_controls = ttk.Frame(self.toolbar_frame)
        self.signature_view_controls.pack(fill="x", pady=(0, 2))
        ttk.Label(self.signature_view_controls, text="Vue").pack(side="left", padx=(2, 4))
        ttk.Button(
            self.signature_view_controls,
            text="Lisible",
            command=lambda: self._fit_signature_view("lisible"),
        ).pack(side="left", padx=1)
        ttk.Button(
            self.signature_view_controls,
            text="Tout",
            command=lambda: self._fit_signature_view("tout"),
        ).pack(side="left", padx=1)
        ttk.Button(
            self.signature_view_controls,
            text="Corps",
            command=lambda: self._fit_signature_view("corps"),
        ).pack(side="left", padx=1)
        ttk.Button(
            self.signature_view_controls,
            text="+",
            width=3,
            command=lambda: self._zoom_signature_view(1 / 1.18),
        ).pack(side="left", padx=(8, 1))
        ttk.Button(
            self.signature_view_controls,
            text="-",
            width=3,
            command=lambda: self._zoom_signature_view(1.18),
        ).pack(side="left", padx=1)
        ttk.Button(
            self.signature_view_controls,
            text="Fenêtre",
            command=self._open_signature_window,
        ).pack(side="left", padx=(8, 1))
        self.fig_canvas_frame = ttk.Frame(
            center,
            width=SIGNATURE_PREVIEW_DEFAULT_SIZE,
            height=SIGNATURE_PREVIEW_DEFAULT_SIZE,
        )
        self.fig_canvas_frame.pack(fill="both", expand=True)
        self.fig_canvas_frame.pack_propagate(False)
        center.bind("<Configure>", self._resize_signature_preview)

        # --- DETAILS déplacé à droite ---
        self.details_tabs = ttk.Notebook(right)
        self.details_tabs.pack(fill="both", expand=True, pady=8)

        self.tab_details_visual = ttk.Frame(self.details_tabs)
        self.tab_details_info = ttk.Frame(self.details_tabs)
        self.details_tabs.add(self.tab_details_visual, text="Visuel")
        self.details_tabs.add(self.tab_details_info, text="Info")

        self.details = tk.Text(self.tab_details_visual, height=18, width=40, wrap="word")
        self.details.pack(fill="both", expand=True)
        self.details.bind("<Motion>", self._on_visual_text_motion)
        self.details.bind("<Leave>", lambda _event: self._set_logic_hover_key(None))

        self.details_info = tk.Text(self.tab_details_info, height=18, width=40, wrap="word")
        self.details_info.pack(fill="both", expand=True)

        ttk.Button(
            right,
            text="Télécharger la signature",
            command=self._export_selected_signature,
        ).pack(fill="x", pady=(2, 6))

        borders = ttk.LabelFrame(right, text="Bordures")
        borders.pack(fill="x", pady=(2, 8))
        self.var_organ_border = tk.BooleanVar(value=self.style.get("organ_border", False))
        self.var_nerve_border = tk.BooleanVar(value=self.style.get("nerve_border", False))
        ttk.Checkbutton(
            borders,
            text="Bordure noire des organes",
            variable=self.var_organ_border,
            command=self._style_changed,
        ).pack(anchor="w", padx=6, pady=(5, 2))
        ttk.Checkbutton(
            borders,
            text="Bordure noire des nervs",
            variable=self.var_nerve_border,
            command=self._style_changed,
        ).pack(anchor="w", padx=6, pady=(2, 5))

    # -------------------- UI: onglet Paramètres --------------------
    def _build_params_tab(self):
        frm = ttk.Frame(self.tab_params, padding=8); frm.pack(fill="both", expand=True)

        appearance = ttk.LabelFrame(frm, text="Apparence", padding=7)
        appearance.pack(fill="x", pady=(0, 6))
        ttk.Label(appearance, text="Thème").pack(side="left")
        self.var_ui_theme = tk.StringVar(value=self.ui_theme_name)
        theme_combo = ttk.Combobox(
            appearance,
            textvariable=self.var_ui_theme,
            values=tuple(UI_THEMES),
            state="readonly",
            width=18,
        )
        theme_combo.pack(side="left", padx=(8, 0))
        theme_combo.bind("<<ComboboxSelected>>", self._on_ui_theme_selected)

        glyph_style = ttk.LabelFrame(frm, text="Style des glyphes phonétiques", padding=7)
        glyph_style.pack(fill="x", pady=6)
        glyph_row = ttk.Frame(glyph_style)
        glyph_row.pack(fill="x")
        self.var_phonetic_glyph_folder = tk.StringVar(value=self.phonetic_glyph_folder)
        glyph_entry = ttk.Entry(glyph_row, textvariable=self.var_phonetic_glyph_folder)
        glyph_entry.pack(side="left", fill="x", expand=True)
        glyph_entry.bind("<Return>", lambda _event: self._apply_phonetic_glyph_folder())
        ttk.Button(
            glyph_row,
            text="Parcourir",
            command=self._pick_phonetic_glyph_folder,
        ).pack(side="left", padx=(5, 0))
        ttk.Button(
            glyph_row,
            text="Créer la structure",
            command=self._create_phonetic_glyph_structure,
        ).pack(side="left", padx=(5, 0))
        self.var_phonetic_folder_status = tk.StringVar(value="")
        ttk.Label(
            glyph_style,
            textvariable=self.var_phonetic_folder_status,
        ).pack(anchor="w", pady=(5, 0))
        self._update_phonetic_folder_status()

        block1 = ttk.LabelFrame(frm, text="Fichier des sorts (CSV ';')"); block1.pack(fill="x", pady=6)
        self.var_spells_path = tk.StringVar(value=self.path_spells_csv)
        row1 = ttk.Frame(block1); row1.pack(fill="x", pady=4)
        ttk.Label(row1, text="spells.csv :").pack(side="left")
        ttk.Entry(row1, textvariable=self.var_spells_path, width=60).pack(side="left", padx=4)
        ttk.Button(row1, text="Parcourir", command=self._pick_spells_csv).pack(side="left", padx=2)
        self.tree_spells = self._make_treeview(frm, title="Aperçu spells.csv")

        block2 = ttk.LabelFrame(frm, text="Fichier des attributs (CSV ';')"); block2.pack(fill="x", pady=6)
        self.var_attrs_path = tk.StringVar(value=self.path_attrs_csv)
        row2 = ttk.Frame(block2); row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="attributes_list.csv :").pack(side="left")
        ttk.Entry(row2, textvariable=self.var_attrs_path, width=60).pack(side="left", padx=4)
        ttk.Button(row2, text="Parcourir", command=self._pick_attrs_csv).pack(side="left", padx=2)
        self.tree_attrs = self._make_treeview(frm, title="Aperçu attributes_list.csv")

        block3 = ttk.LabelFrame(frm, text="Remplissage des points (bits=1)"); block3.pack(fill="x", pady=6)
        self.var_point_img = tk.StringVar(value=self.point_image_path or "")
        row3 = ttk.Frame(block3); row3.pack(fill="x", pady=4)
        ttk.Label(row3, text="Image points principaux :").pack(side="left")
        ttk.Entry(row3, textvariable=self.var_point_img, width=60).pack(side="left", padx=4)
        ttk.Button(row3, text="Parcourir", command=self._pick_point_image).pack(side="left", padx=2)

    def _on_ui_theme_selected(self, _event=None):
        theme = self.var_ui_theme.get()
        if theme not in UI_THEMES:
            return
        self._configure_theme(theme)
        self._apply_theme_to_classic_widgets(self)
        self._redraw_phonetic_visuals()
        self._redraw_d20_figures()
        self._queue_settings_save()

    def _apply_theme_to_classic_widgets(self, widget):
        for child in widget.winfo_children():
            try:
                if isinstance(child, tk.Text):
                    child.configure(
                        background=self.ui_colors["surface"],
                        foreground=self.ui_colors["text"],
                        insertbackground=self.ui_colors["accent"],
                        selectbackground=self.ui_colors["selection"],
                    )
                elif isinstance(child, tk.Listbox):
                    child.configure(
                        background=self.ui_colors["surface"],
                        foreground=self.ui_colors["text"],
                        selectbackground=self.ui_colors["selection"],
                        selectforeground=self.ui_colors["text"],
                    )
                elif isinstance(child, tk.Canvas):
                    child.configure(background=self.ui_colors["surface"])
            except tk.TclError:
                pass
            self._apply_theme_to_classic_widgets(child)

    def _pick_phonetic_glyph_folder(self):
        initial = self.phonetic_glyph_folder or os.path.dirname(os.path.abspath(__file__))
        folder = filedialog.askdirectory(
            title="Choisir le dossier des glyphes phonétiques",
            initialdir=initial,
        )
        if not folder:
            return
        self.var_phonetic_glyph_folder.set(folder)
        self._apply_phonetic_glyph_folder()

    def _apply_phonetic_glyph_folder(self):
        folder = self.var_phonetic_glyph_folder.get().strip()
        self.phonetic_glyph_folder = folder
        self.phonetic_asset_cache.clear()
        self._update_phonetic_folder_status()
        self._redraw_phonetic_visuals()
        self._queue_settings_save()

    def _update_phonetic_folder_status(self):
        if not hasattr(self, "var_phonetic_folder_status"):
            return
        folder = self.var_phonetic_glyph_folder.get().strip()
        if not folder:
            self.var_phonetic_folder_status.set("Style vectoriel interne actif")
            return
        found, total = phonetic.glyph_asset_summary(folder)
        base = os.path.isfile(os.path.join(folder, "base.png"))
        suffix = " + base.png" if base else ""
        self.var_phonetic_folder_status.set(
            f"{found}/{total} calques phonémiques détectés{suffix}"
        )

    def _create_phonetic_glyph_structure(self):
        folder = self.var_phonetic_glyph_folder.get().strip()
        if not folder:
            folder = filedialog.askdirectory(
                title="Créer le dossier de style des glyphes",
                initialdir=os.path.dirname(os.path.abspath(__file__)),
            )
            if not folder:
                return
            self.var_phonetic_glyph_folder.set(folder)
        try:
            guide = phonetic.create_glyph_asset_template(folder)
        except Exception as exc:
            messagebox.showerror("Création impossible", str(exc))
            return
        self._apply_phonetic_glyph_folder()
        messagebox.showinfo("Structure créée", f"Guide créé :\n{guide}")

    def _make_treeview(self, parent, title="Aperçu"):
        box = ttk.LabelFrame(parent, text=title); box.pack(fill="both", expand=True, pady=6)
        tree = ttk.Treeview(box, columns=[], show="headings", height=8)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y"); hsb.pack(side="bottom", fill="x")
        return tree

    # -------------------- Data helpers --------------------
    def _toggle_advanced_search(self):
        self.advanced_search_open = not self.advanced_search_open
        if self.advanced_search_open:
            self.advanced_search_panel.pack(
                fill="x",
                pady=(0, 5),
                before=self.spell_list,
            )
            self.advanced_search_button.config(text="Recherche avancée ▾")
        else:
            self.advanced_search_panel.pack_forget()
            self.advanced_search_button.config(text="Recherche avancée ▸")

    def _signature_preview_side(self):
        try:
            self.update_idletasks()
            width = int(self.fig_canvas_frame.winfo_width())
            height = int(self.fig_canvas_frame.winfo_height())
        except Exception:
            width = height = SIGNATURE_PREVIEW_DEFAULT_SIZE
        if width <= 1 or height <= 1:
            width = height = SIGNATURE_PREVIEW_DEFAULT_SIZE
        return max(SIGNATURE_PREVIEW_MIN_SIZE, min(width, height))

    def _resize_matplotlib_signature_canvas(self, side):
        if self.canvas_widget is None:
            return
        try:
            widget = self.canvas_widget.get_tk_widget()
            widget.configure(width=side, height=side)
            fig = self.canvas_widget.figure
            dpi = float(fig.get_dpi() or 100.0)
            fig.set_size_inches(side / dpi, side / dpi, forward=True)
            self.canvas_widget.draw_idle()
        except Exception:
            pass

    def _resize_signature_preview(self, event):
        side = max(
            SIGNATURE_PREVIEW_MIN_SIZE,
            min(int(event.width) - 12, int(event.height) - 60),
        )
        self.fig_canvas_frame.configure(width=side, height=side)
        self._resize_matplotlib_signature_canvas(side)

    @staticmethod
    def _apply_signature_view_to_axis(ax, mode="lisible"):
        full = getattr(ax, "_spell_full_view", None)
        body = getattr(ax, "_spell_body_view", None)
        if not full:
            return
        selected = full
        if mode == "corps" and body:
            selected = body
        elif mode == "lisible" and body:
            full_side = max(full[1] - full[0], full[3] - full[2])
            body_side = max(body[1] - body[0], body[3] - body[2])
            selected = body if full_side > body_side * 1.18 else full
        ax.set_xlim(selected[0], selected[1])
        ax.set_ylim(selected[2], selected[3])

    def _fit_signature_view(self, mode="lisible", draw=True):
        self.signature_view_mode = mode
        if self.canvas_widget is None:
            return
        try:
            fig = self.canvas_widget.figure
            ax = fig.axes[0] if fig.axes else None
        except Exception:
            ax = None
        if ax is None:
            return
        self._apply_signature_view_to_axis(ax, mode)
        if draw:
            self.canvas_widget.draw_idle()

    def _zoom_signature_view(self, scale):
        if self.canvas_widget is None:
            return
        try:
            ax = self.canvas_widget.figure.axes[0]
            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
        except Exception:
            return
        cx = (xlim[0] + xlim[1]) / 2.0
        cy = (ylim[0] + ylim[1]) / 2.0
        half_x = (xlim[1] - xlim[0]) * float(scale) / 2.0
        half_y = (ylim[1] - ylim[0]) * float(scale) / 2.0
        ax.set_xlim(cx - half_x, cx + half_x)
        ax.set_ylim(cy - half_y, cy + half_y)
        self.canvas_widget.draw_idle()

    @staticmethod
    def _zoom_canvas_axis(canvas, scale):
        try:
            ax = canvas.figure.axes[0]
            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
        except Exception:
            return
        cx = (xlim[0] + xlim[1]) / 2.0
        cy = (ylim[0] + ylim[1]) / 2.0
        half_x = (xlim[1] - xlim[0]) * float(scale) / 2.0
        half_y = (ylim[1] - ylim[0]) * float(scale) / 2.0
        ax.set_xlim(cx - half_x, cx + half_x)
        ax.set_ylim(cy - half_y, cy + half_y)
        canvas.draw_idle()

    def _open_signature_window(self):
        if not self.current_spell:
            messagebox.showinfo("Signature", "SÃ©lectionne d'abord un sort.")
            return
        if self.signature_popup_window is not None:
            try:
                if self.signature_popup_window.winfo_exists():
                    self.signature_popup_window.lift()
                    self.signature_popup_window.focus_force()
                    return
            except Exception:
                pass

        spell_name = str(
            self.current_spell.get("spell_name", self.current_spell.get("name", "Signature"))
        ).strip() or "Signature"
        win = tk.Toplevel(self)
        self.signature_popup_window = win
        win.title(f"Signature - {spell_name}")
        try:
            screen_w = int(win.winfo_screenwidth())
            screen_h = int(win.winfo_screenheight())
            side = max(980, min(screen_w - 120, screen_h - 160, 1500))
        except Exception:
            side = 1200
        win.geometry(f"{side}x{side}")

        toolbar_frame = ttk.Frame(win)
        toolbar_frame.pack(side="bottom", fill="x")
        controls = ttk.Frame(toolbar_frame)
        controls.pack(fill="x", pady=(0, 2))
        canvas_frame = ttk.Frame(win, width=side, height=side)
        canvas_frame.pack(fill="both", expand=True)
        canvas_frame.pack_propagate(False)

        fig = self._make_signature_figure(self.current_spell, side=side)
        canvas = FigureCanvasTkAgg(fig, master=canvas_frame)
        self.signature_popup_canvas = canvas
        canvas.get_tk_widget().pack(fill="both", expand=True)
        ax = fig.axes[0] if fig.axes else None
        if ax is not None:
            self._apply_signature_view_to_axis(ax, self.signature_view_mode)
        canvas.draw()

        ttk.Label(controls, text="Vue").pack(side="left", padx=(2, 4))

        def fit_popup(mode):
            popup_ax = canvas.figure.axes[0] if canvas.figure.axes else None
            if popup_ax is None:
                return
            self._apply_signature_view_to_axis(popup_ax, mode)
            canvas.draw_idle()

        ttk.Button(controls, text="Lisible", command=lambda: fit_popup("lisible")).pack(side="left", padx=1)
        ttk.Button(controls, text="Tout", command=lambda: fit_popup("tout")).pack(side="left", padx=1)
        ttk.Button(controls, text="Corps", command=lambda: fit_popup("corps")).pack(side="left", padx=1)
        ttk.Button(controls, text="+", width=3, command=lambda: self._zoom_canvas_axis(canvas, 1 / 1.18)).pack(side="left", padx=(8, 1))
        ttk.Button(controls, text="-", width=3, command=lambda: self._zoom_canvas_axis(canvas, 1.18)).pack(side="left", padx=1)

        popup_toolbar = NavigationToolbar2Tk(canvas, toolbar_frame, pack_toolbar=False)
        popup_toolbar.pack(fill="x")
        popup_toolbar.update()

        def on_scroll(event):
            popup_ax = fig.axes[0] if fig.axes else None
            if popup_ax is None or event.xdata is None or event.ydata is None:
                return
            xdata, ydata = event.xdata, event.ydata
            scale = 1.2 if (getattr(event, "button", None) in ("up", None) and getattr(event, "step", 1) > 0) else (1 / 1.2)
            xlim = popup_ax.get_xlim()
            ylim = popup_ax.get_ylim()
            popup_ax.set_xlim([xdata - (xdata - xlim[0]) * scale, xdata + (xlim[1] - xdata) * scale])
            popup_ax.set_ylim([ydata - (ydata - ylim[0]) * scale, ydata + (ylim[1] - ydata) * scale])
            canvas.draw_idle()

        canvas.mpl_connect("scroll_event", on_scroll)

        def on_resize(event):
            if event.widget is not canvas_frame:
                return
            new_side = max(760, min(int(event.width), int(event.height)))
            try:
                widget = canvas.get_tk_widget()
                widget.configure(width=new_side, height=new_side)
                dpi = float(fig.get_dpi() or 100.0)
                fig.set_size_inches(new_side / dpi, new_side / dpi, forward=True)
                canvas.draw_idle()
            except Exception:
                pass

        canvas_frame.bind("<Configure>", on_resize)

        def on_close():
            try:
                plt.close(fig)
            except Exception:
                pass
            self.signature_popup_canvas = None
            self.signature_popup_window = None
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", on_close)

    def _load_csv_safe(self, p):
        if not p or not os.path.exists(p): 
            return pd.DataFrame()
        try:
            return pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
        except Exception as e:
            logging.error(f"Erreur lecture CSV '{p}': {e}")
            return pd.DataFrame()

    def _populate_tree(self, tree: ttk.Treeview, df: pd.DataFrame):
        for c in tree["columns"]:
            tree.heading(c, text="")
        tree.delete(*tree.get_children())
        if df is None or df.empty: 
            return
        cols = list(df.columns)
        tree["columns"] = cols
        for c in cols:
            tree.heading(c, text=c); tree.column(c, width=120, stretch=True)
        for _, row in df.iterrows():
            tree.insert("", "end", values=[row.get(c, "") for c in cols])

    # -------------------- List + rendu --------------------
    def _name_col(self):
        if self.df_spells is None or self.df_spells.empty: 
            return None
        return "spell_name" if "spell_name" in self.df_spells.columns else self.df_spells.columns[0]

    def _advanced_filter_options(self, field):
        if field == "Niveau":
            levels = {
                _normalized_level(value)
                for value in self.df_spells.get("level", pd.Series(dtype=object))
                if pd.notna(value) and str(value).strip()
            }
            return ("Tous", *sorted(levels, key=lambda value: int(value) if value.isdigit() else 99))
        if field in {"Concentration", "Rituel"}:
            return ("Tous", "Oui", "Non")
        if field == "Element":
            return (
                "Tous", "acid", "bludgeoning", "cold", "fire", "force",
                "lightning", "necrotic", "piercing", "poison", "psychic",
                "radiant", "slashing", "thunder",
            )

        column = {"Ecole": "school", "Type": "type", "Tag": "tag"}.get(field)
        if not column or column not in self.df_spells.columns:
            return ("Tous",)
        values = {
            str(value).strip()
            for value in self.df_spells[column]
            if pd.notna(value) and str(value).strip()
        }
        return ("Tous", *sorted(values, key=str.casefold))

    def _add_advanced_filter(self, field="Niveau", value="Tous"):
        if not hasattr(self, "advanced_filters_container"):
            return
        row_frame = ttk.Frame(self.advanced_filters_container)
        row_frame.pack(fill="x", pady=1)
        field_var = tk.StringVar(value=field if field in ADVANCED_FILTER_FIELDS else "Niveau")
        value_var = tk.StringVar(value=value)
        field_box = ttk.Combobox(
            row_frame,
            textvariable=field_var,
            values=ADVANCED_FILTER_FIELDS,
            state="readonly",
            width=13,
        )
        field_box.pack(side="left")
        value_box = ttk.Combobox(
            row_frame,
            textvariable=value_var,
            state="readonly",
            width=14,
        )
        value_box.pack(side="left", padx=(3, 0))
        record = {
            "frame": row_frame,
            "field": field_var,
            "value": value_var,
            "value_box": value_box,
        }
        self.advanced_filter_rows.append(record)
        ttk.Button(
            row_frame,
            text="-",
            width=3,
            command=lambda item=record: self._remove_advanced_filter(item),
        ).pack(side="right", padx=(3, 0))

        def field_changed(_event=None):
            options = self._advanced_filter_options(field_var.get())
            value_box.configure(values=options)
            value_var.set("Tous" if value_var.get() not in options else value_var.get())
            self._refresh_spell_list()

        field_box.bind("<<ComboboxSelected>>", field_changed)
        value_box.bind("<<ComboboxSelected>>", lambda _event: self._refresh_spell_list())
        field_changed()

    def _remove_advanced_filter(self, record):
        if record not in self.advanced_filter_rows:
            return
        self.advanced_filter_rows.remove(record)
        record["frame"].destroy()
        self._refresh_spell_list()

    def _current_advanced_filters(self):
        return [
            (record["field"].get(), record["value"].get())
            for record in getattr(self, "advanced_filter_rows", ())
        ]

    def _refresh_spell_list(self):
        self.spell_list.delete(0, tk.END)
        if self.df_spells is None or self.df_spells.empty:
            if hasattr(self, "spell_count"):
                self.spell_count.config(text="0 sort")
            return
        name_col = self._name_col()
        query = self.var_spell_search.get() if hasattr(self, "var_spell_search") else ""
        filters = self._current_advanced_filters()

        shown = 0
        for i, row in self.df_spells.iterrows():
            if not _spell_matches_filters(
                row,
                name_col,
                query=query,
                filters=filters,
            ):
                continue
            self.spell_list.insert(tk.END, str(row.get(name_col, f"row{i}")))
            shown += 1
        if hasattr(self, "spell_count"):
            suffix = "sort" if shown == 1 else "sorts"
            self.spell_count.config(text=f"{shown} {suffix}")

    def _format_spell_logic_details(self, spell: dict) -> str:
        def val(*names, default=""):
            for name in names:
                v = spell.get(name, default)
                if pd.notna(v) and str(v).strip():
                    return str(v).strip()
            return default

        def as_bool(name):
            return str(spell.get(name, "")).strip().lower() in {"true", "1", "yes", "y", "vrai"}

        lines = [
            f"Spell = {val('spell_name', 'name')}",
            "",
            "Core",
            f"  level = {val('level')}",
            "",
            "Eye",
            f"  concentration = {as_bool('concentration')}",
            f"  ritual = {as_bool('ritual')}",
            "",
            "Bone/Knee",
            f"  casting time = {val('casting time', 'casting_time')}",
            "",
            "Body",
        ]

        try:
            graph = logic_graph.build_logic_graph(spell)
        except Exception as e:
            lines.append(f"  graph error = {e}")
            return "\n".join(lines)

        vein_by_id = {vein.id: vein for vein in graph.veins}
        outgoing = {}
        incoming_ids = set()
        for artery in graph.arteries:
            outgoing.setdefault(artery.source, []).append(artery)
            incoming_ids.add(artery.target)

        def append_vein(vein, seen):
            if vein.id in seen:
                return
            seen.add(vein.id)
            if getattr(vein, "role", "") == "body_marker":
                for org in vein.organs:
                    skin = " skin" if getattr(org, "skin", False) else ""
                    lines.append(f"  {org.value}{skin}")
                return
            suffix = f", dependante de {vein.parent_id}" if getattr(vein, "parent_id", None) else ""
            lines.append(f"Vein {vein.id} ({vein.role}{suffix})")
            role_symbol = logic_graph.ROLE_SYMBOLS.get(getattr(vein, "role", ""), "")
            shown_organs = [
                org for org in vein.organs
                if not (
                    getattr(org, "kind", "") == "symbol"
                    and str(getattr(org, "value", "")) == str(role_symbol)
                )
                and getattr(org, "kind", "") != "connector"
            ]
            if shown_organs:
                for org in shown_organs:
                    skin = " skin" if getattr(org, "skin", False) else ""
                    lines.append(f"  {org.value}{skin}")
            else:
                lines.append("  <role only>")
            lines.append("")
            for artery in outgoing.get(vein.id, []):
                symbol = logic_graph.OPERATOR_SYMBOLS.get(artery.operator, artery.operator)
                lines.append(f"Artery {artery.source} -- {symbol} -- {artery.target}")
                lines.append("")
                target = vein_by_id.get(artery.target)
                if target is not None:
                    append_vein(target, seen)

        seen_veins = set()
        roots = [vein for vein in graph.veins if vein.id not in incoming_ids]
        for vein in [*roots, *graph.veins]:
            append_vein(vein, seen_veins)

        if graph.arteries:
            shown = {
                (artery.source, artery.operator, artery.target)
                for source in seen_veins
                for artery in outgoing.get(source, [])
            }
            missed = [
                artery for artery in graph.arteries
                if (artery.source, artery.operator, artery.target) not in shown
            ]
            if missed:
                lines.append("Arteries")
                for artery in missed:
                    symbol = logic_graph.OPERATOR_SYMBOLS.get(artery.operator, artery.operator)
                    lines.append(f"  {artery.source} -- {symbol} -- {artery.target}")

        return "\n".join(lines)

    @staticmethod
    def _clean_field_text(value) -> str:
        if pd.isna(value):
            return ""
        text = str(value).strip()
        if not text or text.lower() in {"none", "nan", "null", "n/a", "-"}:
            return ""
        return text

    def _fallback_description_for_spell(self, spell: dict) -> str:
        description = self._clean_field_text(spell.get("description", ""))
        if not description:
            description = self._clean_field_text(spell.get("_desc", ""))
        if description:
            return description

        df = getattr(self, "df_spell_descriptions", None)
        if df is None or df.empty:
            return ""

        spell_name = (
            self._clean_field_text(spell.get("spell_name", ""))
            or self._clean_field_text(spell.get("name", ""))
        )
        if not spell_name:
            return ""

        name_columns = [col for col in ("spell_name", "name") if col in df.columns]
        if not name_columns:
            name_columns = [df.columns[0]]

        description_columns = [col for col in ("description", "_desc") if col in df.columns]
        if not description_columns:
            return ""

        wanted = spell_name.casefold()
        for name_col in name_columns:
            names = df[name_col].astype(str).str.strip().str.casefold()
            matches = df[names == wanted]
            if matches.empty:
                continue
            row = matches.iloc[0]
            for desc_col in description_columns:
                description = self._clean_field_text(row.get(desc_col, ""))
                if description:
                    return description
        return ""

    def _format_spell_info_details(self, spell: dict) -> str:
        def val(*names, default=""):
            for name in names:
                v = spell.get(name, default)
                text = SpellApp._clean_field_text(v)
                if text:
                    return text
            return default

        def add_field(lines, label, *names):
            value = val(*names)
            if value:
                lines.append(f"{label} = {value}")

        lines = []
        add_field(lines, "Nom", "spell_name", "name")
        add_field(lines, "Niveau", "level")
        add_field(lines, "Ecole", "school")
        add_field(lines, "Incantation", "casting time", "casting_time")
        add_field(lines, "Duree", "duration")
        add_field(lines, "Portee", "range")
        add_field(lines, "Zone", "area")
        add_field(lines, "Jet / attaque", "attack")
        add_field(lines, "Composantes", "vsm")
        add_field(lines, "Materiel", "Material*", "material_detail")
        add_field(lines, "Source", "source")
        add_field(lines, "Type", "type")
        add_field(lines, "Tag", "tag")

        ritual = val("ritual")
        concentration = val("concentration")
        if ritual or concentration:
            lines.append("")
            if concentration:
                lines.append(f"Concentration = {concentration}")
            if ritual:
                lines.append(f"Rituel = {ritual}")

        description = val("description", "_desc")
        if not description and self is not None:
            description = self._fallback_description_for_spell(spell)
        if description:
            lines.extend(["", "Description", description])
        else:
            lines.extend(["", "Description", "<aucune description dans le CSV charge>"])

        return "\n".join(lines)

    def on_spell_select(self, event=None):
        if self.df_spells is None or self.df_spells.empty: 
            return
        idx = self.spell_list.curselection()
        if not idx: 
            return
        selected_name = self.spell_list.get(idx[0]).strip()
        name_col = self._name_col()
        df = self.df_spells.copy()
        left = df[name_col].astype(str).str.strip()
        mask = left.str.casefold() == selected_name.casefold()
        if not mask.any():
            mask = left.str.casefold().str.contains(selected_name.casefold(), na=False)
        if not mask.any():
            messagebox.showerror("Introuvable", f"Aucun sort ne correspond à : {selected_name}")
            return
        r = df[mask].iloc[0]
        self.current_spell = r.to_dict()
        self._schedule_render_signature(self.current_spell, delay_ms=10)

        self.details.delete("1.0", tk.END)
        self.details.insert(tk.END, self._format_spell_logic_details(self.current_spell))
        self._tag_visual_logic_details(self.current_spell)
        self.details_info.delete("1.0", tk.END)
        self.details_info.insert(tk.END, self._format_spell_info_details(self.current_spell))

    def _tag_visual_logic_details(self, spell: dict) -> None:
        self._logic_text_ranges = {}
        if not hasattr(self, "details"):
            return

        for tag in list(self.details.tag_names()):
            if tag.startswith("logic:") or tag == "logic_hover":
                try:
                    self.details.tag_delete(tag)
                except Exception:
                    pass
        self.details.tag_config(
            "logic_hover",
            background=self.ui_colors.get("accent_soft", "#dcefeb"),
            foreground=self.ui_colors.get("text", "#172126"),
        )

        body_marker_keys = []
        try:
            graph = logic_graph.build_logic_graph(spell)
            for vein in graph.veins:
                if getattr(vein, "role", "") != "body_marker":
                    continue
                for _org in getattr(vein, "organs", ()) or ():
                    body_marker_keys.append((f"vein:{vein.id}", f"organ:{vein.id}:0"))
        except Exception:
            body_marker_keys = []

        current_vein_key = None
        current_vein_id = None
        organ_index = 0
        body_marker_index = 0
        in_body = False
        text = self.details.get("1.0", "end-1c")
        for line_no, line in enumerate(text.splitlines(), start=1):
            keys = []
            vein_match = re.match(r"^Vein\s+([^\s]+)\s+\(", line)
            artery_match = re.match(r"^Artery\s+([^\s]+)\s+--\s+.+?\s+--\s+([^\s]+)", line)
            if line.strip() == "Body":
                in_body = True
            if vein_match:
                in_body = True
                current_vein_id = vein_match.group(1)
                current_vein_key = f"vein:{current_vein_id}"
                organ_index = 0
                keys.append(current_vein_key)
            elif artery_match:
                current_vein_key = None
                current_vein_id = None
                organ_index = 0
                keys.append(f"artery:{artery_match.group(1)}:{artery_match.group(2)}")
            elif line.startswith("  ") and line.strip() and current_vein_key:
                keys.append(current_vein_key)
                if line.strip() != "<role only>" and current_vein_id:
                    keys.append(f"organ:{current_vein_id}:{organ_index}")
                    organ_index += 1
            elif (
                line.startswith("  ")
                and line.strip()
                and in_body
                and "--" not in line
                and body_marker_index < len(body_marker_keys)
            ):
                keys.extend(body_marker_keys[body_marker_index])
                body_marker_index += 1
            elif not line.strip():
                current_vein_key = None
                current_vein_id = None
                organ_index = 0

            if not keys:
                continue
            start = f"{line_no}.0"
            end = f"{line_no}.end"
            for key in keys:
                tag = f"logic:{key}"
                self.details.tag_add(tag, start, end)
                self._logic_text_ranges.setdefault(key, []).append((start, end))

    def _on_visual_text_motion(self, event):
        try:
            index = self.details.index(f"@{event.x},{event.y}")
            tags = self.details.tag_names(index)
        except Exception:
            self._set_logic_hover_key(None)
            return
        logic_keys = [tag[6:] for tag in tags if tag.startswith("logic:")]
        key = next((item for item in logic_keys if item.startswith("organ:")), None)
        if key is None:
            key = next((item for item in logic_keys if item.startswith("artery:")), None)
        if key is None:
            key = next((item for item in logic_keys if item.startswith("vein:")), None)
        self._set_logic_hover_key(key)

    @staticmethod
    def _distance_to_segment(point, p1, p2) -> float:
        px, py = point
        x1, y1 = p1
        x2, y2 = p2
        dx = x2 - x1
        dy = y2 - y1
        denom = dx * dx + dy * dy
        if denom <= 1e-12:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / denom))
        cx = x1 + dx * t
        cy = y1 + dy * t
        return math.hypot(px - cx, py - cy)

    def _logic_key_at_figure_point(self, ax, x, y):
        hitboxes = getattr(ax, "_spell_logic_hitboxes", []) or []
        best_key = None
        best_score = float("inf")
        for hitbox in hitboxes:
            kind = hitbox.get("kind")
            radius = max(1e-6, float(hitbox.get("radius", 0.0) or 0.0))
            if kind == "circle":
                cx, cy = hitbox.get("center", (0.0, 0.0))
                distance = math.hypot(float(x) - cx, float(y) - cy)
            elif kind == "segment":
                distance = self._distance_to_segment(
                    (float(x), float(y)),
                    hitbox.get("p1", (0.0, 0.0)),
                    hitbox.get("p2", (0.0, 0.0)),
                )
            else:
                continue
            if distance <= radius and distance / radius < best_score:
                best_score = distance / radius
                best_key = hitbox.get("key")
        return best_key

    def _on_signature_motion(self, event):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            self._set_logic_hover_key(None)
            return
        self._set_logic_hover_key(
            self._logic_key_at_figure_point(event.inaxes, event.xdata, event.ydata)
        )

    def _set_artist_highlight(self, artist, enabled: bool) -> None:
        try:
            if not hasattr(artist, "_logic_original_style"):
                style = {}
                if hasattr(artist, "get_color"):
                    style["color"] = artist.get_color()
                if hasattr(artist, "get_edgecolor"):
                    style["edgecolor"] = artist.get_edgecolor()
                if hasattr(artist, "get_facecolor"):
                    style["facecolor"] = artist.get_facecolor()
                if hasattr(artist, "get_linewidth"):
                    style["linewidth"] = artist.get_linewidth()
                artist._logic_original_style = style
            style = getattr(artist, "_logic_original_style", {})
            accent = self.ui_colors.get("accent", "#0f766e")
            if enabled:
                if hasattr(artist, "set_color"):
                    artist.set_color(accent)
                if hasattr(artist, "set_edgecolor"):
                    artist.set_edgecolor(accent)
                if hasattr(artist, "set_linewidth") and "linewidth" in style:
                    artist.set_linewidth(max(float(style["linewidth"]) * 1.9, float(style["linewidth"]) + 1.2))
            else:
                if "color" in style and hasattr(artist, "set_color"):
                    artist.set_color(style["color"])
                if "edgecolor" in style and hasattr(artist, "set_edgecolor"):
                    artist.set_edgecolor(style["edgecolor"])
                if "facecolor" in style and hasattr(artist, "set_facecolor"):
                    artist.set_facecolor(style["facecolor"])
                if "linewidth" in style and hasattr(artist, "set_linewidth"):
                    artist.set_linewidth(style["linewidth"])
        except Exception:
            pass

    def _highlight_figure_logic_key(self, key, enabled: bool) -> None:
        if self.canvas_widget is None:
            return
        try:
            axes = self.canvas_widget.figure.axes
        except Exception:
            return
        for ax in axes:
            elements = getattr(ax, "_spell_logic_elements", {}) or {}
            for artist in elements.get(key, []) or []:
                self._set_artist_highlight(artist, enabled)

    def _set_logic_hover_key(self, key) -> None:
        if key == self._logic_hover_key:
            return
        old_key = self._logic_hover_key
        self._logic_hover_key = key

        if hasattr(self, "details"):
            try:
                self.details.tag_remove("logic_hover", "1.0", tk.END)
            except Exception:
                pass
        if old_key:
            self._highlight_figure_logic_key(old_key, False)
        if key:
            for start, end in self._logic_text_ranges.get(key, []):
                try:
                    self.details.tag_add("logic_hover", start, end)
                except Exception:
                    pass
            self._highlight_figure_logic_key(key, True)
        if self.canvas_widget is not None:
            try:
                self.canvas_widget.draw_idle()
            except Exception:
                pass

    def _export_selected_signature(self):
        if not self.current_spell:
            messagebox.showinfo("Export", "Sélectionne d'abord un sort.")
            return
        spell_name = str(
            self.current_spell.get("spell_name", self.current_spell.get("name", "signature"))
        ).strip()
        filename = re.sub(r"[^A-Za-z0-9._-]+", "_", spell_name).strip("_") or "signature"
        path = filedialog.asksaveasfilename(
            title="Télécharger la signature",
            defaultextension=".svg",
            initialfile=f"{filename}.svg",
            filetypes=(
                ("Image SVG vectorielle", "*.svg"),
                ("Image PNG", "*.png"),
            ),
        )
        if not path:
            return
        fig = None
        try:
            out = wiz.generate_signature_spell(
                self.current_spell,
                color_mode="color",
                point_image_path=self.point_image_path,
                style={
                    **self.style,
                    "phonetic_glyph_model": self.phonetic_glyph_model,
                    "phonetic_glyph_language": self.phonetic_glyph_language,
                },
            )
            fig = out[0] if isinstance(out, tuple) else out
            suffix = os.path.splitext(path)[1].lower()
            if suffix == ".svg":
                with plt.rc_context({"svg.fonttype": "none"}):
                    fig.savefig(path, format="svg", facecolor="white", edgecolor="none")
            else:
                fig.savefig(path, dpi=300, facecolor="white", edgecolor="none")
            messagebox.showinfo("Export", f"Signature enregistrée :\n{path}")
        except Exception as exc:
            messagebox.showerror("Export impossible", str(exc))
        finally:
            if fig is not None:
                plt.close(fig)

    def _is_create_tab_active(self):
        try:
            return self.nb.select() == str(self.tab_create)
        except Exception:
            return False

    def _on_tab_changed(self, event=None):
        if self._is_create_tab_active() and self._create_preview_dirty:
            self._create_preview_dirty = False
            self._schedule_render_create_preview(delay_ms=CREATE_PREVIEW_DELAY_MS)

    def _destroy_canvas(self, attr_name):
        canvas = getattr(self, attr_name, None)
        if canvas is None:
            return
        try:
            fig = getattr(canvas, "figure", None)
        except Exception:
            fig = None
        try:
            canvas.get_tk_widget().destroy()
        except Exception:
            pass
        if fig is not None:
            try:
                plt.close(fig)
            except Exception:
                pass
        setattr(self, attr_name, None)

    def _schedule_render_signature(self, spell, delay_ms=SIGNATURE_RENDER_DELAY_MS):
        self.current_spell = spell
        if self._render_job is not None:
            try:
                self.after_cancel(self._render_job)
            except Exception:
                pass
        self._render_job = self.after(delay_ms, lambda: self._render_signature(self.current_spell))

    def _schedule_render_create_preview(self, delay_ms=CREATE_PREVIEW_DELAY_MS):
        if not self._is_create_tab_active():
            self._create_preview_dirty = True
            return
        if self._create_render_job is not None:
            try:
                self.after_cancel(self._create_render_job)
            except Exception:
                pass
        self._create_render_job = self.after(delay_ms, self._render_create_preview)

    def _signature_style_payload(self):
        return {
            **self.style,
            "phonetic_glyph_model": self.phonetic_glyph_model,
            "phonetic_glyph_language": self.phonetic_glyph_language,
        }

    def _make_signature_figure(self, spell, side=None):
        out = wiz.generate_signature_spell(
            spell,
            color_mode="color",
            point_image_path=self.point_image_path,
            style=self._signature_style_payload(),
        )
        fig = out[0] if isinstance(out, tuple) else out
        if side:
            try:
                dpi = float(fig.get_dpi() or 100.0)
                fig.set_size_inches(float(side) / dpi, float(side) / dpi, forward=True)
            except Exception:
                pass
        return fig

    def _render_signature(self, spell):
        self._render_job = None
        if self.canvas_widget:
            for attr_name in ("_scroll_cid", "_signature_motion_cid", "_signature_leave_cid"):
                cid = getattr(self, attr_name, None)
                if cid is None:
                    continue
                try:
                    self.canvas_widget.mpl_disconnect(cid)
                except Exception:
                    pass
                setattr(self, attr_name, None)
        self._destroy_canvas("canvas_widget")
        # La toolbar est coûteuse à reconstruire; on la garde si possible.
        preview_side = self._signature_preview_side()
        fig = self._make_signature_figure(spell, side=preview_side)

        self.canvas_widget = FigureCanvasTkAgg(fig, master=self.fig_canvas_frame)
        self.canvas_widget.get_tk_widget().pack(fill="both", expand=True)
        self._fit_signature_view(self.signature_view_mode, draw=False)
        self.canvas_widget.draw()

        if self.toolbar is None:
            self.toolbar = NavigationToolbar2Tk(
                self.canvas_widget,
                self.toolbar_frame,
                pack_toolbar=False,
            )
            self.toolbar.pack(fill="x")
        else:
            self.toolbar.canvas = self.canvas_widget
            self.canvas_widget.toolbar = self.toolbar
            self.toolbar._id_press = self.canvas_widget.mpl_connect(
                'button_press_event', self.toolbar._zoom_pan_handler)
            self.toolbar._id_release = self.canvas_widget.mpl_connect(
                'button_release_event', self.toolbar._zoom_pan_handler)
            self.toolbar._id_drag = self.canvas_widget.mpl_connect(
                'motion_notify_event', self.toolbar.mouse_move)
        self.toolbar.update()

        # Zoom à la molette
        def _on_scroll(event):
            ax = fig.axes[0] if fig.axes else None
            if ax is None or event.xdata is None or event.ydata is None:
                return
            xdata, ydata = event.xdata, event.ydata
            scale = 1.2 if (getattr(event, "button", None) in ("up", None) and getattr(event, "step", 1) > 0) else (1/1.2)
            xlim = ax.get_xlim(); ylim = ax.get_ylim()
            ax.set_xlim([xdata - (xdata - xlim[0]) * scale, xdata + (xlim[1] - xdata) * scale])
            ax.set_ylim([ydata - (ydata - ylim[0]) * scale, ydata + (ylim[1] - ydata) * scale])
            self.canvas_widget.draw_idle()

        self._scroll_cid = self.canvas_widget.mpl_connect('scroll_event', _on_scroll)
        self._signature_motion_cid = self.canvas_widget.mpl_connect(
            "motion_notify_event",
            self._on_signature_motion,
        )
        self._signature_leave_cid = self.canvas_widget.mpl_connect(
            "figure_leave_event",
            lambda _event: self._set_logic_hover_key(None),
        )
        try: 
            plt.close(fig)
        except Exception: 
            pass

    # -------------------- Réglages --------------------
    def _style_changed(self, *args):
        self.style.update({
            "organ_border": self.var_organ_border.get(),
            "nerve_border": self.var_nerve_border.get(),
        })
        self._queue_settings_save()
        if self.current_spell:
            self._schedule_render_signature(self.current_spell, delay_ms=SIGNATURE_RENDER_DELAY_MS)

    # -------------------- Paramètres : fichiers & images --------------------
    def _pick_spells_csv(self):
        p = filedialog.askopenfilename(title="Choisir spells.csv", filetypes=[("CSV","*.csv")])
        if p:
            self.var_spells_path.set(p)
            self.path_spells_csv = p
            self.df_spells = self._load_csv_safe(p)
            self._populate_tree(self.tree_spells, self.df_spells)
            self._refresh_spell_list()
            self._save_settings_safely()

    def _pick_attrs_csv(self):
        p = filedialog.askopenfilename(title="Choisir attributes_list.csv", filetypes=[("CSV","*.csv")])
        if p:
            self.var_attrs_path.set(p)
            self.path_attrs_csv = p
            self.df_attrs = self._load_csv_safe(p)
            self._populate_tree(self.tree_attrs, self.df_attrs)
            wiz.attributes_csv = p
            wiz.df_attr = self.df_attrs
            wiz._rebuild_mappings()
            # >>> Mettre à jour les combobox de l’onglet Création
            self._refresh_create_combos()
            self._save_settings_safely()
            if self.current_spell:
                self._schedule_render_signature(self.current_spell)

    def _pick_point_image(self):
        p = filedialog.askopenfilename(title="Image points principaux", filetypes=[("Images","*.png;*.jpg;*.jpeg;*.bmp")])
        if p:
            self.var_point_img.set(p)
            self.point_image_path = p
            self._save_settings_safely()
            if self.current_spell:
                self._schedule_render_signature(self.current_spell)

    def _make_treeview(self, parent, title="Aperçu"):
        box = ttk.LabelFrame(parent, text=title); box.pack(fill="both", expand=True, pady=6)
        tree = ttk.Treeview(box, columns=[], show="headings", height=8)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y"); hsb.pack(side="bottom", fill="x")
        return tree

    # -------------------- Onglet Paramètres avancés : géométrie du d20 --------------------
    def _build_params_adv_tab(self):
        root = ttk.Frame(self.tab_params_adv, padding=8)
        root.pack(fill="both", expand=True)
        split = ttk.Panedwindow(root, orient="horizontal")
        split.pack(fill="both", expand=True)
        self.d20_canvases = {}
        self.d20_status_vars = {}
        for mode, title in (
            ("vertex", "D20 classique - appui sur un sommet"),
            ("edge", "D20 sur une arête - symétrie axiale"),
        ):
            panel = ttk.LabelFrame(split, text=title, padding=7)
            split.add(panel, weight=1)
            status = tk.StringVar(value="")
            canvas = tk.Canvas(
                panel,
                background=self.ui_colors["surface"],
                highlightthickness=1,
                highlightbackground=self.ui_colors["border"],
            )
            canvas.pack(fill="both", expand=True)
            ttk.Label(panel, textvariable=status).pack(anchor="w", pady=(6, 0))
            canvas.bind(
                "<Configure>",
                lambda _event, current_mode=mode: self._draw_d20_figure(current_mode),
            )
            self.d20_canvases[mode] = canvas
            self.d20_status_vars[mode] = status
        self.after_idle(self._redraw_d20_figures)

    def _redraw_d20_figures(self):
        if not hasattr(self, "d20_canvases"):
            return
        for mode in ("vertex", "edge"):
            self._draw_d20_figure(mode)

    def _draw_d20_figure(self, mode):
        canvas = self.d20_canvases.get(mode)
        if canvas is None:
            return
        canvas.delete("all")
        projection = d20.project_d20(mode)
        width = max(320, canvas.winfo_width())
        height = max(320, canvas.winfo_height())
        margin = 58.0
        visible_points = [projection.points[index] for index in projection.visible_vertices]
        min_x = min(point[0] for point in visible_points)
        max_x = max(point[0] for point in visible_points)
        min_y = min(point[1] for point in visible_points)
        max_y = max(point[1] for point in visible_points)
        scale = min(
            (width - 2.0 * margin) / max(max_x - min_x, 1e-6),
            (height - 2.0 * margin) / max(max_y - min_y, 1e-6),
        )
        center_x = width / 2.0 - ((min_x + max_x) / 2.0) * scale
        center_y = height / 2.0 + ((min_y + max_y) / 2.0) * scale

        def screen_point(index):
            x, y = projection.points[index]
            return center_x + x * scale, center_y - y * scale

        support = set(projection.support_vertices)
        edge_order = sorted(
            projection.visible_edges,
            key=lambda edge: (projection.depths[edge[0]] + projection.depths[edge[1]]) / 2.0,
        )
        for edge in edge_order:
            x1, y1 = screen_point(edge[0])
            x2, y2 = screen_point(edge[1])
            is_support = edge[0] in support and edge[1] in support
            canvas.create_line(
                x1,
                y1,
                x2,
                y2,
                fill=self.ui_colors["accent"] if is_support else self.ui_colors["text"],
                width=3.2 if is_support else 2.2,
                capstyle="round",
                joinstyle="round",
            )

        label_positions = []
        for index in projection.visible_vertices:
            x, y = screen_point(index)
            is_support = index in support
            point_radius = 5.0 if is_support else 4.2
            canvas.create_oval(
                x - point_radius,
                y - point_radius,
                x + point_radius,
                y + point_radius,
                fill=self.ui_colors["accent"] if is_support else self.ui_colors["surface"],
                outline=self.ui_colors["accent"] if is_support else self.ui_colors["text"],
                width=2,
            )

            projected_x, projected_y = projection.points[index]
            length = math.hypot(projected_x, projected_y)
            if length < 1e-6:
                offset_x, offset_y = 0.0, -24.0
            else:
                offset_x = projected_x / length * 23.0
                offset_y = -projected_y / length * 23.0
            label_x = min(width - 16.0, max(16.0, x + offset_x))
            label_y = min(height - 16.0, max(16.0, y + offset_y))
            for previous_x, previous_y in label_positions:
                if math.hypot(label_x - previous_x, label_y - previous_y) < 22.0:
                    label_y = min(height - 16.0, label_y + 24.0)
            label_positions.append((label_x, label_y))
            canvas.create_line(
                x,
                y,
                label_x,
                label_y,
                fill=self.ui_colors["muted"],
                width=1,
            )
            badge_radius = 10.5
            canvas.create_oval(
                label_x - badge_radius,
                label_y - badge_radius,
                label_x + badge_radius,
                label_y + badge_radius,
                fill=self.ui_colors["surface"],
                outline=self.ui_colors["accent"] if is_support else self.ui_colors["border"],
                width=2 if is_support else 1,
            )
            canvas.create_text(
                label_x,
                label_y,
                text=d20.VERTEX_NAMES[index],
                fill=self.ui_colors["accent"] if is_support else self.ui_colors["text"],
                font=("Segoe UI Semibold", 9),
            )

        names = ", ".join(d20.VERTEX_NAMES[index] for index in projection.visible_vertices)
        self.d20_status_vars[mode].set(
            f"{len(projection.visible_edges)} arêtes visibles · "
            f"{len(projection.visible_vertices)} sommets : {names}"
        )

    # ============================================================
    #                 ONGLET "CRÉER UN SORT"
    # ============================================================
    def _get_attr_values(self, col_name: str):
        """
        Retourne une liste triée (insensible à la casse) des valeurs possibles pour `col_name`.
        Priorité :
          1) self.df_attrs (attributes_list.csv)
          2) wiz.df_attr (si chargé dans le module)
          3) self.df_spells (colonne homonyme si présente)
        """
        vals = []

        def _uniq_clean(series):
            return (
                pd.Series(series)
                .dropna().astype(str).map(lambda s: s.strip())
                .replace("", pd.NA).dropna().unique().tolist()
            )

        # 1) attributes_list.csv
        try:
            if getattr(self, "df_attrs", None) is not None and col_name in self.df_attrs.columns:
                vals = _uniq_clean(self.df_attrs[col_name])
        except Exception:
            pass

        # 2) module wiz
        if not vals:
            try:
                if hasattr(wiz, "df_attr") and isinstance(wiz.df_attr, pd.DataFrame) and col_name in wiz.df_attr.columns:
                    vals = _uniq_clean(wiz.df_attr[col_name])
            except Exception:
                pass

        # 3) fallback: spells.csv
        if not vals:
            try:
                if getattr(self, "df_spells", None) is not None and col_name in self.df_spells.columns:
                    vals = _uniq_clean(self.df_spells[col_name])
            except Exception:
                pass

        return sorted(vals, key=lambda s: s.casefold()) if vals else []

    def _refresh_create_combos(self):
        """
        Remplit toutes les Combobox de l'onglet 'Créer un sort' avec les valeurs d'attributes_list.csv (ou fallbacks).
        """
        if not hasattr(self, "cb_new_level"):
            return  # pas encore construit

        mapping = {
            "level":    self.cb_new_level,
            "school":   self.cb_new_school,
            "duration": self.cb_new_duration,
            "range":    self.cb_new_range,
            "area":     self.cb_new_area,
            "attack":   self.cb_new_attack,
            "type":     self.cb_new_type,
            "tag":      self.cb_new_tag,
        }

        for col, cb in mapping.items():
            vals = self._get_attr_values(col)
            cb["values"] = vals

    # -------------------- UI: atelier phonétique --------------------
    def _build_phonetic_tab(self):
        root = ttk.Frame(self.tab_phonetic, padding=8)
        root.pack(fill="both", expand=True)
        model_bar = ttk.Frame(root)
        model_bar.pack(fill="x", pady=(0, 7))
        ttk.Label(model_bar, text="Représentation").pack(side="left")
        self.phonetic_model_by_label = {
            label: model for model, label in phonetic.GLYPH_MODEL_LABELS.items()
        }
        self.var_phonetic_model = tk.StringVar(
            value=phonetic.GLYPH_MODEL_LABELS[self.phonetic_glyph_model]
        )
        model_combo = ttk.Combobox(
            model_bar,
            textvariable=self.var_phonetic_model,
            values=tuple(self.phonetic_model_by_label),
            state="readonly",
            width=30,
        )
        model_combo.pack(side="left", padx=(8, 0))
        model_combo.bind("<<ComboboxSelected>>", self._on_phonetic_model_selected)
        ttk.Label(model_bar, text="Langue").pack(side="left", padx=(18, 0))
        self.phonetic_language_by_label = {
            label: language for language, label in phonetic.GLYPH_LANGUAGE_LABELS.items()
        }
        self.var_phonetic_language = tk.StringVar(
            value=phonetic.GLYPH_LANGUAGE_LABELS[self.phonetic_glyph_language]
        )
        language_combo = ttk.Combobox(
            model_bar,
            textvariable=self.var_phonetic_language,
            values=tuple(self.phonetic_language_by_label),
            state="readonly",
            width=18,
        )
        language_combo.pack(side="left", padx=(8, 0))
        language_combo.bind("<<ComboboxSelected>>", self._on_phonetic_language_selected)
        ttk.Button(
            model_bar,
            text="Basculer",
            command=self._toggle_phonetic_language,
        ).pack(side="left", padx=(5, 0))
        self.phonetic_split = ttk.Panedwindow(root, orient="horizontal")
        self.phonetic_split.pack(fill="both", expand=True)
        left = ttk.Frame(self.phonetic_split, padding=(0, 0, 5, 0))
        right = ttk.Frame(self.phonetic_split, padding=(5, 0, 0, 0))
        self.phonetic_split.add(left, weight=3)
        self.phonetic_split.add(right, weight=2)

        source_box = ttk.LabelFrame(left, text="Français → latin → glyphes", padding=7)
        source_box.pack(fill="x")
        self.phonetic_source_text = tk.Text(source_box, height=4, wrap="word")
        self.phonetic_source_text.pack(fill="x", expand=True)
        self.phonetic_source_text.insert("1.0", "orbe chromatique")
        self.phonetic_source_text.bind(
            "<KeyRelease>", lambda _event: self._schedule_phonetic_analysis()
        )
        latin_row = ttk.Frame(source_box)
        latin_row.pack(fill="x", pady=(5, 0))
        ttk.Label(latin_row, text="Latin").pack(side="left")
        self.var_phonetic_latin_text = tk.StringVar(value="")
        ttk.Entry(
            latin_row,
            textvariable=self.var_phonetic_latin_text,
            state="readonly",
        ).pack(side="left", fill="x", expand=True, padx=(7, 0))
        source_actions = ttk.Frame(source_box)
        source_actions.pack(fill="x", pady=(5, 0))
        ttk.Button(
            source_actions,
            text="Analyser",
            command=self._analyze_phonetic_text,
            style="Accent.TButton",
        ).pack(side="left")
        self.var_phonetic_split_colors = tk.BooleanVar(value=self.phonetic_split_colors)
        ttk.Checkbutton(
            source_actions,
            text="Distinguer consonnes / voyelles",
            variable=self.var_phonetic_split_colors,
            command=self._on_phonetic_color_toggle,
        ).pack(side="right")
        self.var_phonetic_status = tk.StringVar(value="Pipeline : français → latin → glyphes")
        ttk.Label(source_actions, textvariable=self.var_phonetic_status).pack(
            side="left", padx=10
        )

        glyph_box = ttk.LabelFrame(left, text="Glyphes générés", padding=5)
        glyph_box.pack(fill="x", pady=(8, 0))
        self.phonetic_canvas = tk.Canvas(
            glyph_box,
            height=245,
            background=self.ui_colors["surface"],
            highlightthickness=0,
        )
        source_scroll = ttk.Scrollbar(
            glyph_box,
            orient="horizontal",
            command=self.phonetic_canvas.xview,
        )
        self.phonetic_canvas.configure(xscrollcommand=source_scroll.set)
        self.phonetic_canvas.pack(fill="x", expand=True)
        source_scroll.pack(fill="x")

        debug_box = ttk.LabelFrame(left, text="Extraction / debug", padding=5)
        debug_box.pack(fill="both", expand=True, pady=(8, 0))
        debug_columns = ("word", "latin", "ipa", "groups", "hint")
        self.phonetic_debug_tree = ttk.Treeview(
            debug_box,
            columns=debug_columns,
            show="headings",
            height=10,
        )
        debug_headings = {
            "word": "Français",
            "latin": "Latin",
            "ipa": "Phonèmes IPA",
            "groups": "Groupes",
            "hint": "Lecture approx.",
        }
        debug_widths = {"word": 130, "latin": 150, "ipa": 220, "groups": 220, "hint": 170}
        for column in debug_columns:
            self.phonetic_debug_tree.heading(column, text=debug_headings[column])
            self.phonetic_debug_tree.column(
                column,
                width=debug_widths[column],
                minwidth=90,
                stretch=True,
            )
        debug_vscroll = ttk.Scrollbar(
            debug_box,
            orient="vertical",
            command=self.phonetic_debug_tree.yview,
        )
        debug_hscroll = ttk.Scrollbar(
            debug_box,
            orient="horizontal",
            command=self.phonetic_debug_tree.xview,
        )
        self.phonetic_debug_tree.configure(
            yscrollcommand=debug_vscroll.set,
            xscrollcommand=debug_hscroll.set,
        )
        self.phonetic_debug_tree.grid(row=0, column=0, sticky="nsew")
        debug_vscroll.grid(row=0, column=1, sticky="ns")
        debug_hscroll.grid(row=1, column=0, sticky="ew")
        debug_box.columnconfigure(0, weight=1)
        debug_box.rowconfigure(0, weight=1)

        builder_box = ttk.LabelFrame(right, text="Construction inverse", padding=7)
        builder_box.pack(fill="x")
        builder_box.columnconfigure(1, weight=1)

        consonant_values = ("∅  -  aucune",) + phonetic.phoneme_labels("consonant")
        vowel_values = ("∅  -  aucune",) + phonetic.phoneme_labels("vowel")
        self.phonetic_label_by_symbol = {
            item.symbol: item.label
            for item in (*phonetic.CONSONANTS, *phonetic.VOWELS)
        }
        self.var_phonetic_consonant = tk.StringVar(value=consonant_values[1])
        self.var_phonetic_vowel = tk.StringVar(value=vowel_values[1])
        self.var_phonetic_order = tk.StringVar(value="CV")

        ttk.Label(builder_box, text="Consonne").grid(row=0, column=0, sticky="w", pady=3)
        consonant_combo = ttk.Combobox(
            builder_box,
            textvariable=self.var_phonetic_consonant,
            values=consonant_values,
            state="readonly",
        )
        consonant_combo.grid(row=0, column=1, sticky="ew", pady=3)
        ttk.Label(builder_box, text="Voyelle").grid(row=1, column=0, sticky="w", pady=3)
        vowel_combo = ttk.Combobox(
            builder_box,
            textvariable=self.var_phonetic_vowel,
            values=vowel_values,
            state="readonly",
        )
        vowel_combo.grid(row=1, column=1, sticky="ew", pady=3)

        order_row = ttk.Frame(builder_box)
        order_row.grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Label(order_row, text="Ordre").pack(side="left", padx=(0, 8))
        ttk.Radiobutton(
            order_row,
            text="Consonne → voyelle",
            value="CV",
            variable=self.var_phonetic_order,
            command=self._render_phonetic_builder_preview,
        ).pack(side="left")
        ttk.Radiobutton(
            order_row,
            text="Voyelle → consonne",
            value="VC",
            variable=self.var_phonetic_order,
            command=self._render_phonetic_builder_preview,
        ).pack(side="left", padx=(8, 0))
        consonant_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self._on_phonetic_inventory_combo("consonant")
        )
        vowel_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self._on_phonetic_inventory_combo("vowel")
        )

        self.phonetic_builder_preview = tk.Canvas(
            builder_box,
            width=260,
            height=120,
            background=self.ui_colors["surface"],
            highlightthickness=1,
            highlightbackground=self.ui_colors["border"],
        )
        self.phonetic_builder_preview.grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(4, 6),
        )

        add_row = ttk.Frame(builder_box)
        add_row.grid(row=4, column=0, columnspan=2, sticky="ew")
        ttk.Button(
            add_row,
            text="Ajouter le glyphe",
            command=self._add_phonetic_builder_glyph,
            style="Accent.TButton",
        ).pack(side="left")
        ttk.Button(
            add_row,
            text="Espace",
            command=self._add_phonetic_builder_space,
        ).pack(side="left", padx=4)
        ttk.Button(
            add_row,
            text="Retirer",
            command=self._remove_phonetic_builder_item,
        ).pack(side="right")
        ttk.Button(
            add_row,
            text="Effacer",
            command=self._clear_phonetic_builder,
        ).pack(side="right", padx=4)

        inventory_box = ttk.LabelFrame(right, text="Inventaire visuel", padding=5)
        inventory_box.pack(fill="x", pady=(8, 0))
        self.phonetic_inventory_tabs = ttk.Notebook(inventory_box, height=175)
        self.phonetic_inventory_tabs.pack(fill="x", expand=True)
        self.phonetic_inventory_frames = {}
        self.phonetic_inventory_canvases = {}
        for kind, title in (("consonant", "Consonnes"), ("vowel", "Voyelles")):
            inventory_frame = ttk.Frame(self.phonetic_inventory_tabs)
            self.phonetic_inventory_tabs.add(inventory_frame, text=title)
            inventory_canvas = tk.Canvas(
                inventory_frame,
                height=145,
                background=self.ui_colors["surface"],
                highlightthickness=0,
            )
            inventory_scroll = ttk.Scrollbar(
                inventory_frame,
                orient="vertical",
                command=inventory_canvas.yview,
            )
            inventory_canvas.configure(yscrollcommand=inventory_scroll.set)
            inventory_canvas.pack(side="left", fill="both", expand=True)
            inventory_scroll.pack(side="right", fill="y")
            inventory_canvas.bind(
                "<Configure>",
                lambda _event, current_kind=kind: self._draw_phonetic_inventory(current_kind),
            )
            inventory_canvas.bind(
                "<MouseWheel>",
                lambda event, current_canvas=inventory_canvas: current_canvas.yview_scroll(
                    -1 * int(event.delta / 120), "units"
                ),
            )
            self.phonetic_inventory_frames[kind] = inventory_frame
            self.phonetic_inventory_canvases[kind] = inventory_canvas

        sequence_box = ttk.LabelFrame(right, text="Suite construite", padding=5)
        sequence_box.pack(fill="x", pady=(8, 0))
        self.phonetic_builder_canvas = tk.Canvas(
            sequence_box,
            height=125,
            background=self.ui_colors["surface"],
            highlightthickness=0,
        )
        builder_scroll = ttk.Scrollbar(
            sequence_box,
            orient="horizontal",
            command=self.phonetic_builder_canvas.xview,
        )
        self.phonetic_builder_canvas.configure(xscrollcommand=builder_scroll.set)
        self.phonetic_builder_canvas.pack(fill="x", expand=True)
        builder_scroll.pack(fill="x")

        result_box = ttk.LabelFrame(right, text="Lecture obtenue", padding=7)
        result_box.pack(fill="x", pady=(8, 0))
        result_box.columnconfigure(1, weight=1)
        self.var_phonetic_builder_ipa = tk.StringVar(value="/")
        self.var_phonetic_builder_hint = tk.StringVar(value="")
        ttk.Label(result_box, text="IPA").grid(row=0, column=0, sticky="w")
        ttk.Entry(
            result_box,
            textvariable=self.var_phonetic_builder_ipa,
            state="readonly",
        ).grid(row=0, column=1, sticky="ew", padx=(7, 0))
        ttk.Label(result_box, text="Approximation").grid(row=1, column=0, sticky="w", pady=(5, 0))
        ttk.Entry(
            result_box,
            textvariable=self.var_phonetic_builder_hint,
            state="readonly",
        ).grid(row=1, column=1, sticky="ew", padx=(7, 0), pady=(5, 0))
        speech_row = ttk.Frame(result_box)
        speech_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(7, 0))
        self.var_phonetic_speech_status = tk.StringVar(value="")
        ttk.Button(
            speech_row,
            text="Écouter",
            command=self._speak_phonetic_builder,
            style="Accent.TButton",
        ).pack(side="left")
        ttk.Label(
            speech_row,
            textvariable=self.var_phonetic_speech_status,
        ).pack(side="left", padx=8)

        latin_lookup_box = ttk.LabelFrame(right, text="Latin → français", padding=7)
        latin_lookup_box.pack(fill="x", pady=(8, 0))
        latin_lookup_box.columnconfigure(1, weight=1)
        self.var_phonetic_latin_lookup = tk.StringVar(value="creatura magia")
        self.var_phonetic_latin_lookup_result = tk.StringVar(value="")
        ttk.Label(latin_lookup_box, text="Latin").grid(row=0, column=0, sticky="w")
        latin_lookup_entry = ttk.Entry(
            latin_lookup_box,
            textvariable=self.var_phonetic_latin_lookup,
        )
        latin_lookup_entry.grid(row=0, column=1, sticky="ew", padx=(7, 0))
        latin_lookup_entry.bind(
            "<KeyRelease>", lambda _event: self._update_phonetic_latin_lookup()
        )
        ttk.Label(latin_lookup_box, text="Français").grid(row=1, column=0, sticky="w", pady=(5, 0))
        ttk.Entry(
            latin_lookup_box,
            textvariable=self.var_phonetic_latin_lookup_result,
            state="readonly",
        ).grid(row=1, column=1, sticky="ew", padx=(7, 0), pady=(5, 0))

        reverse_debug_box = ttk.LabelFrame(right, text="Décodage des glyphes", padding=5)
        reverse_debug_box.pack(fill="both", expand=True, pady=(8, 0))
        reverse_columns = ("index", "mode", "phones")
        self.phonetic_builder_tree = ttk.Treeview(
            reverse_debug_box,
            columns=reverse_columns,
            show="headings",
            height=8,
        )
        for column, title, width in (
            ("index", "#", 45),
            ("mode", "Structure", 100),
            ("phones", "Phonèmes lus", 190),
        ):
            self.phonetic_builder_tree.heading(column, text=title)
            self.phonetic_builder_tree.column(column, width=width, stretch=True)
        reverse_scroll = ttk.Scrollbar(
            reverse_debug_box,
            orient="vertical",
            command=self.phonetic_builder_tree.yview,
        )
        self.phonetic_builder_tree.configure(yscrollcommand=reverse_scroll.set)
        self.phonetic_builder_tree.pack(side="left", fill="both", expand=True)
        reverse_scroll.pack(side="right", fill="y")

        self.phonetic_builder_items = []
        self._render_phonetic_builder_preview()
        self._render_phonetic_builder_sequence()
        self.after_idle(lambda: self._draw_phonetic_inventory("consonant"))
        self.after_idle(lambda: self._draw_phonetic_inventory("vowel"))
        self._update_phonetic_latin_lookup()
        self.after(50, self._analyze_phonetic_text)

    def _schedule_phonetic_analysis(self, delay_ms=260):
        if self._phonetic_render_job is not None:
            try:
                self.after_cancel(self._phonetic_render_job)
            except Exception:
                pass
        self._phonetic_render_job = self.after(delay_ms, self._analyze_phonetic_text)

    def _analyze_phonetic_text(self):
        self._phonetic_render_job = None
        source = self.phonetic_source_text.get("1.0", "end-1c")
        try:
            if self.phonetic_glyph_language == "french":
                words = phonetic.phonemize_french(source)
            else:
                words = phonetic.phonemize_french_to_latin(source)
        except Exception as exc:
            self.var_phonetic_status.set(str(exc))
            words = ()
        else:
            phone_count = sum(len(word.phonemes) for word in words)
            if self.phonetic_glyph_language == "french":
                self.var_phonetic_latin_text.set("")
                self.var_phonetic_status.set(
                    f"{len(words)} mot(s) · {phone_count} phonème(s) · "
                    f"{phonetic.phonetic_backend_name()}"
                )
            else:
                latin_text = " ".join(word.text for word in words)
                self.var_phonetic_latin_text.set(latin_text)
                self.var_phonetic_status.set(
                    f"{len(words)} mot(s) · {phone_count} phonème(s) · "
                    "latin classique"
                )

        for item in self.phonetic_debug_tree.get_children():
            self.phonetic_debug_tree.delete(item)
        for word in words:
            self.phonetic_debug_tree.insert(
                "",
                "end",
                values=(
                    word.source_or_text,
                    word.text if self.phonetic_glyph_language == "latin" else "",
                    " ".join(word.phonemes),
                    word.grouping,
                    phonetic.pronunciation_hint(word.phonemes),
                ),
            )
        self._last_phonetic_words = tuple(words)
        self._draw_phonetic_words(words)

    def _update_phonetic_latin_lookup(self):
        if not hasattr(self, "var_phonetic_latin_lookup_result"):
            return
        source = self.var_phonetic_latin_lookup.get()
        pairs = phonetic.french_from_latin_text(source)
        result = " ".join(french if french != "?" else f"?{latin}?" for latin, french in pairs)
        self.var_phonetic_latin_lookup_result.set(result)

    def _draw_ui_phonetic_glyph(self, canvas, center_x, center_y, size, glyph,
                                *, width=3.0, color=None, tags=()):
        ink = color or self.ui_colors["text"]
        split_colors = (
            self.var_phonetic_split_colors.get()
            if hasattr(self, "var_phonetic_split_colors")
            else self.phonetic_split_colors
        )
        phonetic.draw_glyph(
            canvas,
            center_x,
            center_y,
            size,
            glyph,
            color=ink,
            consonant_color=self.ui_colors["consonant"] if split_colors else ink,
            vowel_color=self.ui_colors["vowel"] if split_colors else ink,
            width=width,
            tags=tags,
            asset_folder=self.phonetic_glyph_folder,
            image_cache=self.phonetic_asset_cache,
            tint_assets=split_colors,
            model=self.phonetic_glyph_model,
        )

    def _on_phonetic_model_selected(self, _event=None):
        model = self.phonetic_model_by_label.get(self.var_phonetic_model.get())
        if model is None:
            return
        self.phonetic_glyph_model = model
        self._redraw_phonetic_visuals()
        if self.current_spell:
            self._schedule_render_signature(self.current_spell)
        if self._is_create_tab_active():
            self._schedule_render_create_preview()
        else:
            self._create_preview_dirty = True
        self._queue_settings_save()

    def _on_phonetic_language_selected(self, _event=None):
        language = self.phonetic_language_by_label.get(self.var_phonetic_language.get())
        if language is None:
            return
        self.phonetic_glyph_language = language
        self._analyze_phonetic_text()
        self._redraw_phonetic_visuals()
        if self.current_spell:
            self._schedule_render_signature(self.current_spell)
        if self._is_create_tab_active():
            self._schedule_render_create_preview()
        else:
            self._create_preview_dirty = True
        self._queue_settings_save()

    def _toggle_phonetic_language(self):
        self.phonetic_glyph_language = (
            "french" if self.phonetic_glyph_language == "latin" else "latin"
        )
        self.var_phonetic_language.set(
            phonetic.GLYPH_LANGUAGE_LABELS[self.phonetic_glyph_language]
        )
        self._on_phonetic_language_selected()

    def _on_phonetic_color_toggle(self):
        self.phonetic_split_colors = bool(self.var_phonetic_split_colors.get())
        self._redraw_phonetic_visuals()
        self._queue_settings_save()

    def _redraw_phonetic_visuals(self):
        if not hasattr(self, "phonetic_canvas"):
            return
        self._draw_phonetic_words(self._last_phonetic_words)
        self._render_phonetic_builder_preview()
        self._render_phonetic_builder_sequence()
        self._draw_phonetic_inventory("consonant")
        self._draw_phonetic_inventory("vowel")

    def _draw_phonetic_words(self, words):
        canvas = self.phonetic_canvas
        canvas.delete("all")
        x = 35.0
        glyph_size = 76.0
        glyph_gap = 8.0
        for word_index, word in enumerate(words):
            word_start = x
            for glyph_index, glyph in enumerate(word.glyphs):
                glyph_tag = f"source-glyph-{word_index}-{glyph_index}"
                center_x = x + glyph_size / 2.0
                self._draw_ui_phonetic_glyph(
                    canvas,
                    center_x,
                    118,
                    glyph_size,
                    glyph,
                    width=3.0,
                    tags=(glyph_tag,),
                )
                glyph_bounds = canvas.bbox(glyph_tag)
                if glyph_bounds is not None:
                    shift_x = x - glyph_bounds[0]
                    canvas.move(glyph_tag, shift_x, 0)
                    glyph_bounds = canvas.bbox(glyph_tag)
                    center_x = (glyph_bounds[0] + glyph_bounds[2]) / 2.0
                canvas.create_text(
                    center_x,
                    207,
                    text=f"/{glyph.ipa}/",
                    fill=self.ui_colors["muted"],
                    font=("Segoe UI", 10),
                    tags=(glyph_tag,),
                )
                combined_bounds = canvas.bbox(glyph_tag)
                x = (combined_bounds[2] if combined_bounds is not None else x + glyph_size) + glyph_gap
            word_end = max(x - glyph_gap, word_start + glyph_size)
            canvas.create_text(
                (word_start + word_end) / 2.0,
                23,
                text=word.text,
                fill=self.ui_colors["text"],
                font=("Segoe UI", 11, "bold"),
            )
            if word_index < len(words) - 1:
                canvas.create_line(
                    word_end + 9,
                    55,
                    word_end + 9,
                    183,
                    fill=self.ui_colors["border"],
                    width=1,
                )
            x = word_end + 34
        canvas.configure(scrollregion=(0, 0, max(x + 20, canvas.winfo_width()), 238))

    def _selected_phonetic_glyph(self):
        consonant = phonetic.symbol_from_label(self.var_phonetic_consonant.get())
        vowel = phonetic.symbol_from_label(self.var_phonetic_vowel.get())
        return phonetic.make_glyph(consonant, vowel, self.var_phonetic_order.get())

    def _on_phonetic_inventory_combo(self, kind):
        frame = self.phonetic_inventory_frames.get(kind)
        if frame is not None:
            self.phonetic_inventory_tabs.select(frame)
        self._render_phonetic_builder_preview()
        self._draw_phonetic_inventory(kind)

    def _select_phonetic_inventory_symbol(self, kind, symbol):
        label = self.phonetic_label_by_symbol[symbol]
        if kind == "consonant":
            self.var_phonetic_consonant.set(label)
        else:
            self.var_phonetic_vowel.set(label)
        self._on_phonetic_inventory_combo(kind)

    def _draw_phonetic_inventory(self, kind):
        canvas = self.phonetic_inventory_canvases.get(kind)
        if canvas is None:
            return
        canvas.delete("all")
        items = phonetic.CONSONANTS if kind == "consonant" else phonetic.VOWELS
        selected_label = (
            self.var_phonetic_consonant.get()
            if kind == "consonant"
            else self.var_phonetic_vowel.get()
        )
        selected_symbol = phonetic.symbol_from_label(selected_label)
        available_width = max(320, canvas.winfo_width())
        cell_width = 96
        cell_height = 104
        columns = max(3, int((available_width - 12) // cell_width))
        for index, info in enumerate(items):
            row, column = divmod(index, columns)
            x0 = 8 + column * cell_width
            y0 = 8 + row * cell_height
            x1 = x0 + cell_width - 8
            y1 = y0 + cell_height - 8
            tag = f"inventory-{kind}-{index}"
            selected = info.symbol == selected_symbol
            canvas.create_rectangle(
                x0,
                y0,
                x1,
                y1,
                fill=self.ui_colors["accent_soft"] if selected else self.ui_colors["surface"],
                outline=self.ui_colors["accent"] if selected else self.ui_colors["border"],
                width=2 if selected else 1,
                tags=(tag,),
            )
            glyph = phonetic.GlyphUnit((info.symbol,))
            self._draw_ui_phonetic_glyph(
                canvas,
                (x0 + x1) / 2,
                y0 + 42,
                54,
                glyph,
                color=self.ui_colors["accent"] if selected else self.ui_colors["text"],
                width=2.4,
                tags=(tag,),
            )
            canvas.create_text(
                (x0 + x1) / 2,
                y0 + 72,
                text=f"/{info.symbol}/",
                fill=self.ui_colors["text"],
                font=("Segoe UI Semibold", 9),
                tags=(tag,),
            )
            canvas.create_text(
                (x0 + x1) / 2,
                y0 + 87,
                text=info.example,
                fill=self.ui_colors["muted"],
                font=("Segoe UI", 8),
                tags=(tag,),
            )
            canvas.tag_bind(
                tag,
                "<Button-1>",
                lambda _event, current_kind=kind, current_symbol=info.symbol:
                    self._select_phonetic_inventory_symbol(current_kind, current_symbol),
            )
        rows = math.ceil(len(items) / columns)
        canvas.configure(scrollregion=(0, 0, available_width, 12 + rows * cell_height))

    def _render_phonetic_builder_preview(self):
        canvas = self.phonetic_builder_preview
        canvas.delete("all")
        width = max(canvas.winfo_width(), 260)
        try:
            glyph = self._selected_phonetic_glyph()
        except ValueError:
            return
        self._draw_ui_phonetic_glyph(
            canvas, width / 2.0, 56, 60, glyph, width=3.2
        )
        canvas.create_text(
            width / 2.0,
            108,
            text=f"{glyph.mode}   /{glyph.ipa}/",
            fill=self.ui_colors["text"],
            font=("Segoe UI", 11, "bold"),
        )

    def _add_phonetic_builder_glyph(self):
        try:
            glyph = self._selected_phonetic_glyph()
        except ValueError as exc:
            messagebox.showwarning("Glyphe incomplet", str(exc))
            return
        self.phonetic_builder_items.append(glyph)
        self._render_phonetic_builder_sequence()

    def _add_phonetic_builder_space(self):
        if self.phonetic_builder_items and self.phonetic_builder_items[-1] is not None:
            self.phonetic_builder_items.append(None)
            self._render_phonetic_builder_sequence()

    def _remove_phonetic_builder_item(self):
        if self.phonetic_builder_items:
            self.phonetic_builder_items.pop()
            self._render_phonetic_builder_sequence()

    def _clear_phonetic_builder(self):
        self.phonetic_builder_items.clear()
        self._render_phonetic_builder_sequence()

    def _speak_phonetic_builder(self):
        message = self.var_phonetic_builder_hint.get().strip()
        if not message:
            self.var_phonetic_speech_status.set("Aucune prononciation")
            return
        if self._phonetic_speech_thread is not None and self._phonetic_speech_thread.is_alive():
            self.var_phonetic_speech_status.set("Lecture déjà en cours")
            return

        self.var_phonetic_speech_status.set("Lecture…")
        self._phonetic_speech_result = None

        def worker():
            try:
                phonetic.speak_french(message)
            except Exception as exc:
                self._phonetic_speech_result = (False, str(exc))
            else:
                self._phonetic_speech_result = (True, "Lecture terminée")

        self._phonetic_speech_thread = threading.Thread(target=worker, daemon=True)
        self._phonetic_speech_thread.start()
        self.after(100, self._poll_phonetic_speech)

    def _poll_phonetic_speech(self):
        thread = self._phonetic_speech_thread
        if thread is not None and thread.is_alive():
            self.after(100, self._poll_phonetic_speech)
            return
        result = self._phonetic_speech_result
        if result is not None:
            success, message = result
            self.var_phonetic_speech_status.set(message if success else f"Erreur : {message}")

    def _render_phonetic_builder_sequence(self):
        canvas = self.phonetic_builder_canvas
        canvas.delete("all")
        for item in self.phonetic_builder_tree.get_children():
            self.phonetic_builder_tree.delete(item)

        x = 25.0
        phone_words = [[]]
        visible_index = 0
        for item in self.phonetic_builder_items:
            if item is None:
                if phone_words[-1]:
                    phone_words.append([])
                canvas.create_line(x + 5, 20, x + 5, 102, fill=self.ui_colors["border"])
                x += 32
                continue
            visible_index += 1
            center_x = x + 39
            self._draw_ui_phonetic_glyph(
                canvas, center_x, 51, 48, item, width=2.7
            )
            canvas.create_text(
                center_x,
                108,
                text=f"/{item.ipa}/",
                fill=self.ui_colors["muted"],
                font=("Segoe UI", 9),
            )
            self.phonetic_builder_tree.insert(
                "",
                "end",
                values=(visible_index, item.mode, " ".join(item.phonemes)),
            )
            phone_words[-1].extend(item.phonemes)
            x += 78

        phone_words = [phones for phones in phone_words if phones]
        ipa_words = ["".join(phones) for phones in phone_words]
        hint_words = [phonetic.pronunciation_hint(phones) for phones in phone_words]
        self.var_phonetic_builder_ipa.set(
            " ".join(f"/{word}/" for word in ipa_words) if ipa_words else "/"
        )
        self.var_phonetic_builder_hint.set(" ".join(hint_words))
        canvas.configure(scrollregion=(0, 0, max(x + 20, canvas.winfo_width()), 120))

    # -------------------- UI: atelier Machimi --------------------
    def _make_scrolled_text(self, parent, *, height=10, wrap="word"):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        text = tk.Text(frame, height=height, wrap=wrap)
        vscroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=vscroll.set)
        text.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")
        return text

    def _replace_text(self, widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)

    def _machimi_recipe_choices(self):
        choices = []
        for name in sorted(machimi.STANDARD_RECIPES):
            choices.append((f"sort : {name}", machimi.STANDARD_RECIPES[name]))
        for name in sorted(machimi.MATERIAL_RECIPES):
            choices.append((f"matière : {name}", machimi.MATERIAL_RECIPES[name]))
        return choices

    def _build_machimi_tab(self):
        root = ttk.Frame(self.tab_machimi, padding=8)
        root.pack(fill="both", expand=True)

        self.machimi_recipe_by_label = dict(self._machimi_recipe_choices())

        top = ttk.Frame(root)
        top.pack(fill="x", pady=(0, 7))
        ttk.Label(top, text="Recette connue").pack(side="left")
        default_label = "sort : web" if "sort : web" in self.machimi_recipe_by_label else ""
        self.var_machimi_recipe_choice = tk.StringVar(value=default_label)
        recipe_combo = ttk.Combobox(
            top,
            textvariable=self.var_machimi_recipe_choice,
            values=tuple(self.machimi_recipe_by_label),
            state="readonly",
            width=38,
        )
        recipe_combo.pack(side="left", padx=(8, 4))
        recipe_combo.bind("<<ComboboxSelected>>", self._load_selected_machimi_recipe)
        ttk.Button(top, text="Charger", command=self._load_selected_machimi_recipe).pack(side="left")

        split = ttk.Panedwindow(root, orient="horizontal")
        split.pack(fill="both", expand=True)

        left = ttk.Frame(split, padding=(0, 0, 5, 0))
        right = ttk.Frame(split, padding=(5, 0, 0, 0))
        split.add(left, weight=2)
        split.add(right, weight=3)

        input_box = ttk.LabelFrame(left, text="Test de recette", padding=7)
        input_box.pack(fill="both", expand=True)
        self.machimi_recipe_text = self._make_scrolled_text(input_box, height=14, wrap="word")
        self.machimi_recipe_text.bind("<Control-Return>", lambda _event: self._analyze_machimi_recipe())

        action_row = ttk.Frame(left)
        action_row.pack(fill="x", pady=(7, 0))
        ttk.Button(
            action_row,
            text="Analyser",
            command=self._analyze_machimi_recipe,
            style="Accent.TButton",
        ).pack(side="left")
        ttk.Button(
            action_row,
            text="Normaliser",
            command=self._normalize_machimi_recipe,
        ).pack(side="left", padx=(5, 0))
        ttk.Button(
            action_row,
            text="Effacer",
            command=lambda: self._replace_text(self.machimi_recipe_text, ""),
        ).pack(side="left", padx=(5, 0))

        self.var_machimi_status = tk.StringVar(value="")
        ttk.Label(left, textvariable=self.var_machimi_status).pack(anchor="w", pady=(7, 0))

        quick_box = ttk.LabelFrame(left, text="Exemples rapides", padding=6)
        quick_box.pack(fill="x", pady=(8, 0))
        for label in ("sort : fireball", "sort : web", "sort : acid arrow", "matière : water", "matière : sand", "matière : stone"):
            if label not in self.machimi_recipe_by_label:
                continue
            ttk.Button(
                quick_box,
                text=label.replace("sort : ", "").replace("matière : ", ""),
                command=lambda current=label: self._load_machimi_recipe_label(current),
            ).pack(side="left", padx=(0, 4), pady=2)

        output_tabs = ttk.Notebook(right)
        output_tabs.pack(fill="both", expand=True)
        tab_analysis = ttk.Frame(output_tabs)
        tab_json = ttk.Frame(output_tabs)
        tab_reference = ttk.Frame(output_tabs)
        output_tabs.add(tab_analysis, text="Décryptage")
        output_tabs.add(tab_json, text="JSON")
        output_tabs.add(tab_reference, text="Référence")

        self.machimi_analysis_text = self._make_scrolled_text(tab_analysis, height=20, wrap="word")
        self.machimi_json_text = self._make_scrolled_text(tab_json, height=20, wrap="none")
        self.machimi_reference_text = self._make_scrolled_text(tab_reference, height=20, wrap="word")
        self._replace_text(self.machimi_reference_text, self._machimi_reference_text())

        if default_label:
            self._load_machimi_recipe_label(default_label)

    def _load_selected_machimi_recipe(self, _event=None):
        self._load_machimi_recipe_label(self.var_machimi_recipe_choice.get())

    def _load_machimi_recipe_label(self, label):
        recipe = self.machimi_recipe_by_label.get(label, "")
        if not recipe:
            return
        self.var_machimi_recipe_choice.set(label)
        self._replace_text(self.machimi_recipe_text, recipe)
        self._analyze_machimi_recipe()

    def _normalize_machimi_recipe(self):
        recipe_text = self.machimi_recipe_text.get("1.0", "end-1c").strip()
        if not recipe_text:
            return
        try:
            resolved = machimi.resolve_recipe(recipe_text)
            normalized = machimi.format_recipe(resolved)
        except Exception as exc:
            self.var_machimi_status.set(f"Erreur : {exc}")
            return
        self._replace_text(self.machimi_recipe_text, normalized)
        self._analyze_machimi_recipe()

    def _analyze_machimi_recipe(self):
        recipe_text = self.machimi_recipe_text.get("1.0", "end-1c").strip()
        if not recipe_text:
            self.var_machimi_status.set("Aucune recette.")
            self._replace_text(self.machimi_analysis_text, "")
            self._replace_text(self.machimi_json_text, "")
            return
        try:
            parsed = machimi.parse_recipe(recipe_text)
            resolved = machimi.resolve_recipe(parsed)
            analysis = self._machimi_analysis_text(resolved)
            json_text = json.dumps(machimi.recipe_to_json(parsed), ensure_ascii=False, indent=2)
        except Exception as exc:
            self.var_machimi_status.set(f"Erreur : {exc}")
            self._replace_text(self.machimi_analysis_text, f"Recette impossible à lire.\n\n{exc}")
            self._replace_text(self.machimi_json_text, "")
            return

        issue_count = len(resolved.validation_issues)
        self.var_machimi_status.set(
            f"OK · {len(resolved.components)} composant(s) · "
            f"{len(resolved.active_effects)} effet(s) · {issue_count} alerte(s)"
        )
        self._replace_text(self.machimi_analysis_text, analysis)
        self._replace_text(self.machimi_json_text, json_text)

    def _machimi_analysis_text(self, resolved):
        lines = [
            "Recette normalisée",
            machimi.format_recipe(resolved),
            "",
            "Résumé",
            f"  dominante : {resolved.dominant_family or 'none'}",
            f"  types DnD : {', '.join(resolved.dnd_types()) or 'none'}",
            f"  scores : {resolved.scores or {}}",
        ]

        dice_lines = []
        for family in machimi.FAMILY_ORDER:
            if resolved.score(family):
                info = machimi.FAMILY_INFO[family]
                dice_lines.append(
                    f"  {family} ({info['name']}) = {resolved.score(family)} -> "
                    f"{resolved.dice_for_family(family)}"
                )
        if dice_lines:
            lines.extend(["", "Dés par famille", *dice_lines])

        if resolved.thresholds:
            lines.append("")
            lines.append("Seuils")
            for threshold in resolved.thresholds:
                lines.append(
                    f"  {threshold.family} {threshold.score} [{threshold.band}] "
                    f"DD{threshold.material_dc} : {threshold.consequence}"
                )

        if resolved.active_effects:
            lines.append("")
            lines.append("Effets actifs")
            for effect in resolved.active_effects:
                details = []
                if effect.dnd_type:
                    details.append(effect.dnd_type)
                if effect.suggested_saves:
                    details.append("save " + "/".join(effect.suggested_saves))
                if effect.support_bonus:
                    details.append(f"support +{effect.support_bonus}")
                if effect.note:
                    details.append(effect.note)
                suffix = f" ({', '.join(details)})" if details else ""
                lines.append(
                    f"  {effect.kind} {effect.dice} via {effect.family} "
                    f"DD{effect.material_dc}{suffix}"
                )

        if resolved.opposition_log:
            lines.extend(["", "Oppositions"])
            lines.extend(f"  {line}" for line in resolved.opposition_log)

        if resolved.validation_issues:
            lines.extend(["", "Alertes"])
            for issue in resolved.validation_issues:
                lines.append(f"  {issue.severity}:{issue.code} : {issue.message}")
        else:
            lines.extend(["", "Alertes", "  aucune"])

        lines.append("")
        lines.append("Composants")
        for index, component in enumerate(resolved.components, start=1):
            raw = component.component
            prefix = f"  {index}. "
            proportion = f"p{raw.proportion} " if raw.proportion != 1 else ""
            lines.append(prefix + proportion + "/".join(raw.shapes))
            if component.atoms:
                for atom in component.atoms:
                    family = machimi.FAMILY_INFO[atom.family]
                    power = machimi.POWER[atom.power]
                    role = f" role={atom.role}" if atom.role else ""
                    lines.append(
                        f"     {machimi.format_atom(atom)} : {family['name']} "
                        f"x{atom.quantity}, d{power['die']}, score {atom.score}{role}"
                    )
            else:
                lines.append("     aucun atome actif")
            if component.scores:
                lines.append(f"     scores : {component.scores}")
            if component.dominant_family:
                lines.append(f"     dominante : {component.dominant_family}")

        lines.extend(["", "Décryptage moteur", machimi.describe_recipe(resolved)])
        return "\n".join(lines)

    def _machimi_reference_text(self):
        lines = ["Formes"]
        for code in machimi.FORM_ORDER:
            info = machimi.FORM_INFO[code]
            lines.append(f"  {code} : {info['verb']} - {info['role']}")

        lines.extend(["", "Familles"])
        for code in machimi.FAMILY_ORDER:
            info = machimi.FAMILY_INFO[code]
            opposed = f", opposé {info['opposed']}" if info.get("opposed") else ""
            dnd_type = f", type {info['dnd_type']}" if info.get("dnd_type") else ""
            lines.append(f"  {code} : {info['name']} - {info['role']}{dnd_type}{opposed}")

        lines.extend(["", "Puissances"])
        for code in machimi.POWER_ORDER:
            info = machimi.POWER[code]
            lines.append(f"  {code} : {info['label']} - d{info['die']} - rang {info['rank']}")

        lines.extend(["", "Recettes connues"])
        for label, recipe in self.machimi_recipe_by_label.items():
            lines.append(f"  {label} = {recipe}")
        return "\n".join(lines)

    def _build_create_tab(self):
        frm = ttk.Frame(self.tab_create, padding=8)
        frm.pack(fill="both", expand=True)

        left = ttk.Frame(frm); left.pack(side="left", fill="y", padx=6)
        center = ttk.Frame(frm); center.pack(side="left", fill="both", expand=True, padx=6)

        # -------- Form --------
        row = 0
        def lab(text):
            nonlocal row
            ttk.Label(left, text=text).grid(row=row, column=0, sticky="w", pady=2)
        def add(widget):
            nonlocal row
            widget.grid(row=row, column=1, sticky="ew", pady=2)
            row += 1
        left.grid_columnconfigure(1, weight=1)

        # Nom + validation unique
        lab("Nom du sort")
        self.var_new_name = tk.StringVar(master=self)
        ent_name = ttk.Entry(left, textvariable=self.var_new_name)
        add(ent_name)
        self.lbl_name_taken = ttk.Label(left, text="", foreground="red")
        self.lbl_name_taken.grid(row=row-1, column=2, sticky="w", padx=6)
        ent_name.bind("<KeyRelease>", lambda e: self._validate_unique_name())

        # Combos depuis attributes_list
        def combo_for(attr, state="readonly"):
            # on crée vide; _refresh_create_combos viendra remplir
            cb = ttk.Combobox(left, values=[], state=state)
            return cb

        lab("Niveau"); self.cb_new_level = combo_for("level"); add(self.cb_new_level)
        lab("École"); self.cb_new_school = combo_for("school"); add(self.cb_new_school)

        lab("Temps d'incant.")
        self.var_new_cast = tk.StringVar(master=self, value="1 Action")
        add(ttk.Entry(left, textvariable=self.var_new_cast))

        lab("Durée"); self.cb_new_duration = combo_for("duration"); add(self.cb_new_duration)
        lab("Portée"); self.cb_new_range = combo_for("range"); add(self.cb_new_range)
        lab("Zone"); self.cb_new_area = combo_for("area"); add(self.cb_new_area)
        lab("Attaque/sauvegarde"); self.cb_new_attack = combo_for("attack"); add(self.cb_new_attack)

        # Flags / composantes
        flags = ttk.Frame(left); flags.grid(row=row, column=1, sticky="w"); row += 1
        self.var_new_ritual = tk.BooleanVar(master=self, value=False)
        self.var_new_conc   = tk.BooleanVar(master=self, value=False)
        self.var_new_v = tk.BooleanVar(master=self, value=True)
        self.var_new_s = tk.BooleanVar(master=self, value=True)
        self.var_new_m = tk.BooleanVar(master=self, value=False)
        ttk.Checkbutton(flags, text="Rituel", variable=self.var_new_ritual, command=self._on_create_field_change).pack(side="left")
        ttk.Checkbutton(flags, text="Concentration", variable=self.var_new_conc, command=self._on_create_field_change).pack(side="left")
        ttk.Checkbutton(flags, text="V", variable=self.var_new_v, command=self._on_create_field_change).pack(side="left")
        ttk.Checkbutton(flags, text="S", variable=self.var_new_s, command=self._on_create_field_change).pack(side="left")
        ttk.Checkbutton(flags, text="M", variable=self.var_new_m, command=self._on_create_field_change).pack(side="left")

        lab("Matériel"); self.var_new_mat = tk.StringVar(master=self, value=""); add(ttk.Entry(left, textvariable=self.var_new_mat))
        lab("Source"); self.var_new_src = tk.StringVar(master=self, value=""); add(ttk.Entry(left, textvariable=self.var_new_src))

        # Type / Tag principaux
        lab("Type (principal)"); self.cb_new_type = combo_for("type"); add(self.cb_new_type)
        lab("Tag (principal)"); self.cb_new_tag = combo_for("tag"); add(self.cb_new_tag)

        # Boutons auto (type/tag) + doublons
        btns = ttk.Frame(left); btns.grid(row=row, column=1, sticky="w", pady=4); row += 1
        ttk.Button(btns, text="Auto-générer Types", command=self._auto_generate_types).pack(side="left", padx=2)
        ttk.Button(btns, text="Auto-générer Tags", command=self._auto_generate_tags).pack(side="left", padx=2)
        ttk.Button(btns, text="Vérifier doublon (hors nom/desc.)", command=self._check_duplicate_spell).pack(side="left", padx=2)

        # Description (indices pour auto)
        lab("Description (indices)"); self.txt_new_desc = tk.Text(left, height=4, width=40); add(self.txt_new_desc)

        # Bind on change
        for cb in (self.cb_new_level, self.cb_new_school, self.cb_new_duration, self.cb_new_range,
                   self.cb_new_area, self.cb_new_attack, self.cb_new_type, self.cb_new_tag):
            cb.bind("<<ComboboxSelected>>", lambda e: self._on_create_field_change())
            cb.bind("<KeyRelease>", lambda e: self._on_create_field_change())

        # >>> Remplir les Combobox depuis attributes_list.csv
        self._refresh_create_combos()

        # Aperçu
        self.frm_create_canvas = ttk.Frame(center)
        self.frm_create_canvas.pack(fill="both", expand=True)
        self._schedule_render_create_preview(delay_ms=CREATE_PREVIEW_DELAY_MS)

    def _gather_new_spell_dict(self):
        """Récupère les valeurs du formulaire dans un dict compatible wiz.generate_signature_spell."""
        def val(cb):
            v = (cb.get() or "").strip()
            return v if v else ""
        spell = {
            "spell_name": (self.var_new_name.get() or "").strip(),
            "level": val(self.cb_new_level),
            "school": val(self.cb_new_school),
            "casting time": (self.var_new_cast.get() or "").strip(),
            "duration": val(self.cb_new_duration),
            "range": val(self.cb_new_range),
            "area": val(self.cb_new_area),
            "attack": val(self.cb_new_attack),
            "ritual": str(self.var_new_ritual.get()),
            "concentration": str(self.var_new_conc.get()),
            "vsm": " ".join([c for c, b in (("V", self.var_new_v.get()), ("S", self.var_new_s.get()), ("M", self.var_new_m.get())) if b]) or "none",
            "verbal": str(self.var_new_v.get()),
            "somatic": str(self.var_new_s.get()),
            "material": str(self.var_new_m.get()),
            "Material*": (self.var_new_mat.get() or "").strip(),
            "source": (self.var_new_src.get() or "").strip(),
            "type": (self.cb_new_type.get() or "").strip(),
            "tag":  (self.cb_new_tag.get() or "").strip(),
        }
        for i in range(1, 12):
            spell[f"type{i}"] = spell.get(f"type{i}", "")
        for i in range(2, 5):
            spell[f"tag{i}"] = spell.get(f"tag{i}", "")
        spell["_desc"] = self.txt_new_desc.get("1.0", "end").strip()
        return spell

    def _render_create_preview(self):
        self._create_render_job = None
        if not self._is_create_tab_active():
            self._create_preview_dirty = True
            return
        self._destroy_canvas("create_canvas_widget")
        spell = self._gather_new_spell_dict()
        fig, ax = wiz.generate_signature_spell(
            spell,
            style={
                **self.style,
                "phonetic_glyph_model": self.phonetic_glyph_model,
                "phonetic_glyph_language": self.phonetic_glyph_language,
            },
        )
        try:
            self.update_idletasks()
            width = max(1, int(self.frm_create_canvas.winfo_width()))
            height = max(1, int(self.frm_create_canvas.winfo_height()))
            side = max(SIGNATURE_PREVIEW_MIN_SIZE, min(width, height))
            dpi = float(fig.get_dpi() or 100.0)
            fig.set_size_inches(side / dpi, side / dpi, forward=True)
        except Exception:
            pass
        self.create_canvas_widget = FigureCanvasTkAgg(fig, master=self.frm_create_canvas)
        self.create_canvas_widget.draw()
        self.create_canvas_widget.get_tk_widget().pack(fill="both", expand=True)
        try:
            plt.close(fig)
        except Exception:
            pass

    def _on_create_field_change(self):
        self._schedule_render_create_preview(delay_ms=CREATE_PREVIEW_DELAY_MS)

    def _validate_unique_name(self):
        name = (self.var_new_name.get() or "").strip()
        if not name:
            self.lbl_name_taken.config(text="")
            return
        if self.df_spells is None or self.df_spells.empty:
            self.lbl_name_taken.config(text="")
            return
        name_col = "spell_name" if "spell_name" in self.df_spells.columns else self.df_spells.columns[0]
        taken = self.df_spells[name_col].astype(str).str.strip().str.casefold().eq(name.casefold()).any()
        self.lbl_name_taken.config(text="(nom déjà utilisé)" if taken else "")

    def _check_duplicate_spell(self):
        """Compare tous les champs (sauf name/description) à la base existante."""
        if self.df_spells is None or self.df_spells.empty:
            messagebox.showinfo("Doublons", "Aucun CSV de sorts chargé.")
            return
        new = self._gather_new_spell_dict()
        compare_cols = [c for c in [
            "level","school","casting time","duration","range","area","attack",
            "ritual","concentration","vsm","verbal","somatic","material","Material*",
            "source","type","tag",
            *[f"type{i}" for i in range(1,12)],
            *[f"tag{i}" for i in range(2,5)],
        ] if c in self.df_spells.columns]
        df = self.df_spells.copy()
        def norm(s): return str(s if pd.notna(s) else "").strip()
        mask = pd.Series([True]*len(df))
        for c in compare_cols:
            left = df[c].map(norm) if c in df.columns else ""
            right = norm(new.get(c, ""))
            mask &= left.str.casefold().eq(right.casefold())
        matches = df[mask]
        if matches.empty:
            messagebox.showinfo("Doublons", "Aucun doublon trouvé (hors nom & description).")
        else:
            names_col = "spell_name" if "spell_name" in matches.columns else matches.columns[0]
            found = matches[names_col].astype(str).tolist()
            messagebox.showwarning("Doublons", "Doublon(s) potentiel(s) :\n- " + "\n- ".join(found))

    # =========================
    #  AUTO-GÉNÉRATION TYPES
    # =========================
    def _auto_generate_types(self):
        spell = self._gather_new_spell_dict()
        text_blob = " ".join([
            spell.get("spell_name",""), spell.get("_desc",""),
            spell.get("Material*",""), spell.get("source",""),
            spell.get("type",""), spell.get("tag","")
        ]).lower()

        # Types autorisés
        allowed = set(self._get_attr_values("type")) or {
            "acid","cold","fire","lightning","thunder","poison",
            "necrotic","radiant","psychic","force",
            "bludgeoning","slashing","piercing","earth"
        }
        EARTH_OK = "earth" in {t.lower() for t in allowed}

        rules_all = [
            ("acid",       r"\b(acid(ic)?|corrosion|corrode|dissolv(e|es|ed|ing)?|caustic|melt|etch)\b"),
            ("cold",       r"\b(cold|froid|frost|ice|icy|glacial|freez(e|ing)?|chill|frostbite|hail|snow|blizzard)\b"),
            ("fire",       r"\b(fire|flame|flaming|burn|ignite|ember|blaze|inferno|heat|sear|scorch|pyre|magma|lava)\b"),
            ("lightning",  r"\b(lightning|éclair|electric|electr(ic|ify|icity)|shock|volt|arc|storm|thunderbolt)\b"),
            ("thunder",    r"\b(thunder|sonic|boom|roar|rumble|peal|drum|resonance|echo|son|musique|sound|music|chant|song|sonor|sonore)\b"),
            ("poison",     r"\b(poison|toxic|venom|venomous|toxique|toxin|noxious|poisonous gas|fumes)\b"),
            ("necrotic",   r"\b(necrotic|n[eé]cro|wither|decay|rot|blight|drain (?:life|vigor)|life drain|shadow|tenebr|obscur|darkness|grave|curse|hex|bane|undead|zombie|vampire|ghoul|animate dead)\b"),
            ("radiant",    r"\b(radiant|holy|sacred|sacr[ée]|divine|lumi[eè]re|light|sun(light)?|daylight|gleam|halo|dawn|sunbeam|sunburst|celestial|star|moonlight|angel|archangel|bless|sacred flame|hallow)\b"),
            ("psychic",    r"\b(psychic|mental|mind|telepath(y|ic)?|insan|phantasm(al)?|nightmare|dream|confusion|insanity|feeblemind|charm|charmed|charme|charmer|dominate|domination|fear|frighten(ed|ing)?)\b"),
            ("force",      r"\b(force(?!\s*of nature)|pure energy|telekinetic|repulse|impact|magic missile|eldritch blast|force cage|bigby'?s hand|wall of force)\b"),
            ("bludgeoning",r"\b(bludgeon(ing)?|club|mace|hammer|slam|impact|crush|forceful blow|maul)\b"),
            ("slashing",   r"\b(slash(ing)?|cut|slice|cleave|sword|axe|scimitar|gash|blade)\b"),
            ("piercing",   r"\b(pierce|stab|spear|arrow|bolt|jab|spike|needle|quill|dagger)\b"),
            ("fire",     r"(flame blade|flame strike)"),
            ("slashing", r"(flame blade|shadow blade)"),
            ("cold",     r"(ice knife|cone of cold|frostbite)"),
            ("piercing", r"(ice knife)"),
            ("radiant",  r"(moonbeam|sunbeam|sunburst)"),
            ("earth",     r"(?:\b|_)(?:beast|animal|plant|plante|tree|arbre|root|racine|vine|vigne|thorn|ronce|bark|e?corce|forest|for[eê]t|jungle|wood|bois|branch|branche|leaf|feuille|moss|mousse|nature|natural|terre|earth|soil|sol|stone|pierre|rock|roche|boulder|caillou|gravel|gravier|clay|argile|sand|sable|dust|poussi[eè]re|mud|boue|loam|quak|tremor|tremblement|fissure|faille|burrow|terrier|entangle|spike growth|wall of stone|earthbind|move earth|stone shape|meld into stone|bones of the earth|terrain|ground)(?:\b|_)"),
        ]
        rules = [(t, re.compile(pat, re.IGNORECASE)) for (t, pat) in rules_all]
        RE_WATER = re.compile(r"(wall of water|water|wave|tidal|tsunami|geyser|torrent|flood|deluge|spray|mist|steam|rain|rainfall|downpour|aquatic)", re.IGNORECASE)
        RE_WIND  = re.compile(r"\b(wind|gust|gale|air|breeze|cyclone|hurricane)\b", re.IGNORECASE)
        RE_METAL_WEAPON = re.compile(r"\b(steel|iron|sword|axe|blade|scythe)\b", re.IGNORECASE)

        def split_types_field(s: str) -> list[str]:
            s = str(s or "").strip()
            if not s:
                return []
            parts = re.split(r"\s*(?:/|,|\+|&| and | et )\s*", s, flags=re.IGNORECASE)
            out = []
            for p in parts:
                p = re.sub(r"\b(damage|dmg|type|de|des|du)\b","", p.strip(), flags=re.IGNORECASE).strip().lower()
                if p and p not in out:
                    out.append(p)
            return out

        allowed_lower = {t.lower() for t in allowed}
        base_types = [t for t in split_types_field(spell.get("type","")) if t in allowed_lower]

        blob = text_blob

        found = []
        for t, rgx in rules:
            if rgx.search(blob):
                if t == "earth" and not EARTH_OK:
                    if "bludgeoning" not in found:
                        found.append("bludgeoning")
                else:
                    found.append(t)

        if RE_WATER.search(blob) and "bludgeoning" not in found:
            found.append("bludgeoning")
        if RE_WIND.search(blob) and "piercing" not in found:
            found.append("piercing")

        school = (spell.get("school","") or "").strip().lower()
        is_divination = (school == "divination")
        is_detect = ("detect" in (spell.get("spell_name","") or "").lower())
        if (not is_divination) and (not is_detect) and RE_METAL_WEAPON.search(blob) and "slashing" not in found:
            found.append("slashing")

        priority = [
            "acid","cold","fire","lightning","thunder","poison",
            "necrotic","radiant","psychic","force",
            *(["earth"] if EARTH_OK else []),
            "bludgeoning","slashing","piercing",
        ]
        merged = []
        for t in base_types + [ft for ft in found if ft in allowed_lower]:
            if t not in merged:
                merged.append(t)
        ranked = [t for t in priority if t in merged] + [t for t in merged if t not in priority]

        out_type = ranked[0] if (not spell.get("type") and ranked) else (spell.get("type") or "")
        extras_source = [t for t in ranked if t != out_type.lower()]

        spell["type"] = out_type
        for i in range(1, 12):
            spell[f"type{i}"] = extras_source[i-1] if (i-1) < len(extras_source) else ""

        if out_type and out_type.lower() in [x.lower() for x in self.cb_new_type["values"]]:
            self.cb_new_type.set(out_type)

        self._schedule_render_create_preview(delay_ms=CREATE_PREVIEW_DELAY_MS)

    # =========================
    #   AUTO-GÉNÉRATION TAGS
    # =========================
    def _auto_generate_tags(self):
        spell = self._gather_new_spell_dict()
        text_blob = " ".join([
            spell.get("spell_name",""), spell.get("_desc",""),
            spell.get("Material*",""), spell.get("source",""),
            spell.get("type",""), spell.get("tag","")
        ]).lower()

        allowed = set(self._get_attr_values("tag"))
        allowed_lower = {x.lower() for x in allowed} if allowed else None

        DOMAIN_PRIORITY = [
            "war", "Love", "mensonge/fourberie", "justice", "connaissance",
            "nature", "tempête", "lumière", "ténèbres", "vie", "mort",
            "forge", "espace", "soin", "reality", "illusion", "rêve",
        ]
        prio = {d:i for i,d in enumerate(DOMAIN_PRIORITY)}

        DIRECT_MAP = [
            (r"\b(combat|damage|dég[aâ]t[s]?|attaque|offense)\b", "war"),
            (r"\b(charm|charme|command|hold person|hold\s+person|hold monster|hold\s+monster|dominate|domination)\b", "Love"),
            (r"\b(illusion|phantasm)\b", "mensonge/fourberie"),
            (r"\b(heal|healing|soin|cure|restoration)\b", "vie"),
            (r"\b(protect|protection|ward|barrier|shield)\b", "justice"),
            (r"\b(divination|detect|identify|knowledge|lore|vision|clairvoyance)\b", "connaissance"),
            (r"\b(nature|beast|animal|plant|plante|wood|forest|for[eê]t|web|entangle)\b", "nature"),
            (r"\b(storm|tempest|tempête|thunder|lightning|wind|gust)\b", "tempête"),
            (r"\b(light|lumi[eè]re|daylight|sunbeam|radiant)\b", "lumière"),
            (r"\b(dark|shadow|obscur|tenebr)\b", "ténèbres"),
            (r"\b(necromanc|undead|death|mort|wither|decay)\b", "mort"),
            (r"\b(forge|metal|iron|steel|anvil|hammer|fire|flame|forgefire)\b", "forge"),
            (r"\b(teleport|travel|voyage|plane shift|blink|dimension door|fly|banish|banishment|restrain|slow)\b", "espace"),
            (r"\b(polymorph|shapechange|alter self|transformation|metamorph)\b", "reality"),
        ]
        direct_rgx = [(re.compile(p, re.IGNORECASE), dom) for p, dom in DIRECT_MAP]

        DETECTION_RULES = [
            ("war",      r"\b(weapon|strike|smite|smash|sunder|barrage|volley|hail of thorns|scorching ray|fire bolt|magic missile)\b"),
            ("Love",     r"\b(charm|friends|enthrall|suggestion|geas|calm emotions|command|hold person|hold\s+person|hold monster|hold\s+monster|dominate|domination)\b"),
            ("mensonge/fourberie", r"\b(illusion|phantasm|disguise|invisibility|mirror image|mislead|major image)\b"),
            ("justice",  r"\b(shield|ward|protection|sanctuary|absorb elements|counterspell|globe of invulnerability)\b"),
            ("connaissance", r"\b(identify|detect|scry|clairvoy|augury|commune|legend lore|tongues|true seeing)\b"),
            ("nature",   r"\b(spike growth|entangle|web|barkskin|beast|goodberry|plant|thorn|insect|summon beast|conjure animals)\b"),
            ("tempête",  r"\b(thunder|lightning|gust|wind|storm|call lightning|chain lightning|shatter|thunderwave)\b"),
            ("lumière",  r"\b(light|daylight|sunbeam|sunburst|radiance|sacred flame|dawn)\b"),
            ("ténèbres", r"\b(darkness|shadow|shadow blade|umbral|gloom|black tentacles)\b"),
            ("vie",      r"\b(heal|healing|cure wounds|prayer of healing|aid|lesser restoration|greater restoration|revivify)\b"),
            ("mort",     r"\b(necromanc|animate dead|blight|finger of death|raise dead|spare the dying)\b"),
            ("forge",    r"\b(iron|steel|metal|heat metal|fabricate|stone shape|wall of stone|flame blade|flame strike)\b"),
            ("espace",   r"\b(teleport|misty step|dimension door|blink|plane shift|transport|fly|water walk|pass without trace|banish|banishment|restrain|slow)\b"),
            ("rêve",     r"\b(fear|cause fear|phantasmal killer|sleep|tasha|hideous laughter|dissonant whispers|scare|terror|nightmare|dream)\b"),
            ("reality",  r"\b(polymorph|shapechange|alter self|enlarge|reduce|gaseous form|meld into stone|true polymorph)\b"),
        ]
        detect_rgx = [(dom, re.compile(pat, re.IGNORECASE)) for dom, pat in DETECTION_RULES]

        def pick_primary_from_initial(tag_text: str) -> str|None:
            if not tag_text: return None
            parts = re.split(r"\s*(?:/|,|\+|&| and | et )\s*", str(tag_text))
            for p in parts:
                p = p.strip()
                if not p: continue
                for rgx, dom in direct_rgx:
                    if rgx.search(p):
                        return dom
                low = p.lower()
                if low in {"damage","dégât","dégâts","attack"}: return "war"
                if low in {"charm","charme"}: return "Love"
                if low in {"illusion"}: return "mensonge/fourberie"
                if low in {"heal","healing","soin"}: return "vie"
            return None

        school = (spell.get("school","") or "").strip().lower()
        SCHOOL_HINTS = {
            "abjuration":   "justice",
            "conjuration":  "espace",
            "divination":   "connaissance",
            "enchantment":  "Love",
            "evocation":    "war",
            "illusion":     "mensonge/fourberie",
            "necromancy":   "mort",
            "transmutation":"reality",
        }

        primary = pick_primary_from_initial(spell.get("tag",""))
        if not primary and school in SCHOOL_HINTS:
            primary = SCHOOL_HINTS[school]

        extras = []
        blob = text_blob
        for dom, rgx in detect_rgx:
            if rgx.search(blob):
                extras.append(dom)

        final = []
        if primary: final.append(primary)
        for d in extras:
            if d not in final:
                final.append(d)

        prio = {d:i for i,d in enumerate([
            "war", "Love", "mensonge/fourberie", "justice", "connaissance",
            "nature", "tempête", "lumière", "ténèbres", "vie", "mort",
            "forge", "espace", "soin", "reality", "illusion", "rêve",
        ])}
        final_sorted = sorted(final, key=lambda d: (prio.get(d, 999), d))
        primary = final_sorted[0] if final_sorted else ""
        extras = final_sorted[1:]

        if allowed_lower:
            primary = primary if primary.lower() in allowed_lower else ""
            extras = [d for d in extras if d.lower() in allowed_lower]

        spell["tag"] = primary
        for i in range(2, 5):
            spell[f"tag{i}"] = extras[i-2] if (i-2) < len(extras) else ""

        if primary and primary.lower() in [x.lower() for x in self.cb_new_tag["values"]]:
            self.cb_new_tag.set(primary)
        self._schedule_render_create_preview(delay_ms=CREATE_PREVIEW_DELAY_MS)


if __name__ == "__main__":
    app = SpellApp()
    app.mainloop()

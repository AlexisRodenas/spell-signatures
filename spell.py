# -*- coding: utf-8 -*-
"""
spell.py — Spell Signature V3 (éditeur templates)

Objectifs couverts:
- Preview à gauche (plus grande), éditeur à droite
- Scale UNIFORME (scale_x == scale_y)
- Preview == rendu final (pendant drag) => rerender throttlé (réutilise même Figure/Axes)
- PAN optionnel (quand PAN coché, on ne manipule pas les blocks)
- Sélection des blocks uniquement via la liste/arbre (pas via preview)
- Suppression du rendu "legacy" de signature quand on sélectionne un sort (plus de fond parasite)

Dépendances:
- signatures_wizard.py (patch pivot + scale_x/scale_y)
- signatures_wizard_base.py (ctx + safe_eval + etc.)
"""

from __future__ import annotations

import os
import json
import math
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import signatures_wizard as wiz
import signatures_wizard_base as base


SETTINGS_FILE = "settings.json"


# -----------------------
# Utils
# -----------------------
def _abs(p: str) -> str:
    if not p:
        return ""
    return os.path.abspath(os.path.expanduser(p))


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return float(default)


def _fmt(v: float) -> str:
    s = f"{v:.8f}"
    s = s.rstrip("0").rstrip(".")
    return s if s else "0"


def _has_shift(event) -> bool:
    k = getattr(event, "key", None)
    if isinstance(k, str) and "shift" in k.lower():
        return True
    # fallback Tk state
    try:
        ge = getattr(event, "guiEvent", None)
        if ge is not None:
            st = getattr(ge, "state", 0)
            # bit shift varie selon OS, c’est un fallback
            return bool(st & 0x0001) or bool(st & 0x0004)
    except Exception:
        pass
    return False


# -----------------------
# App
# -----------------------
class SpellApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Spell Signature V3 — Templates Editor")
        self.geometry("1550x900")

        # Data
        self.df_spells = pd.DataFrame()
        self._spell_row_ids: List[Any] = []
        self.current_spell: Dict[str, Any] = {}

        # Settings
        self.settings_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), SETTINGS_FILE)
        self.settings: Dict[str, Any] = self._load_settings()

        self.var_csv_path = tk.StringVar(value=self.settings.get("spells_csv", ""))
        self.var_csv_sep = tk.StringVar(value=self.settings.get("csv_sep", ";"))
        self.var_template_path = tk.StringVar(value=self.settings.get("template_path", ""))
        self.var_point_image = tk.StringVar(value=self.settings.get("point_image_path", ""))

        # style (utilisé par ctx)
        self.style = dict(self.settings.get("style", {}) or {})
        self.style.setdefault("r_points", 1.0)
        self.style.setdefault("r_tri", 1.35)
        self.style.setdefault("r_lines", 1.55)
        self.style.setdefault("r_outer", 1.75)

        # Template in memory
        self.template: Dict[str, Any] = {}
        self.template_selection: Dict[str, Optional[str]] = {"layer_id": None, "block_id": None}
        self._editor_selected_layer: Optional[str] = None
        self._editor_selected_block: Optional[str] = None

        # Preview state
        self.var_zoom_preview = tk.DoubleVar(value=float(self.settings.get("zoom_preview", 1.0)))
        self.var_preview_pan = tk.BooleanVar(value=bool(self.settings.get("preview_pan", False)))
        self.var_preview_fill = tk.BooleanVar(value=bool(self.settings.get("preview_fill", True)))
        self.var_preview_blank_base = tk.BooleanVar(value=bool(self.settings.get("preview_blank_base", True)))

        # Transform state
        self._pan_active = False
        self._pan_start = None  # (x0,y0,xlim,ylim)

        self._xfm_active = False
        self._xfm_kind: Optional[str] = None  # move|rotate|scale|pivot
        self._xfm_start_mouse: Optional[Tuple[float, float]] = None
        self._xfm_start_tr: Optional[Dict[str, float]] = None

        # Rerender throttling (preview exact)
        self._dragging = False
        self._rerender_job = None
        self._rerender_period_ms = 33  # ~30fps

        # Matplotlib preview objects (reused, no figure leak)
        self.prev_fig: Optional[Figure] = None
        self.prev_ax = None
        self.prev_canvas: Optional[FigureCanvasTkAgg] = None

        # Artist maps (for highlight + gizmo bbox)
        self._prev_by_layer: Dict[str, List[Any]] = {}
        self._prev_by_block: Dict[Tuple[str, str], List[Any]] = {}

        # Gizmo info
        self._gizmo_info: Optional[Dict[str, Any]] = None

        # Build UI
        self._build_ui()

        # Load CSV & template if present
        if self.var_csv_path.get().strip():
            self._reload_csv()
        if self.var_template_path.get().strip():
            self._load_template()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # -----------------------
    # Settings
    # -----------------------
    def _load_settings(self) -> Dict[str, Any]:
        if not os.path.exists(self.settings_path):
            return {}
        try:
            with open(self.settings_path, "r", encoding="utf-8") as f:
                return json.load(f) or {}
        except Exception:
            return {}

    def _save_settings(self):
        self.settings["spells_csv"] = self.var_csv_path.get().strip()
        self.settings["csv_sep"] = self.var_csv_sep.get().strip() or ";"
        self.settings["template_path"] = self.var_template_path.get().strip()
        self.settings["point_image_path"] = self.var_point_image.get().strip()
        self.settings["style"] = self.style
        self.settings["zoom_preview"] = float(self.var_zoom_preview.get())
        self.settings["preview_pan"] = bool(self.var_preview_pan.get())
        self.settings["preview_fill"] = bool(self.var_preview_fill.get())
        self.settings["preview_blank_base"] = bool(self.var_preview_blank_base.get())
        try:
            with open(self.settings_path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_close(self):
        self._save_settings()
        self.destroy()

    # -----------------------
    # UI
    # -----------------------
    def _build_ui(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)

        self.tab_templates = ttk.Frame(nb)
        self.tab_csv = ttk.Frame(nb)
        self.tab_spells = ttk.Frame(nb)

        nb.add(self.tab_templates, text="Templates (Layers)")
        nb.add(self.tab_spells, text="Sorts (liste)")
        nb.add(self.tab_csv, text="CSV / Paths")

        self._build_templates_tab()
        self._build_spells_tab()
        self._build_csv_tab()

    def _build_templates_tab(self):
        root = ttk.Frame(self.tab_templates, padding=8)
        root.pack(fill="both", expand=True)

        # top bar
        top = ttk.Frame(root)
        top.pack(fill="x")

        ttk.Label(top, text="Template:").pack(side="left")
        ttk.Entry(top, textvariable=self.var_template_path, width=90).pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(top, text="Parcourir", command=self._pick_template).pack(side="left")
        ttk.Button(top, text="Charger", command=self._load_template).pack(side="left", padx=6)
        ttk.Button(top, text="Sauver", command=self._save_template).pack(side="left")

        # split: preview LEFT / editor RIGHT
        main = ttk.Panedwindow(root, orient="horizontal")
        main.pack(fill="both", expand=True, pady=8)

        # LEFT preview
        left = ttk.Frame(main)
        main.add(left, weight=3)

        prev = ttk.LabelFrame(left, text="Preview (exact)")
        prev.pack(fill="both", expand=True)

        ctrl = ttk.Frame(prev)
        ctrl.pack(fill="x", padx=6, pady=4)

        ttk.Label(ctrl, text="Zoom").pack(side="left")
        ttk.Scale(ctrl, from_=0.25, to=6.0, orient="horizontal",
                  variable=self.var_zoom_preview,
                  command=lambda _v: self._apply_zoom_only()).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(ctrl, text="Reset", command=self._preview_reset).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(ctrl, text="PAN vue", variable=self.var_preview_pan).pack(side="left", padx=6)
        ttk.Checkbutton(ctrl, text="Remplir", variable=self.var_preview_fill, command=self._render_preview).pack(side="left", padx=6)
        ttk.Checkbutton(ctrl, text="Base blank", variable=self.var_preview_blank_base, command=self._render_preview).pack(side="left", padx=6)

        ttk.Label(prev, text="Sélection bloc via l'arbre. PAN=drag vue. Move=drag bloc. Rotate=poignée orange. Scale=coins (uniforme). Shift=snap 15°.").pack(anchor="w", padx=6)

        self.prev_frame = ttk.Frame(prev)
        self.prev_frame.pack(fill="both", expand=True)

        # RIGHT editor: tree + compact form
        right = ttk.Frame(main)
        main.add(right, weight=2)

        tree_box = ttk.LabelFrame(right, text="Layers / Blocks")
        tree_box.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(tree_box, show="tree", height=24)
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        bb = ttk.Frame(tree_box)
        bb.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Button(bb, text="Add layer", command=self._add_layer).pack(side="left")
        ttk.Button(bb, text="Add block", command=self._add_block).pack(side="left", padx=6)
        ttk.Button(bb, text="Dup block", command=self._dup_block).pack(side="left", padx=6)
        ttk.Button(bb, text="Delete", command=self._delete_selected).pack(side="left")

        form = ttk.LabelFrame(right, text="Bloc (compact)")
        form.pack(fill="x", pady=(8, 0))

        # form vars
        self.bv_id = tk.StringVar()
        self.bv_type = tk.StringVar(value="arc")
        self.bv_enabled = tk.BooleanVar(value=True)

        self.bv_x = tk.StringVar(value="0")
        self.bv_y = tk.StringVar(value="0")
        self.bv_rot = tk.StringVar(value="0")
        self.bv_scale = tk.StringVar(value="1")  # UNIFORM scale
        self.bv_px = tk.StringVar(value="0")
        self.bv_py = tk.StringVar(value="0")

        # geo
        self.bv_r = tk.StringVar(value="ctx.r_lines")
        self.bv_t1 = tk.StringVar(value="0")
        self.bv_t2 = tk.StringVar(value="1")
        self.bv_x2 = tk.StringVar(value="0.5")
        self.bv_y2 = tk.StringVar(value="0")
        self.bv_radius = tk.StringVar(value="0.1")
        self.bv_text = tk.StringVar(value="")

        # style
        self.bv_color = tk.StringVar(value="black")
        self.bv_lw = tk.StringVar(value="2")
        self.bv_z = tk.StringVar(value="50")
        self.bv_fs = tk.StringVar(value="10")

        nb = ttk.Notebook(form)
        nb.pack(fill="x", padx=6, pady=6)

        tab_tr = ttk.Frame(nb)
        tab_geo = ttk.Frame(nb)
        tab_st = ttk.Frame(nb)

        nb.add(tab_tr, text="Transform")
        nb.add(tab_geo, text="Geometry")
        nb.add(tab_st, text="Style")

        def row(parent, r, label, var, col=0, w=14):
            ttk.Label(parent, text=label).grid(row=r, column=col * 2, sticky="w", padx=(0, 6), pady=2)
            ttk.Entry(parent, textvariable=var, width=w).grid(row=r, column=col * 2 + 1, sticky="we", pady=2)

        for parent in (tab_tr, tab_geo, tab_st):
            parent.grid_columnconfigure(1, weight=1)
            parent.grid_columnconfigure(3, weight=1)

        row(tab_tr, 0, "id", self.bv_id, 0, 16)
        ttk.Label(tab_tr, text="type").grid(row=0, column=2, sticky="w", padx=(12, 6), pady=2)
        cb = ttk.Combobox(tab_tr, textvariable=self.bv_type, values=["arc", "line", "circle", "text"],
                          state="readonly", width=12)
        cb.grid(row=0, column=3, sticky="we", pady=2)
        cb.bind("<<ComboboxSelected>>", lambda _e: self._refresh_geo_fields())

        ttk.Checkbutton(tab_tr, text="enabled", variable=self.bv_enabled).grid(row=1, column=0, sticky="w", pady=2)
        row(tab_tr, 1, "scale (uniforme)", self.bv_scale, 1, 12)
        row(tab_tr, 2, "x", self.bv_x, 0, 12)
        row(tab_tr, 2, "y", self.bv_y, 1, 12)
        row(tab_tr, 3, "rotation (rad)", self.bv_rot, 0, 12)
        row(tab_tr, 3, "pivot_x", self.bv_px, 1, 12)
        row(tab_tr, 4, "pivot_y", self.bv_py, 0, 12)

        # geo frames
        self.geo_arc = ttk.Frame(tab_geo)
        self.geo_line = ttk.Frame(tab_geo)
        self.geo_circle = ttk.Frame(tab_geo)
        self.geo_text = ttk.Frame(tab_geo)
        for f in (self.geo_arc, self.geo_line, self.geo_circle, self.geo_text):
            f.grid(row=0, column=0, sticky="we")

        ttk.Label(self.geo_arc, text="r").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_arc, textvariable=self.bv_r, width=16).grid(row=0, column=1, sticky="we", pady=2)
        ttk.Label(self.geo_arc, text="theta1").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_arc, textvariable=self.bv_t1, width=16).grid(row=1, column=1, sticky="we", pady=2)
        ttk.Label(self.geo_arc, text="theta2").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_arc, textvariable=self.bv_t2, width=16).grid(row=2, column=1, sticky="we", pady=2)

        ttk.Label(self.geo_line, text="x2").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_line, textvariable=self.bv_x2, width=16).grid(row=0, column=1, sticky="we", pady=2)
        ttk.Label(self.geo_line, text="y2").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_line, textvariable=self.bv_y2, width=16).grid(row=1, column=1, sticky="we", pady=2)

        ttk.Label(self.geo_circle, text="radius").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_circle, textvariable=self.bv_radius, width=16).grid(row=0, column=1, sticky="we", pady=2)

        ttk.Label(self.geo_text, text="text").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(self.geo_text, textvariable=self.bv_text, width=26).grid(row=0, column=1, sticky="we", pady=2)

        def strow(r, lab, var, col=0, w=14):
            ttk.Label(tab_st, text=lab).grid(row=r, column=col * 2, sticky="w", padx=(0, 6), pady=2)
            ttk.Entry(tab_st, textvariable=var, width=w).grid(row=r, column=col * 2 + 1, sticky="we", pady=2)

        strow(0, "color", self.bv_color, 0, 16)
        strow(0, "linewidth", self.bv_lw, 1, 8)
        strow(1, "zorder", self.bv_z, 0, 8)
        strow(1, "fontsize", self.bv_fs, 1, 8)

        ttk.Button(form, text="Appliquer", command=self._apply_form_to_block).pack(anchor="w", padx=6, pady=(0, 6))

        self._refresh_geo_fields()

        # init preview canvas
        self._init_preview_canvas()

    def _build_spells_tab(self):
        root = ttk.Frame(self.tab_spells, padding=8)
        root.pack(fill="both", expand=True)

        left = ttk.Frame(root)
        left.pack(side="left", fill="y")

        ttk.Label(left, text="Sorts (sélection = valeurs pour template)").pack(anchor="w")
        self.spell_list = tk.Listbox(left, width=44, height=36)
        self.spell_list.pack(fill="y", expand=True)
        self.spell_list.bind("<<ListboxSelect>>", self._on_spell_select)

        right = ttk.Frame(root)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))

        ttk.Label(right, text="Détails (pas de rendu signature automatique ici)").pack(anchor="w")
        self.spell_details = tk.Text(right, height=40)
        self.spell_details.pack(fill="both", expand=True)

    def _build_csv_tab(self):
        root = ttk.Frame(self.tab_csv, padding=10)
        root.pack(fill="both", expand=True)

        f1 = ttk.LabelFrame(root, text="CSV Spells")
        f1.pack(fill="x", pady=6)

        r = ttk.Frame(f1)
        r.pack(fill="x", padx=6, pady=6)
        ttk.Label(r, text="Path").pack(side="left")
        ttk.Entry(r, textvariable=self.var_csv_path, width=90).pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(r, text="Parcourir", command=self._pick_csv).pack(side="left")

        r2 = ttk.Frame(f1)
        r2.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(r2, text="Separator").pack(side="left")
        ttk.Entry(r2, textvariable=self.var_csv_sep, width=6).pack(side="left", padx=6)
        ttk.Button(r2, text="Recharger", command=self._reload_csv).pack(side="left", padx=6)

        f2 = ttk.LabelFrame(root, text="Assets")
        f2.pack(fill="x", pady=6)

        r3 = ttk.Frame(f2)
        r3.pack(fill="x", padx=6, pady=6)
        ttk.Label(r3, text="Point image (optionnel)").pack(side="left")
        ttk.Entry(r3, textvariable=self.var_point_image, width=85).pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(r3, text="Parcourir", command=self._pick_point_image).pack(side="left")

        ttk.Button(root, text="Sauver settings", command=self._save_settings).pack(anchor="w", pady=10)

    # -----------------------
    # Preview canvas init
    # -----------------------
    def _init_preview_canvas(self):
        if self.prev_canvas is not None:
            return

        self.prev_fig = Figure(figsize=(7.2, 7.2), dpi=100)
        self.prev_ax = self.prev_fig.add_subplot(111)
        self.prev_ax.axis("off")

        self.prev_canvas = FigureCanvasTkAgg(self.prev_fig, master=self.prev_frame)
        w = self.prev_canvas.get_tk_widget()
        w.pack(fill="both", expand=True)

        self.prev_canvas.mpl_connect("button_press_event", self._on_prev_press)
        self.prev_canvas.mpl_connect("button_release_event", self._on_prev_release)
        self.prev_canvas.mpl_connect("motion_notify_event", self._on_prev_motion)
        self.prev_canvas.mpl_connect("scroll_event", self._on_prev_scroll)

    # -----------------------
    # CSV / Spells
    # -----------------------
    def _reload_csv(self):
        path = self.var_csv_path.get().strip()
        if not path:
            self.df_spells = pd.DataFrame()
            self._refresh_spell_list()
            return

        sep = self.var_csv_sep.get().strip() or ";"
        path = _abs(path)

        try:
            self.df_spells = pd.read_csv(path, sep=sep, engine="python", encoding="utf-8-sig")
        except Exception:
            try:
                self.df_spells = pd.read_csv(path, sep=sep, engine="python", encoding="utf-8")
            except Exception as e:
                messagebox.showerror("CSV", f"Impossible de charger:\n{path}\n\n{e}")
                self.df_spells = pd.DataFrame()

        self._refresh_spell_list()
        self._save_settings()

    def _refresh_spell_list(self):
        self.spell_list.delete(0, tk.END)
        self._spell_row_ids = []
        self.current_spell = {}

        if self.df_spells is None or self.df_spells.empty:
            self.spell_list.insert(tk.END, "(Aucun CSV)")
            return

        name_col = None
        for cand in ["name", "spell_name", "Name", "nom", "Nom"]:
            if cand in self.df_spells.columns:
                name_col = cand
                break
        if name_col is None:
            name_col = self.df_spells.columns[0]

        for df_idx, row in self.df_spells.iterrows():
            label = str(row.get(name_col, "")).strip() or f"(sans nom) [{df_idx}]"
            self.spell_list.insert(tk.END, label)
            self._spell_row_ids.append(df_idx)

    def _on_spell_select(self, _event=None):
        sel = self.spell_list.curselection()
        if not sel:
            return
        i = int(sel[0])
        if i >= len(self._spell_row_ids):
            return
        df_idx = self._spell_row_ids[i]
        row = self.df_spells.loc[df_idx]
        self.current_spell = row.to_dict()

        self.spell_details.delete("1.0", tk.END)
        for k, v in self.current_spell.items():
            self.spell_details.insert(tk.END, f"{k}: {v}\n")

        # IMPORTANT: pas de rendu signature legacy ici, seulement update preview template
        self._render_preview()

    # -----------------------
    # Template load/save
    # -----------------------
    def _load_template(self):
        p = self.var_template_path.get().strip()
        if not p:
            messagebox.showinfo("Template", "Choisis un template.json")
            return
        p = _abs(p)
        if not os.path.exists(p):
            messagebox.showerror("Template", f"Introuvable:\n{p}")
            return
        try:
            with open(p, "r", encoding="utf-8") as f:
                self.template = json.load(f) or {}
        except Exception as e:
            messagebox.showerror("Template", f"Erreur JSON:\n{e}")
            self.template = {}
            return

        self._rebuild_tree()
        self._render_preview()
        self._save_settings()

    def _save_template(self):
        p = self.var_template_path.get().strip()
        if not p:
            messagebox.showinfo("Template", "Choisis un template.json")
            return
        p = _abs(p)
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(self.template, f, ensure_ascii=False, indent=2)
        except Exception as e:
            messagebox.showerror("Template", f"Erreur sauvegarde:\n{e}")
            return
        messagebox.showinfo("Template", "Sauvegardé.")
        self._save_settings()

    # -----------------------
    # Tree / selection
    # -----------------------
    def _rebuild_tree(self):
        self.tree.delete(*self.tree.get_children())
        layers = (self.template or {}).get("layers", []) or []
        for layer in layers:
            lid = layer.get("id", "layer")
            node = self.tree.insert("", "end", iid=f"L::{lid}", text=f"{lid}  [{layer.get('bind_attr','')}]")
            for block in (layer.get("blocks", []) or []):
                bid = block.get("id", "block")
                self.tree.insert(node, "end", iid=f"B::{lid}::{bid}", text=f"  └ {bid} ({block.get('type','')})")
            self.tree.item(node, open=True)

    def _find_layer(self, lid: str) -> Optional[dict]:
        for layer in (self.template or {}).get("layers", []) or []:
            if layer.get("id") == lid:
                return layer
        return None

    def _find_block(self, lid: str, bid: str) -> Optional[dict]:
        layer = self._find_layer(lid)
        if not layer:
            return None
        for b in (layer.get("blocks", []) or []):
            if b.get("id") == bid:
                return b
        return None

    def _ensure_transform(self, b: dict) -> dict:
        tr = b.get("transform") or {}
        # compat older
        if "scale_x" not in tr and "scale_y" not in tr:
            s = tr.get("scale", 1)
            tr["scale_x"] = s
            tr["scale_y"] = s
        if "pivot_x" not in tr:
            tr["pivot_x"] = tr.get("x", 0)
        if "pivot_y" not in tr:
            tr["pivot_y"] = tr.get("y", 0)
        b["transform"] = tr
        return tr

    def _on_tree_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        self.template_selection = {"layer_id": None, "block_id": None}
        self._editor_selected_layer = None
        self._editor_selected_block = None

        if iid.startswith("L::"):
            lid = iid.split("::", 1)[1]
            self.template_selection["layer_id"] = lid
            self._editor_selected_layer = lid

        elif iid.startswith("B::"):
            _, lid, bid = iid.split("::", 2)
            self.template_selection["layer_id"] = lid
            self.template_selection["block_id"] = bid
            self._editor_selected_layer = lid
            self._editor_selected_block = bid
            self._load_block_to_form(lid, bid)

        self._render_preview()

    def _load_block_to_form(self, lid: str, bid: str):
        b = self._find_block(lid, bid)
        if not b:
            return
        tr = self._ensure_transform(b)
        geo = b.get("geometry") or {}
        st = b.get("style") or {}

        self.bv_id.set(b.get("id", ""))
        self.bv_type.set(b.get("type", "arc"))
        self.bv_enabled.set(bool(b.get("enabled", True)))

        self.bv_x.set(str(tr.get("x", "0")))
        self.bv_y.set(str(tr.get("y", "0")))
        self.bv_rot.set(str(tr.get("rotation", "0")))

        sx = _safe_float(tr.get("scale_x", 1), 1.0)
        sy = _safe_float(tr.get("scale_y", 1), 1.0)
        s = (sx + sy) / 2.0
        self.bv_scale.set(str(s))

        self.bv_px.set(str(tr.get("pivot_x", tr.get("x", "0"))))
        self.bv_py.set(str(tr.get("pivot_y", tr.get("y", "0"))))

        self.bv_r.set(str(geo.get("r", "ctx.r_lines")))
        self.bv_t1.set(str(geo.get("theta1", "0")))
        self.bv_t2.set(str(geo.get("theta2", "1")))
        self.bv_x2.set(str(geo.get("x2", "0.5")))
        self.bv_y2.set(str(geo.get("y2", "0")))
        self.bv_radius.set(str(geo.get("radius", "0.1")))
        self.bv_text.set(str(geo.get("text", "")))

        self.bv_color.set(str(st.get("color", "black")))
        self.bv_lw.set(str(st.get("linewidth", "2")))
        self.bv_z.set(str(st.get("zorder", "50")))
        self.bv_fs.set(str(st.get("fontsize", "10")))

        self._refresh_geo_fields()

    def _apply_form_to_block(self):
        lid = self._editor_selected_layer
        bid = self._editor_selected_block
        if not (lid and bid):
            messagebox.showinfo("Bloc", "Sélectionne un bloc dans l'arbre.")
            return
        b = self._find_block(lid, bid)
        if not b:
            return

        new_id = self.bv_id.get().strip() or bid
        b["id"] = new_id
        b["type"] = self.bv_type.get()
        b["enabled"] = bool(self.bv_enabled.get())

        s = self.bv_scale.get().strip() or "1"
        # scale uniforme -> on force x=y
        b["transform"] = {
            "x": self.bv_x.get().strip() or "0",
            "y": self.bv_y.get().strip() or "0",
            "rotation": self.bv_rot.get().strip() or "0",
            "scale_x": s,
            "scale_y": s,
            "pivot_x": self.bv_px.get().strip() or (self.bv_x.get().strip() or "0"),
            "pivot_y": self.bv_py.get().strip() or (self.bv_y.get().strip() or "0"),
        }

        t = (b["type"] or "arc").lower()
        if t == "arc":
            b["geometry"] = {"r": self.bv_r.get().strip() or "ctx.r_lines",
                             "theta1": self.bv_t1.get().strip() or "0",
                             "theta2": self.bv_t2.get().strip() or "1"}
        elif t == "line":
            b["geometry"] = {"x2": self.bv_x2.get().strip() or "0.5",
                             "y2": self.bv_y2.get().strip() or "0"}
        elif t == "circle":
            b["geometry"] = {"radius": self.bv_radius.get().strip() or "0.1"}
        elif t == "text":
            b["geometry"] = {"text": self.bv_text.get()}

        b["style"] = {
            "color": self.bv_color.get().strip() or "black",
            "linewidth": _safe_float(self.bv_lw.get(), 2.0),
            "zorder": int(_safe_float(self.bv_z.get(), 50)),
            "fontsize": _safe_float(self.bv_fs.get(), 10.0),
        }

        self._rebuild_tree()
        # restore selection to new id
        try:
            self.tree.selection_set(f"B::{lid}::{new_id}")
        except Exception:
            pass
        self.template_selection["layer_id"] = lid
        self.template_selection["block_id"] = new_id
        self._editor_selected_block = new_id

        self._render_preview()

    def _refresh_geo_fields(self):
        t = (self.bv_type.get() or "arc").lower()
        for f in (self.geo_arc, self.geo_line, self.geo_circle, self.geo_text):
            f.grid_remove()
        if t == "arc":
            self.geo_arc.grid()
        elif t == "line":
            self.geo_line.grid()
        elif t == "circle":
            self.geo_circle.grid()
        elif t == "text":
            self.geo_text.grid()

    # -----------------------
    # Add / delete
    # -----------------------
    def _add_layer(self):
        self.template.setdefault("layers", [])
        n = len(self.template["layers"]) + 1
        lid = f"layer_{n}"
        self.template["layers"].append({
            "id": lid,
            "label": lid,
            "bind_attr": "",
            "enabled": True,
            "blocks": []
        })
        self._rebuild_tree()
        self._render_preview()

    def _add_block(self):
        sel = self.template_selection.get("layer_id")
        if not sel:
            messagebox.showinfo("Layer", "Sélectionne un layer.")
            return
        layer = self._find_layer(sel)
        if not layer:
            return
        layer.setdefault("blocks", [])
        n = len(layer["blocks"]) + 1
        bid = f"block_{n}"
        layer["blocks"].append({
            "id": bid,
            "type": "arc",
            "enabled": True,
            "transform": {"x": "0", "y": "0", "rotation": "0", "scale_x": "1", "scale_y": "1", "pivot_x": "0", "pivot_y": "0"},
            "geometry": {"r": "ctx.r_lines", "theta1": "0", "theta2": "1"},
            "style": {"color": "black", "linewidth": 2.0, "zorder": 50}
        })
        self._rebuild_tree()
        self._render_preview()

    def _dup_block(self):
        lid = self.template_selection.get("layer_id")
        bid = self.template_selection.get("block_id")
        if not (lid and bid):
            messagebox.showinfo("Duplicate", "Sélectionne un block.")
            return
        layer = self._find_layer(lid)
        b = self._find_block(lid, bid)
        if not (layer and b):
            return
        import copy
        bb = copy.deepcopy(b)
        bb["id"] = f"{bid}_copy"
        layer.setdefault("blocks", []).append(bb)
        self._rebuild_tree()
        self._render_preview()

    def _delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid.startswith("B::"):
            _, lid, bid = iid.split("::", 2)
            layer = self._find_layer(lid)
            if not layer:
                return
            layer["blocks"] = [b for b in (layer.get("blocks") or []) if b.get("id") != bid]
        elif iid.startswith("L::"):
            lid = iid.split("::", 1)[1]
            self.template["layers"] = [l for l in (self.template.get("layers") or []) if l.get("id") != lid]
        self.template_selection = {"layer_id": None, "block_id": None}
        self._editor_selected_layer = None
        self._editor_selected_block = None
        self._rebuild_tree()
        self._render_preview()

    # -----------------------
    # Preview rendering (EXACT)
    # -----------------------
    def _default_lim(self, zoom_value: float) -> float:
        r_outer = _safe_float(self.style.get("r_outer", 1.75), 1.75)
        base_lim = (r_outer + 0.9)
        zv = max(0.2, float(zoom_value))
        return base_lim / zv

    def _apply_zoom_only(self):
        # zoom slider: adjust limits without rerender full
        if self.prev_ax is None:
            return
        lim = self._default_lim(float(self.var_zoom_preview.get() or 1.0))
        self.prev_ax.set_xlim(-lim, lim)
        self.prev_ax.set_ylim(-lim, lim)
        self.prev_canvas.draw_idle()
        self._save_settings()

    def _preview_reset(self):
        self.var_zoom_preview.set(1.0)
        self._apply_zoom_only()

    def _render_preview(self):
        if self.prev_ax is None:
            return

        ax = self.prev_ax
        ax.clear()
        ax.axis("off")

        # base mode for speed (blank)
        tmpl = self.template or {}
        tmpl.setdefault("base", {})
        tmpl["base"]["mode"] = "blank" if bool(self.var_preview_blank_base.get()) else tmpl["base"].get("mode", "blank")

        # ctx FROM BASE (the function exists here, not in signatures_wizard.py)
        ctx = base._ctx_from_style(self.style, center=(0.0, 0.0))  # noqa: SLF001

        selection = {
            "layer_id": self.template_selection.get("layer_id"),
            "block_id": self.template_selection.get("block_id"),
        }

        # Render template layers using patched renderer (pivot + scale)
        by_layer, by_block = wiz.render_template_layers(
            ax=ax,
            ctx=ctx,
            template=tmpl,
            selection=selection,
            return_artist_maps=True,
            spell_row=self.current_spell,  # accepté via **kwargs (compat)
        )
        self._prev_by_layer = by_layer or {}
        self._prev_by_block = by_block or {}

        # margins / fill
        if bool(self.var_preview_fill.get()):
            ax.set_position([0, 0, 1, 1])
        else:
            ax.set_position([0.04, 0.04, 0.92, 0.92])

        # limits from zoom
        lim = self._default_lim(float(self.var_zoom_preview.get() or 1.0))
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)

        # compute gizmo bbox for selected block
        self._compute_gizmo_bbox()

        self.prev_canvas.draw_idle()
        self._save_settings()

    # -----------------------
    # Gizmo bbox (for hit-test)
    # -----------------------
    def _compute_gizmo_bbox(self):
        self._gizmo_info = None
        lid = self.template_selection.get("layer_id")
        bid = self.template_selection.get("block_id")
        if not (lid and bid):
            return
        arts = list(self._prev_by_block.get((lid, bid), []) or [])
        if not arts:
            return

        # Need renderer for extents
        self.prev_canvas.draw()
        renderer = self.prev_canvas.get_renderer()
        inv = self.prev_ax.transData.inverted()

        bbs = []
        for a in arts:
            try:
                bbs.append(a.get_window_extent(renderer=renderer))
            except Exception:
                pass
        if not bbs:
            return

        x0 = min(bb.x0 for bb in bbs); y0 = min(bb.y0 for bb in bbs)
        x1 = max(bb.x1 for bb in bbs); y1 = max(bb.y1 for bb in bbs)
        (xmin, ymin) = inv.transform((x0, y0))
        (xmax, ymax) = inv.transform((x1, y1))

        # handle radius relative to view
        vx = abs(self.prev_ax.get_xlim()[1] - self.prev_ax.get_xlim()[0])
        vy = abs(self.prev_ax.get_ylim()[1] - self.prev_ax.get_ylim()[0])
        h = 0.015 * max(vx, vy)

        # rotate handle position: above top middle
        rx = (xmin + xmax) / 2.0
        ry = ymax + 3.2 * h

        # corners
        corners = {
            "nw": (xmin, ymax),
            "ne": (xmax, ymax),
            "se": (xmax, ymin),
            "sw": (xmin, ymin),
        }

        # pivot from block transform
        tr = self._get_block_tr(lid, bid)
        px, py = tr["pivot_x"], tr["pivot_y"]

        self._gizmo_info = {
            "bbox": (float(xmin), float(ymin), float(xmax), float(ymax)),
            "h": float(h),
            "rotate": (float(rx), float(ry)),
            "corners": corners,
            "pivot": (float(px), float(py)),
        }

    def _hit_test(self, x: float, y: float) -> Optional[str]:
        info = self._gizmo_info
        if not info:
            return None

        xmin, ymin, xmax, ymax = info["bbox"]
        h = info["h"]

        px, py = info["pivot"]
        if (x - px) ** 2 + (y - py) ** 2 <= (1.6 * h) ** 2:
            return "pivot"

        rx, ry = info["rotate"]
        if (x - rx) ** 2 + (y - ry) ** 2 <= (1.6 * h) ** 2:
            return "rotate"

        for _, (cx, cy) in info["corners"].items():
            if abs(x - cx) <= 1.6 * h and abs(y - cy) <= 1.6 * h:
                return "scale"  # uniform scale

        if xmin <= x <= xmax and ymin <= y <= ymax:
            return "move"

        return None

    # -----------------------
    # Transform helpers
    # -----------------------
    def _get_block_tr(self, lid: str, bid: str) -> Dict[str, float]:
        b = self._find_block(lid, bid)
        if not b:
            return {"x": 0, "y": 0, "rotation": 0, "scale_x": 1, "scale_y": 1, "pivot_x": 0, "pivot_y": 0}
        tr = self._ensure_transform(b)
        sx = _safe_float(tr.get("scale_x", 1), 1.0)
        sy = _safe_float(tr.get("scale_y", 1), 1.0)
        s = (sx + sy) / 2.0
        return {
            "x": _safe_float(tr.get("x", 0), 0),
            "y": _safe_float(tr.get("y", 0), 0),
            "rotation": _safe_float(tr.get("rotation", 0), 0),
            "scale_x": s,
            "scale_y": s,
            "pivot_x": _safe_float(tr.get("pivot_x", tr.get("x", 0)), 0),
            "pivot_y": _safe_float(tr.get("pivot_y", tr.get("y", 0)), 0),
        }

    def _set_block_tr(self, lid: str, bid: str, tr_now: Dict[str, float]):
        b = self._find_block(lid, bid)
        if not b:
            return
        tr = self._ensure_transform(b)

        # force uniform
        s = float(tr_now.get("scale_x", tr_now.get("scale_y", tr.get("scale_x", 1))))
        tr["x"] = _fmt(float(tr_now.get("x", _safe_float(tr.get("x", 0), 0))))
        tr["y"] = _fmt(float(tr_now.get("y", _safe_float(tr.get("y", 0), 0))))
        tr["rotation"] = _fmt(float(tr_now.get("rotation", _safe_float(tr.get("rotation", 0), 0))))
        tr["scale_x"] = _fmt(s)
        tr["scale_y"] = _fmt(s)
        tr["pivot_x"] = _fmt(float(tr_now.get("pivot_x", _safe_float(tr.get("pivot_x", tr.get("x", 0)), 0))))
        tr["pivot_y"] = _fmt(float(tr_now.get("pivot_y", _safe_float(tr.get("pivot_y", tr.get("y", 0)), 0))))
        b["transform"] = tr

        # update form if this block selected
        if self._editor_selected_layer == lid and self._editor_selected_block == bid:
            self.bv_x.set(tr["x"])
            self.bv_y.set(tr["y"])
            self.bv_rot.set(tr["rotation"])
            self.bv_scale.set(tr["scale_x"])
            self.bv_px.set(tr["pivot_x"])
            self.bv_py.set(tr["pivot_y"])

    # -----------------------
    # Preview mouse events
    # -----------------------
    def _on_prev_press(self, event):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        x, y = float(event.xdata), float(event.ydata)

        # PAN => only pan
        if bool(self.var_preview_pan.get()):
            self._pan_active = True
            self._pan_start = (x, y, self.prev_ax.get_xlim(), self.prev_ax.get_ylim())
            return

        lid = self.template_selection.get("layer_id")
        bid = self.template_selection.get("block_id")
        if not (lid and bid):
            return

        kind = self._hit_test(x, y)
        if not kind:
            return

        self._xfm_active = True
        self._xfm_kind = kind
        self._xfm_start_mouse = (x, y)
        self._xfm_start_tr = self._get_block_tr(lid, bid)

        self._dragging = True
        self._schedule_rerender()

    def _on_prev_motion(self, event):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        x, y = float(event.xdata), float(event.ydata)

        # PAN motion
        if self._pan_active and self._pan_start:
            x0, y0, xlim, ylim = self._pan_start
            dx = x - x0
            dy = y - y0
            self.prev_ax.set_xlim(xlim[0] - dx, xlim[1] - dx)
            self.prev_ax.set_ylim(ylim[0] - dy, ylim[1] - dy)
            self.prev_canvas.draw_idle()
            return

        if not (self._xfm_active and self._xfm_start_mouse and self._xfm_start_tr):
            return

        lid = self.template_selection.get("layer_id")
        bid = self.template_selection.get("block_id")
        if not (lid and bid):
            return

        tr0 = dict(self._xfm_start_tr)
        x0, y0 = self._xfm_start_mouse
        kind = self._xfm_kind

        px, py = tr0["pivot_x"], tr0["pivot_y"]
        tr1 = dict(tr0)

        if kind == "move":
            tr1["x"] = tr0["x"] + (x - x0)
            tr1["y"] = tr0["y"] + (y - y0)

        elif kind == "pivot":
            tr1["pivot_x"] = tr0["pivot_x"] + (x - x0)
            tr1["pivot_y"] = tr0["pivot_y"] + (y - y0)

        elif kind == "rotate":
            a0 = math.atan2(y0 - py, x0 - px)
            a1 = math.atan2(y - py, x - px)
            delta = a1 - a0
            if _has_shift(event):
                snap = math.radians(15)
                delta = round(delta / snap) * snap
            tr1["rotation"] = tr0["rotation"] + delta

        elif kind == "scale":
            # UNIFORM scale: ratio radial distance to pivot
            eps = 1e-6
            r0 = max(eps, math.hypot(x0 - px, y0 - py))
            r1 = max(eps, math.hypot(x - px, y - py))
            s = r1 / r0
            s0 = tr0["scale_x"]  # uniform
            tr1["scale_x"] = max(0.01, s0 * s)
            tr1["scale_y"] = tr1["scale_x"]

        self._set_block_tr(lid, bid, tr1)

        # preview exact will be updated by throttled rerender
        self._schedule_rerender()

    def _on_prev_release(self, _event):
        self._pan_active = False
        self._pan_start = None

        self._xfm_active = False
        self._xfm_kind = None
        self._xfm_start_mouse = None
        self._xfm_start_tr = None

        self._dragging = False
        if self._rerender_job is not None:
            try:
                self.after_cancel(self._rerender_job)
            except Exception:
                pass
            self._rerender_job = None

        # final rerender clean
        self._render_preview()

    def _schedule_rerender(self):
        if not self._dragging:
            return
        if self._rerender_job is not None:
            return
        self._rerender_job = self.after(self._rerender_period_ms, self._do_rerender_tick)

    def _do_rerender_tick(self):
        self._rerender_job = None
        if not self._dragging:
            return
        self._render_preview()
        self._schedule_rerender()

    def _on_prev_scroll(self, event):
        if self.prev_ax is None or event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        basez = float(self.var_zoom_preview.get() or 1.0)
        step = 1.10
        newz = min(6.0, basez * step) if event.button == "up" else max(0.25, basez / step)
        self.var_zoom_preview.set(newz)

        # zoom around cursor
        ax = self.prev_ax
        x0, y0 = float(event.xdata), float(event.ydata)
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        f = basez / newz
        ax.set_xlim(x0 + (xlim[0] - x0) * f, x0 + (xlim[1] - x0) * f)
        ax.set_ylim(y0 + (ylim[0] - y0) * f, y0 + (ylim[1] - y0) * f)
        self.prev_canvas.draw_idle()
        self._save_settings()

    # -----------------------
    # Pickers
    # -----------------------
    def _pick_csv(self):
        p = filedialog.askopenfilename(title="Choisir CSV", filetypes=[("CSV", "*.csv"), ("Tous", "*.*")])
        if p:
            self.var_csv_path.set(p)

    def _pick_point_image(self):
        p = filedialog.askopenfilename(title="Choisir image", filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.webp"), ("Tous", "*.*")])
        if p:
            self.var_point_image.set(p)

    def _pick_template(self):
        p = filedialog.askopenfilename(title="Choisir template.json", filetypes=[("JSON", "*.json"), ("Tous", "*.*")])
        if p:
            self.var_template_path.set(p)


if __name__ == "__main__":
    app = SpellApp()
    app.mainloop()

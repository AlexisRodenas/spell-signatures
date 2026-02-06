# -*- coding: utf-8 -*-
import os
import re
import json
import csv
import logging
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import matplotlib.pyplot as plt

import signatures_wizard_V5 as wiz

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

SETTINGS_FILENAME = "settings.json"

def _settings_path():
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base = os.getcwd()
    return os.path.join(base, SETTINGS_FILENAME)


class SpellApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Signature Spells - Wizard V5")
        self.geometry("1400x900")

        self.current_spell = None
        self.canvas_widget = None
        self.toolbar = None

        # images
        self.point_image_path = None

        # style (inclut facteur police tags)
        self.style = {
            "point_radius": wiz.POINT_RADIUS,
            "triangle_radius": wiz.TRIANGLE_RADIUS,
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
        }
        # Police runique par défaut si dispo
        try:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        except Exception:
            base_dir = os.getcwd()
        default_runic = os.path.join(base_dir, "Ressource", "NotoSansRunic-Regular.ttf")
        if "tag_font_path" not in self.style or not os.path.exists(self.style.get("tag_font_path", "")):
            if os.path.exists(default_runic):
                self.style["tag_font_path"] = default_runic
                logging.info(f"Using runic font: {self.style['tag_font_path']}")
            else:
                logging.warning("Noto Sans Runic not found. Install it or put it at: %s", default_runic)

        self.path_spells_csv = wiz.spells_csv
        self.path_attrs_csv  = wiz.attributes_csv

        self._load_settings_safely()

        self.df_spells = self._load_csv_safe(self.path_spells_csv)
        self.df_attrs  = self._load_csv_safe(self.path_attrs_csv)

        # Notebook
        self.nb = ttk.Notebook(self); self.nb.pack(fill="both", expand=True)
        self.tab_main = ttk.Frame(self.nb); self.nb.add(self.tab_main, text="Signature")
        self.tab_params = ttk.Frame(self.nb); self.nb.add(self.tab_params, text="Paramètres")
        self.tab_params_adv = ttk.Frame(self.nb); self.nb.add(self.tab_params_adv, text="Paramètres avancés")
        self.tab_create = ttk.Frame(self.nb); self.nb.add(self.tab_create, text="Créer un sort")

        self._build_main_tab()
        self._build_params_tab()
        self._build_params_adv_tab()
        self._build_create_tab()   # <— NOUVEL ONGLET

        self._refresh_spell_list()
        self._populate_tree(self.tree_spells, self.df_spells)
        self._populate_tree(self.tree_attrs, self.df_attrs)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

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
            })
        logging.info(f"Settings chargés depuis {path}")

    def _save_settings_safely(self):
        data = {
            "spells_csv": self.path_spells_csv,
            "attributes_csv": self.path_attrs_csv,
            "point_image_path": self.point_image_path,
            "style": self.style,
        }
        path = _settings_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logging.info(f"Settings sauvegardés dans {path}")
        except Exception as e:
            logging.warning(f"Impossible d'écrire {path}: {e}")

    def _on_close(self):
        self._save_settings_safely()
        self.destroy()

    # -------------------- UI: onglet Signature --------------------
    def _build_main_tab(self):
        left = ttk.Frame(self.tab_main, padding=6); left.pack(side="left", fill="y")
        center = ttk.Frame(self.tab_main, padding=6); center.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(self.tab_main, padding=6); right.pack(side="right", fill="y")

        ttk.Label(left, text="Spells (depuis CSV)").pack(anchor="w")
        self.spell_list = tk.Listbox(left, height=30, width=36)
        self.spell_list.pack(fill="y", expand=True)
        self.spell_list.bind("<<ListboxSelect>>", self.on_spell_select)

        self.fig_canvas_frame = ttk.Frame(center)
        self.fig_canvas_frame.pack(fill="both", expand=True)

        self.details = tk.Text(center, height=8)
        self.details.pack(fill="x")

        # ---- Réglages Signature ----
        ttk.Label(right, text="Réglages Signature", font=("Segoe UI", 10, "bold")).pack(anchor="w")

        def add_scale(parent, label, var, from_, to_, step, fmt="{:.2f}"):
            row = ttk.Frame(parent); row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=28).pack(side="left")
            s = ttk.Scale(row, from_=from_, to=to_, orient="horizontal",
                          command=lambda e: (self._style_changed(),),
                          variable=var)
            s.pack(side="left", fill="x", expand=True, padx=6)
            val_lbl = ttk.Label(row, width=8); val_lbl.pack(side="left")
            def update_label(*_):
                try: val_lbl.config(text=fmt.format(var.get()))
                except Exception: pass
            var.trace_add("write", lambda *args: update_label())
            update_label()
            return s

        def add_check(parent, label, var_bool, callback=None):
            row = ttk.Frame(parent); row.pack(fill="x", pady=4)
            cb = ttk.Checkbutton(row, text=label, variable=var_bool,
                                 command=(callback if callback else self._style_changed))
            cb.pack(anchor="w"); return cb

        self.var_point_radius   = tk.DoubleVar(value=self.style["point_radius"])
        self.var_tri_radius     = tk.DoubleVar(value=self.style["triangle_radius"])
        self.var_tri_angle_deg  = tk.DoubleVar(value=self.style["triangle_angle_offset_deg"])
        self.var_lines_as_arcs  = tk.BooleanVar(value=self.style["lines_are_arcs"])
        self.var_circles_lw     = tk.DoubleVar(value=self.style["circles_linewidth"])
        self.var_auto_tri_outer = tk.BooleanVar(value=self.style["auto_adjust_triangles"])
        self.var_auto_tri_base  = tk.BooleanVar(value=self.style["auto_tri_touch_base"])
        self.var_auto_circles   = tk.BooleanVar(value=self.style["auto_adjust_circles"])
        self.var_all_black      = tk.BooleanVar(value=self.style["force_all_black"])

        self.var_diam_points = tk.DoubleVar(value=self.style["diam_points"] or 0.0)
        self.var_diam_tri    = tk.DoubleVar(value=self.style["diam_tri_base"] or 0.0)
        self.var_diam_outer  = tk.DoubleVar(value=self.style["diam_outer"] or 0.0)
        self.var_diam_lines  = tk.DoubleVar(value=self.style["diam_lines"] or 0.0)

        add_scale(right, "Taille des points", self.var_point_radius, 0.05, 0.35, 0.01)
        add_scale(right, "Taille des triangles", self.var_tri_radius, 0.05, 0.40, 0.01)
        add_scale(right, "Offset angle triangles (°)", self.var_tri_angle_deg, -45.0, 45.0, 0.5, fmt="{:.1f}")
        add_check(right, "Traits en arcs (sinon segments)", self.var_lines_as_arcs)
        add_check(right, "Ajustement auto triangles (sommet touche cercle extérieur)",
                  self.var_auto_tri_outer, self._style_changed)
        add_check(right, "Auto-ajuster triangles (côté touche cercle base)",
                  self.var_auto_tri_base, self._style_changed)

        ttk.Separator(right, orient="horizontal").pack(fill="x", pady=8)
        add_scale(right, "Diamètre cercle points (non dessiné)", self.var_diam_points, 0.5, 5.0, 0.01)
        add_scale(right, "Diamètre cercle base triangles", self.var_diam_tri, 0.5, 6.0, 0.01)
        add_scale(right, "Diamètre cercle extérieur", self.var_diam_outer, 0.6, 7.0, 0.01)
        add_scale(right, "Diamètre cercle traits (visible noir)", self.var_diam_lines, 0.4, 6.5, 0.01)
        ttk.Separator(right, orient="horizontal").pack(fill="x", pady=8)
        add_scale(right, "Épaisseur cercles visibles", self.var_circles_lw, 0.5, 3.0, 0.1)

        ttk.Separator(right, orient="horizontal").pack(fill="x", pady=8)
        self.var_tag_font_scale = tk.DoubleVar(value=self.style.get("tag_font_scale", 1.0))
        add_scale(right, "Taille texte (tags) ×", self.var_tag_font_scale, 0.5, 3.0, 0.05, fmt="{:.2f}×")

        add_check(right, "Tout en noir (couleurs attributs ⇒ noir)", self.var_all_black)

        btns = ttk.Frame(right); btns.pack(fill="x", pady=8)
        ttk.Button(btns, text="Sauvegarder réglages", command=self._save_settings_safely).pack(fill="x", pady=2)
        ttk.Button(btns, text="Reset par défaut", command=self._reset_style).pack(fill="x", pady=2)
        ttk.Button(btns, text="Auto-ajuster cercles (points tangents) ON/OFF",
                   command=self._toggle_auto_circles).pack(fill="x", pady=2)

    # -------------------- UI: onglet Paramètres --------------------
    def _build_params_tab(self):
        frm = ttk.Frame(self.tab_params, padding=8); frm.pack(fill="both", expand=True)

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

    def _refresh_spell_list(self):
        self.spell_list.delete(0, tk.END)
        if self.df_spells is None or self.df_spells.empty: 
            return
        name_col = self._name_col()
        for i, row in self.df_spells.iterrows():
            self.spell_list.insert(tk.END, str(row.get(name_col, f"row{i}")))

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
        self._render_signature(self.current_spell)

        self.details.delete("1.0", tk.END)
        for k, v in self.current_spell.items():
            self.details.insert(tk.END, f"{k}: {v}\n")

    def _render_signature(self, spell):
        if self.canvas_widget:
            try: 
                self.canvas_widget.get_tk_widget().destroy()
            except Exception: 
                pass
            self.canvas_widget = None
        if self.toolbar:
            try: 
                self.toolbar.destroy()
            except Exception: 
                pass
            self.toolbar = None

        out = wiz.generate_signature_spell(
            spell,
            color_mode="color",
            point_image_path=self.point_image_path,
            style=self.style
        )
        fig = out[0] if isinstance(out, tuple) else out

        self.canvas_widget = FigureCanvasTkAgg(fig, master=self.fig_canvas_frame)
        self.canvas_widget.draw()
        self.canvas_widget.get_tk_widget().pack(fill="both", expand=True)

        self.toolbar = NavigationToolbar2Tk(self.canvas_widget, self.fig_canvas_frame)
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

        self.canvas_widget.mpl_connect('scroll_event', _on_scroll)
        try: 
            plt.close(fig)
        except Exception: 
            pass

    # -------------------- Réglages --------------------
    def _style_changed(self, *args):
        def val_or_none(v):
            try:
                x = float(v)
                return None if x == 0.0 else x
            except Exception:
                return None

        self.style.update({
            "point_radius": self.var_point_radius.get(),
            "triangle_radius": self.var_tri_radius.get(),
            "triangle_angle_offset_deg": self.var_tri_angle_deg.get(),
            "lines_are_arcs": self.var_lines_as_arcs.get(),
            "circles_linewidth": self.var_circles_lw.get(),
            "diam_points": val_or_none(self.var_diam_points.get()),
            "diam_tri_base": val_or_none(self.var_diam_tri.get()),
            "diam_outer": val_or_none(self.var_diam_outer.get()),
            "diam_lines": val_or_none(self.var_diam_lines.get()),
            "auto_adjust_triangles": self.var_auto_tri_outer.get(),
            "auto_tri_touch_base": self.var_auto_tri_base.get(),
            "auto_adjust_circles": self.var_auto_circles.get(),
            "force_all_black": self.var_all_black.get(),
            "tag_font_scale": float(self.var_tag_font_scale.get()),
        })
        self._save_settings_safely()
        if self.current_spell:
            self._render_signature(self.current_spell)

    def _toggle_auto_circles(self):
        self.var_auto_circles.set(not self.var_auto_circles.get())
        self._style_changed()

    def _reset_style(self):
        self.var_point_radius.set(wiz.POINT_RADIUS)
        self.var_tri_radius.set(wiz.TRIANGLE_RADIUS)
        self.var_tri_angle_deg.set(0.0)
        self.var_lines_as_arcs.set(True)
        self.var_circles_lw.set(1.5)
        self.var_auto_tri_outer.set(False)
        self.var_auto_tri_base.set(False)
        self.var_auto_circles.set(False)
        self.var_all_black.set(False)
        self.var_diam_points.set(0.0); self.var_diam_tri.set(0.0)
        self.var_diam_outer.set(0.0); self.var_diam_lines.set(0.0)
        self.var_tag_font_scale.set(1.0)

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
                self._render_signature(self.current_spell)

    def _pick_point_image(self):
        p = filedialog.askopenfilename(title="Image points principaux", filetypes=[("Images","*.png;*.jpg;*.jpeg;*.bmp")])
        if p:
            self.var_point_img.set(p)
            self.point_image_path = p
            self._save_settings_safely()
            if self.current_spell:
                self._render_signature(self.current_spell)

    def _make_treeview(self, parent, title="Aperçu"):
        box = ttk.LabelFrame(parent, text=title); box.pack(fill="both", expand=True, pady=6)
        tree = ttk.Treeview(box, columns=[], show="headings", height=8)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y"); hsb.pack(side="bottom", fill="x")
        return tree

    # -------------------- Onglet Paramètres avancés (placeholder) --------------------
    def _build_params_adv_tab(self):
        frm = ttk.Frame(self.tab_params_adv, padding=8); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Attributs (Nom + Bouton) :").pack(anchor="w")
        list_frame = ttk.Frame(frm); list_frame.pack(fill="both", expand=True, pady=6)
        canvas = tk.Canvas(list_frame, borderwidth=0)
        scroll_y = ttk.Scrollbar(list_frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll_y.set)
        canvas.pack(side="left", fill="both", expand=True); scroll_y.pack(side="right", fill="y")
        for attr in wiz.attributes_to_encode:
            row = ttk.Frame(inner); row.pack(fill="x", pady=4)
            ttk.Label(row, text=attr, width=20).pack(side="left")
            ttk.Button(row, text="Configurer", command=lambda a=attr: self._stub_configure_attr(a)).pack(side="left")

    def _stub_configure_attr(self, attr):
        messagebox.showinfo("À venir", f"Configuration avancée pour '{attr}' (à implémenter plus tard).")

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
        self._render_create_preview()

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
        for w in self.frm_create_canvas.winfo_children():
            w.destroy()
        spell = self._gather_new_spell_dict()
        fig, ax = wiz.generate_signature_spell(spell, style=self.style)
        canvas = FigureCanvasTkAgg(fig, master=self.frm_create_canvas)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        try:
            plt.close(fig)
        except Exception:
            pass

    def _on_create_field_change(self):
        self._render_create_preview()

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

        self._render_create_preview()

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
        self._render_create_preview()


if __name__ == "__main__":
    app = SpellApp()
    app.mainloop()

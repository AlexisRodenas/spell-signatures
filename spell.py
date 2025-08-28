# -*- coding: utf-8 -*-
import os
import logging
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import matplotlib.pyplot as plt

import signatures_wizard_V5 as wiz

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

class SpellApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Signature Spells - Wizard V5")
        self.geometry("1200x700")

        self.current_spell = None
        try:
            self.df_spells = pd.read_csv(wiz.spells_csv, sep=";", engine="python", encoding="utf-8-sig")
        except Exception:
            self.df_spells = pd.DataFrame()
        try:
            self.df_attrs  = pd.read_csv(wiz.attributes_csv, sep=";", engine="python", encoding="utf-8-sig")
        except Exception:
            self.df_attrs = pd.DataFrame()

        self.point_image_path = None

        self.nb = ttk.Notebook(self); self.nb.pack(fill="both", expand=True)
        self.tab_main = ttk.Frame(self.nb); self.nb.add(self.tab_main, text="Signature")
        self.tab_params = ttk.Frame(self.nb); self.nb.add(self.tab_params, text="Paramètres")
        self.tab_params_adv = ttk.Frame(self.nb); self.nb.add(self.tab_params_adv, text="Paramètres avancés")

        self._build_main_tab()
        self._build_params_tab()
        self._build_params_adv_tab()

        self._refresh_spell_list()
        self._populate_tree(self.tree_spells, self.df_spells)
        self._populate_tree(self.tree_attrs, self.df_attrs)

    # ---------- Main tab ----------
    def _build_main_tab(self):
        left = ttk.Frame(self.tab_main, padding=6); left.pack(side="left", fill="y")
        right = ttk.Frame(self.tab_main, padding=6); right.pack(side="left", fill="both", expand=True)

        ttk.Label(left, text="Spells (depuis CSV)").pack(anchor="w")
        self.spell_list = tk.Listbox(left, height=28)
        self.spell_list.pack(fill="y", expand=True)
        self.spell_list.bind("<<ListboxSelect>>", self.on_spell_select)

        self.fig_canvas_frame = ttk.Frame(right)
        self.fig_canvas_frame.pack(fill="both", expand=True)
        self.canvas_widget = None
        self.toolbar = None

        self.details = tk.Text(right, height=10); self.details.pack(fill="x")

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
        if not idx: return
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
            try: self.canvas_widget.get_tk_widget().destroy()
            except Exception: pass
            self.canvas_widget = None
        if self.toolbar:
            try: self.toolbar.destroy()
            except Exception: pass
            self.toolbar = None

        out = wiz.generate_signature_spell(spell, color_mode="color", point_image_path=self.point_image_path)
        fig = out[0] if isinstance(out, tuple) else out

        self.canvas_widget = FigureCanvasTkAgg(fig, master=self.fig_canvas_frame)
        self.canvas_widget.draw()
        self.canvas_widget.get_tk_widget().pack(fill="both", expand=True)

        # Toolbar classique (zoom/pan)
        self.toolbar = NavigationToolbar2Tk(self.canvas_widget, self.fig_canvas_frame)
        self.toolbar.update()

        # --- Zoom molette au curseur (scroll_event) ---
        def _on_scroll(event):
            # event.button: 'up'/'down', event.step: +/-1 (selon backend),
            # event.xdata/ydata: coords data (None si hors axes)
            ax = fig.axes[0] if fig.axes else None
            if ax is None or event.xdata is None or event.ydata is None:
                return
            xdata, ydata = event.xdata, event.ydata
            scale = 1.2 if (getattr(event, "button", None) in ("up", None) and getattr(event, "step", 1) > 0) else (1/1.2)

            xlim = ax.get_xlim(); ylim = ax.get_ylim()
            new_w = (xlim[1] - xlim[0]) * scale
            new_h = (ylim[1] - ylim[0]) * scale

            # recalc autour du curseur
            ax.set_xlim([xdata - (xdata - xlim[0]) * scale,
                         xdata + (xlim[1] - xdata) * scale])
            ax.set_ylim([ydata - (ydata - ylim[0]) * scale,
                         ydata + (ylim[1] - ydata) * scale])
            self.canvas_widget.draw_idle()

        # Matplotlib gère <MouseWheel> et <Button-4/5> → émet 'scroll_event'
        self.canvas_widget.mpl_connect('scroll_event', _on_scroll)

        # IMPORTANT : ferme la figure côté Matplotlib (Tk conserve son buffer)
        try: plt.close(fig)
        except Exception: pass

    # ---------- Paramètres ----------
    def _build_params_tab(self):
        frm = ttk.Frame(self.tab_params, padding=8)
        frm.pack(fill="both", expand=True)

        block1 = ttk.LabelFrame(frm, text="Fichier des sorts (CSV ';')")
        block1.pack(fill="x", pady=6)
        self.var_spells_path = tk.StringVar(value=wiz.spells_csv)
        row1 = ttk.Frame(block1); row1.pack(fill="x", pady=4)
        ttk.Label(row1, text="spells.csv :").pack(side="left")
        ttk.Entry(row1, textvariable=self.var_spells_path, width=60).pack(side="left", padx=4)
        ttk.Button(row1, text="Parcourir", command=self._pick_spells_csv).pack(side="left", padx=2)

        self.tree_spells = self._make_treeview(frm, title="Aperçu spells.csv")

        block2 = ttk.LabelFrame(frm, text="Fichier des attributs (CSV ';')")
        block2.pack(fill="x", pady=6)
        self.var_attrs_path = tk.StringVar(value=wiz.attributes_csv)
        row2 = ttk.Frame(block2); row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="attributes_list.csv :").pack(side="left")
        ttk.Entry(row2, textvariable=self.var_attrs_path, width=60).pack(side="left", padx=4)
        ttk.Button(row2, text="Parcourir", command=self._pick_attrs_csv).pack(side="left", padx=2)

        self.tree_attrs = self._make_treeview(frm, title="Aperçu attributes_list.csv")

        block3 = ttk.LabelFrame(frm, text="Remplissage des points (bits=1)")
        block3.pack(fill="x", pady=6)
        self.var_point_img = tk.StringVar(value=self.point_image_path or "")
        row3 = ttk.Frame(block3); row3.pack(fill="x", pady=4)
        ttk.Label(row3, text="Image :").pack(side="left")
        ttk.Entry(row3, textvariable=self.var_point_img, width=60).pack(side="left", padx=4)
        ttk.Button(row3, text="Parcourir", command=self._pick_point_image).pack(side="left", padx=2)
        ttk.Button(row3, text="Appliquer", command=self._apply_point_image).pack(side="left", padx=2)

    def _make_treeview(self, parent, title="Aperçu"):
        box = ttk.LabelFrame(parent, text=title)
        box.pack(fill="both", expand=True, pady=6)
        tree = ttk.Treeview(box, columns=[], show="headings", height=8)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y"); hsb.pack(side="bottom", fill="x")
        return tree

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

    def _pick_spells_csv(self):
        p = filedialog.askopenfilename(title="Choisir spells.csv", filetypes=[("CSV","*.csv")])
        if p:
            self.var_spells_path.set(p)
            try:
                self.df_spells = pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
            except Exception as e:
                messagebox.showerror("Erreur CSV sorts", str(e)); self.df_spells = pd.DataFrame()
            self._populate_tree(self.tree_spells, self.df_spells)
            self._refresh_spell_list()

    def _pick_attrs_csv(self):
        p = filedialog.askopenfilename(title="Choisir attributes_list.csv", filetypes=[("CSV","*.csv")])
        if p:
            self.var_attrs_path.set(p)
            try:
                self.df_attrs = pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
            except Exception as e:
                messagebox.showerror("Erreur CSV attributs", str(e)); self.df_attrs = pd.DataFrame()
            self._populate_tree(self.tree_attrs, self.df_attrs)

    def _pick_point_image(self):
        p = filedialog.askopenfilename(title="Choisir une image", filetypes=[("Images","*.png;*.jpg;*.jpeg;*.bmp")])
        if p: self.var_point_img.set(p)

    def _apply_point_image(self):
        path = self.var_point_img.get().strip()
        if path and not os.path.exists(path):
            messagebox.showerror("Erreur", "Fichier image introuvable."); return
        self.point_image_path = path if path else None
        if self.current_spell:
            self._render_signature(self.current_spell)

    # ---------- Advanced (placeholder) ----------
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


if __name__ == "__main__":
    app = SpellApp()
    app.mainloop()

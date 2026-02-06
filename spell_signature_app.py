import tkinter as tk
from tkinter import ttk
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import os, math
import logging

from signatures_wizard_V5 import generate_signature_spell, attributes_to_encode, df_attr

# Configuration logging
logging.basicConfig(level=logging.INFO)

# Préparation des données
attribute_values = {}
for attr in attributes_to_encode:
    attribute_values[attr] = sorted(df_attr[attr].dropna().unique().tolist())

# Initialisation de la fenêtre principale
root = tk.Tk()
root.title("Générateur de Signature de Sort (D&D)")
root.geometry("1200x800")

# Cadres principaux
frame_controls = ttk.Frame(root, padding=10)
frame_controls.pack(side=tk.LEFT, fill=tk.Y)

frame_plot = ttk.Frame(root)
frame_plot.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

# Dictionnaire pour stocker les variables des menus
var_dict = {}

# Création des menus déroulants pour chaque attribut
for attr in attributes_to_encode:
    ttk.Label(frame_controls, text=attr.capitalize()).pack(anchor="w")
    var = tk.StringVar()
    var.set(attribute_values[attr][0])  # valeur par défaut
    dropdown = ttk.OptionMenu(frame_controls, var, attribute_values[attr][0], *attribute_values[attr])
    dropdown.pack(fill=tk.X, pady=2)
    var_dict[attr] = var

# Option pour concentration
ttk.Label(frame_controls, text="Concentration").pack(anchor="w", pady=(10, 0))
concentration_var = tk.StringVar(value="False")
concentration_check = ttk.Checkbutton(frame_controls, text="Est une concentration", variable=concentration_var, onvalue="True", offvalue="False")
concentration_check.pack(anchor="w")

# Placeholder du canvas
canvas_widget = None

# Fonction de génération et affichage
def update_plot():
    global canvas_widget

    # Récupération des valeurs
    spell_data = {attr: var.get() for attr, var in var_dict.items()}
    spell_data["concentration"] = concentration_var.get()
    spell_data["spell_name"] = "Sort personnalisé"

    # Générer la figure
    try:
        fig, ax = generate_signature_spell(spell_data, color=True, debug=True)
    except Exception as e:
        logging.error(f"Erreur lors de la génération : {e}")
        return

    # Supprimer l'ancien canvas
    if canvas_widget:
        canvas_widget.get_tk_widget().destroy()

    # Afficher dans Tkinter
    canvas_widget = FigureCanvasTkAgg(fig, master=frame_plot)
    canvas_widget.draw()
    canvas_widget.get_tk_widget().pack(fill=tk.BOTH, expand=True)

# Bouton pour générer
btn_generate = ttk.Button(frame_controls, text="Générer la signature", command=update_plot)
btn_generate.pack(pady=20)

# Lancement
root.mainloop()

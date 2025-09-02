import pandas as pd

# Chemin du fichier CSV des sorts (à adapter selon ton fichier)
input_csv = "SDBLight.csv"
output_csv = "attributes_list.csv"

# Liste des attributs à analyser
attributes = ["level", "school", "range", "area", "attack", "type", "tag", "concentration", "duration"]

# Charger le fichier des sorts
df = pd.read_csv(input_csv, delimiter=";")  # Adapter le séparateur si nécessaire

# Extraction des valeurs uniques pour chaque attribut
attribute_values = {attr: sorted(df[attr].dropna().unique()) for attr in attributes}

# Trouver la longueur maximale parmi les attributs (nombre max de valeurs uniques)
max_length = max(len(values) for values in attribute_values.values())

# Création du DataFrame vide avec colonnes = attributs
df_attributes = pd.DataFrame({attr: values + [""] * (max_length - len(values)) for attr, values in attribute_values.items()})

# Ajout d'un ID unique à chaque ligne
df_attributes.insert(0, "id", range(1, max_length + 1))

# Sauvegarde dans un fichier CSV
df_attributes.to_csv(output_csv, index=False, sep=";")

print(f"✅ Fichier {output_csv} généré avec succès !")

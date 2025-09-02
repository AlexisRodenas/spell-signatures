import pandas as pd
import re

# Liste des types de dégâts D&D
damage_types = {"acid", "bludgeoning", "cold", "fire", "force", "lightning",
                "necrotic", "piercing", "poison", "psychic", "radiant", "slashing", "thunder"}

# Charger le CSV
df = pd.read_csv("SBDDALL_modified6.csv", delimiter=';')

# Fonction de séparation
def split_damage_effect(value):
    if pd.isna(value):
        return "", "", False

    # Vérifier la présence de "(...)"
    multiple = "(...)" in value

    # Nettoyer et séparer les termes
    cleaned_value = re.sub(r"[\(\)\.]", "", value.lower())  # Supprime les parenthèses et "..."
    terms = cleaned_value.split()

    # Identifier les types de dégâts et les tags
    found_damage = [term for term in terms if term in damage_types]
    found_tags = [term for term in terms if term not in damage_types]

    return ", ".join(found_damage), ", ".join(found_tags), multiple


# Liste des colonnes booléennes (ajuste cette liste selon ton CSV)
bool_columns = ["Ritual", "concentration", "Verbal", "Somatic", "Material"]

# 2. Convertir les colonnes booléennes en True/False
def convert_to_bool(value):
    return True if str(value).strip().upper() == "Y" else False

df[bool_columns] = df[bool_columns].applymap(convert_to_bool)

# 3. Renommer 'Attack' en 'attack'
df.rename(columns={"Attack": "attack"}, inplace=True)

# Appliquer la transformation
df[['damage_type', 'tag', 'multiple']] = df['damage/effect'].apply(lambda x: pd.Series(split_damage_effect(x)))

# 1. Remplir les valeurs vides
df.fillna("none", inplace=True)  # Remplace tout NaN par 'none'
df['tag'] = df['tag'].fillna('damage')
df['damage_type'] = df['damage_type'].fillna('none')

# Sauvegarder le fichier modifié
df.to_csv("SBDDLIGHT.csv", sep=';', index=False)
print("✅ Nettoyage terminé. Fichier sauvegardé sous 'fichier_nettoye.csv'")


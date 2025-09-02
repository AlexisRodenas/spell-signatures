import pandas as pd
from itertools import combinations
from collections import defaultdict

# Charger les données
file_path = "SBDDALL_corrigé.csv"  # Mets ici le bon chemin vers ton fichier
df = pd.read_csv(file_path, delimiter=";")

df.columns = df.columns.str.strip()  # Supprime les espaces accidentels
print(df.columns)  # Vérifie les noms de colonnes après nettoyage

#print(df.isna().sum().sort_values())
df['concentration'] = df['concentration'].fillna('No')

# Supprimer les colonnes inutiles
df = df[['spell_name', 'level', 'school', 'range', 'area', 'damage/effect', 'casting time', 'duration', 'save', 'concentration']]

def find_best_combination(df, attributes_list):
    """Trouve la meilleure combinaison d'attributs minimisant les conflits."""
    best_combination = None
    min_conflicts = float('inf')

    for attributes in attributes_list:
        conflicts = count_conflicts(df, attributes)  # Assure-toi que count_conflicts() est bien défini
        if conflicts < min_conflicts:
            min_conflicts = conflicts
            best_combination = attributes

    return best_combination, min_conflicts
def count_conflicts(df, attributes):
    if isinstance(attributes, str):
        attributes = [attributes]
    
    attributes = [attr for attr in attributes if attr in df.columns]  # Filtrer les colonnes valides

    if not attributes:
        print("❌ Erreur: Aucune colonne valide pour le groupby!")
        return float('inf')  # Éviter un crash

    grouped = df.groupby(attributes).size()
    return sum(grouped > 1)  # Nombre de conflits

# Fonction pour tester différentes combinaisons d'attributs
def evaluate_combinations(df):

    attributes = ['level', 'school', 'range', 'area', 'damage/effect', 'casting time', 'duration', 'save', 'concentration']
    if isinstance(attributes, str):
        attributes = [attributes]

    # Vérifie la présence des attributs dans df.columns
    for attr in attributes:
        if attr not in df.columns.tolist():  # Utilisation explicite de .tolist() pour éviter les problèmes d'index
            print(f"⚠️ Problème : '{attr}' n'existe pas dans df.columns")
    print(f"🔍 Debug - Valeur de attributes avant boucle: {attributes} (type: {type(attributes)})")

    min_conflicts = float('inf')
    # Test avec plus d'attributs obligatoires
    min_required_attributes = ['level', 'school', 'concentration']
    best_combination = find_best_combination(df, min_required_attributes)
    
    # Tester toutes les combinaisons possibles d'attributs
    for r in range(1, len(attributes) + 1):
        for attr_comb in combinations(attributes, r):
            combinations_dict = defaultdict(list)
            
            for _, row in df.iterrows():
                key = tuple(row[attr] for attr in attr_comb)
                combinations_dict[key].append(row['spell_name'])
            
            # Compter les conflits (lorsqu'une combinaison mène à plusieurs sorts)
            conflicts = sum(1 for spells in combinations_dict.values() if len(spells) > 1)
            print(f"Test de {attr_comb}: {conflicts} conflits")

            
        if conflicts < min_conflicts:
            min_conflicts = conflicts
            best_combination = attr_comb
            best_conflict_details = {k: v for k, v in combinations_dict.items() if len(v) > 1}

        # Afficher les conflits de la meilleure combinaison
        print(f"Meilleure combinaison d'attributs: {best_combination} avec {conflicts} conflits")
        print("Sorts en conflit:")
        for key, spells in best_conflict_details.items():
            print(f"{key}: {', '.join(spells)}")

            # Si on atteint 0 conflit, on a trouvé la combinaison optimale
            if conflicts == 0:
                return best_combination, conflicts
    
    return best_combination, min_conflicts

# Trouver la meilleure combinaison d'attributs
best_attrs, conflicts = evaluate_combinations(df)
print(f"Meilleure combinaison d'attributs: {best_attrs} avec {conflicts} conflits")

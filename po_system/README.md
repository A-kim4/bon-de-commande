# Générateur de Bons de Commande (BC)

Usage rapide:

1. Placer le fichier modèle PDF `BC 001 RT KNITS.pdf` à la racine du workspace.
2. Placer les fichiers Excel source (par ex. `8Z PREPROD.xlsx`, `8U PREPROD.xlsx`) à la racine.
3. Installer dépendances:

```bash
pip install -r requirements.txt
```

4. Importer et générer bons (mode brouillon):

```bash
python -m po_system.cli import --excel "8Z PREPROD.xlsx" "8U PREPROD.xlsx"
python -m po_system.cli generate --template "BC 001 RT KNITS.pdf" --out-dir ./output
```

5. Lister BC générés et valider manuellement:

```bash
python -m po_system.cli list
python -m po_system.cli validate --po output/PO-<supplier>.pdf
```

Notes:
- Le système n'inclut dans les BC que les lignes où la colonne `Manquant` < 0 et `Quantité finale` > 0.
- Le PDF modèle est utilisé comme fond (background) et les champs sont superposés pour garantir reproduction visuelle.
- Après validation les statuts dans l'Excel sont mis à jour (colonne `STATUT BC`).

Voir les fichiers sources dans le dossier `po_system` pour détails d'implémentation.
from database import get_all_bons_commande

# Simulate what the index route does
bons_commande = get_all_bons_commande()

print("BCs in index page:")
for bc in bons_commande[:5]:
    print(f"  {bc.numero_po}: HT={bc.total_ht}, TTC={bc.total_ttc}, Fournisseur={bc.fournisseur.nom if bc.fournisseur else 'None'}")


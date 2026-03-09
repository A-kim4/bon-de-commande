from database import get_bon_commande_by_id

# Simulate what the view_po route does
bc = get_bon_commande_by_id(24)  # The BC with data

if bc:
    print(f"BC: {bc.numero_po}")
    print(f"Fournisseur: {bc.fournisseur.nom if bc.fournisseur else 'None'}")
    print(f"Total HT: {bc.total_ht}")
    print(f"Total TTC: {bc.total_ttc}")
    print(f"Surcharge: {bc.surcharge}")
    print(f"Lines count: {len(bc.lignes)}")
    print("\nLines:")
    for l in bc.lignes:
        print(f"  {l.numero}: ref={l.ref}, desc={l.description[:30] if l.description else 'None'}...")
        print(f"       qte={l.qte_cmde}, prix={l.prix_unitaire}, total={l.total_ligne}")
else:
    print("BC not found")


from database import get_bon_commande_by_id

bc = get_bon_commande_by_id(1)
if bc:
    print('BC:', bc.numero_po)
    print('Fournisseur:', bc.fournisseur.nom if bc.fournisseur else 'None')
    print('Total HT:', bc.total_ht)
    print('Total TTC:', bc.total_ttc)
    print('Lignes count:', len(bc.lignes) if bc.lignes else 0)
    if bc.lignes:
        for l in bc.lignes:
            print(f'  Ref: [{l.ref}], Desc: [{l.description}]')
else:
    print('BC not found')


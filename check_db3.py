from database import get_session
from models import BonCommande
from sqlalchemy.orm import joinedload

session = get_session()
bc = session.query(BonCommande).options(
    joinedload(BonCommande.fournisseur),
    joinedload(BonCommande.lignes)
).filter_by(id=1).first()

print('BC:', bc.numero_po if bc else 'None')
if bc:
    print('Fournisseur:', bc.fournisseur.nom if bc.fournisseur else 'None')
    print('Total HT:', bc.total_ht)
    print('Total TTC:', bc.total_ttc)
    print('Lignes count:', len(bc.lignes) if bc.lignes else 0)
    if bc.lignes:
        for l in bc.lignes:
            print(f'  Ref: [{l.ref}], Desc: [{l.description}]')
    # Now expunge and try again
    session.expunge(bc)
    print('\nAfter expunge:')
    print('BC:', bc.numero_po if bc else 'None')
    print('Fournisseur:', bc.fournisseur.nom if bc.fournisseur else 'None')
    print('Lignes count:', len(bc.lignes) if bc.lignes else 0)
    
session.close()


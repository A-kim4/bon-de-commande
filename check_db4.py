from database import get_session
from models import BonCommande

session = get_session()
bc_list = session.query(BonCommande).order_by(BonCommande.id.desc()).limit(5).all()

print('Recent BCs:')
for bc in bc_list:
    print(f'  ID: {bc.id}, PO: {bc.numero_po}, HT: {bc.total_ht}, TTC: {bc.total_ttc}')
    # Check lines
    from models import BCItem
    lines = session.query(BCItem).filter_by(bon_commande_id=bc.id).all()
    print(f'    Lines: {len(lines)}')
    for l in lines[:3]:
        print(f'      Ref: [{l.ref}], Desc: [{l.description}]')
    
session.close()


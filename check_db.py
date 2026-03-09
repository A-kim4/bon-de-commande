from database import get_session
from models import BonCommande, BCItem

s = get_session()
bc = s.query(BonCommande).first()
print('BC:', bc.numero_po if bc else 'None')

if bc:
    lines = s.query(BCItem).filter_by(bon_commande_id=bc.id).all()
    print('Lines count:', len(lines))
    for l in lines[:5]:
        print(f'  Ref: [{l.ref}], Desc: [{l.description[:30] if l.description else "None"}...]')
    print('Total HT:', bc.total_ht)
    print('Total TTC:', bc.total_ttc)
    
s.close()


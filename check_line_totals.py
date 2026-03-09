from database import get_session
from models import BCItem

session = get_session()

# Check lines for BC 20
lines = session.query(BCItem).filter_by(bon_commande_id=20).all()
print("BC 20 lines:")
for l in lines:
    print(f"  qte={l.qte_cmde}, prix={l.prix_unitaire}, total_ligne={l.total_ligne}")

# Check lines for BC 21
lines = session.query(BCItem).filter_by(bon_commande_id=21).all()
print("\nBC 21 lines:")
for l in lines:
    print(f"  qte={l.qte_cmde}, prix={l.prix_unitaire}, total_ligne={l.total_ligne}")

session.close()


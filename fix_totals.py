"""
Script to recalculate totals for all BCs
"""
from database import get_session
from models import BCItem, BonCommande

def recalculate_totals():
    session = get_session()
    
    try:
        bc_list = session.query(BonCommande).all()
        
        for bc in bc_list:
            lines = session.query(BCItem).filter_by(bon_commande_id=bc.id).all()
            
            if lines:
                total_ht = sum(l.total_ligne for l in lines)
                bc.total_ht = round(total_ht, 2)
                bc.total_ttc = round(total_ht + bc.surcharge, 2)
                print(f"BC {bc.numero_po}: HT={bc.total_ht}, TTC={bc.total_ttc}, Lines={len(lines)}")
        
        session.commit()
        print("\nTotals recalculated!")
        
    except Exception as e:
        session.rollback()
        print(f"Error: {e}")
    finally:
        session.close()

if __name__ == '__main__':
    recalculate_totals()


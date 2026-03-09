"""
Script to fix BC items and recalculate all totals
"""
from database import get_session
from models import BCItem, BonCommande

def fix_all():
    session = get_session()
    
    try:
        bc_list = session.query(BonCommande).all()
        
        for bc in bc_list:
            lines = session.query(BCItem).filter_by(bon_commande_id=bc.id).all()
            
            if lines:
                # Recalculate each line's total
                total_ht = 0
                for l in lines:
                    l.total_ligne = round(l.qte_cmde * l.prix_unitaire, 2)
                    total_ht += l.total_ligne
                
                bc.total_ht = round(total_ht, 2)
                bc.total_ttc = round(total_ht + bc.surcharge, 2)
                print(f"BC {bc.numero_po}: HT={bc.total_ht}, TTC={bc.total_ttc}, Surcharge={bc.surcharge}, Lines={len(lines)}")
        
        session.commit()
        print("\nAll totals recalculated!")
        
    except Exception as e:
        session.rollback()
        print(f"Error: {e}")
    finally:
        session.close()

if __name__ == '__main__':
    fix_all()


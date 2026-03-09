"""
Fix existing BC items with correct prices from Excel (European format)
"""
import sys
sys.path.insert(0, 'd:/malalaniaina/bon de commande')

from database import get_session, get_all_bons_commande, update_bc_ligne, update_bc_surcharge
from models import BCItem, BonCommande
from po_system.excel_loader import extract_rows_for_db, parse_european_price
import config

def fix_existing_prices():
    """Fix existing BC items with correct prices"""
    
    # Get the uploaded Excel file
    excel_files = [
        "uploads/8Z_et_8U_PREPROD.xlsx",
    ]
    
    # Extract rows from Excel with correct price parsing
    records = extract_rows_for_db(excel_files)
    
    print(f"Found {len(records)} records in Excel")
    
    # Create a lookup dict by code_item + description (to match records)
    records_lookup = {}
    for rec in records:
        key = (str(rec.get('code_item', '')).strip(), str(rec.get('description', '')).strip()[:50])
        records_lookup[key] = rec
    
    session = get_session()
    
    try:
        # Get all BCs
        bons_commande = session.query(BonCommande).all()
        
        total_updated = 0
        
        for bc in bons_commande:
            print(f"\nProcessing BC: {bc.numero_po}")
            
            # Get all lines for this BC
            lignes = session.query(BCItem).filter_by(bon_commande_id=bc.id).all()
            
            bc_updated = False
            
            for ligne in lignes:
                # Create key to lookup
                key = (str(ligne.ref or '').strip(), str(ligne.description or '').strip()[:50])
                
                # Try to find matching record in Excel
                matched_rec = None
                for rec_key, rec in records_lookup.items():
                    if rec_key[0] == key[0]:  # Match on code_item
                        matched_rec = rec
                        break
                
                if matched_rec:
                    # Parse the European price format
                    new_prix = parse_european_price(matched_rec.get('prix_unitaire', 0))
                    
                    if new_prix > 0 and new_prix != ligne.prix_unitaire:
                        print(f"  Line {ligne.numero}: {ligne.ref}")
                        print(f"    Old price: {ligne.prix_unitaire} -> New price: {new_prix}")
                        
                        # Calculate new total_ligne
                        new_total = round(ligne.qte_cmde * new_prix, 2)
                        print(f"    Old total: {ligne.total_ligne} -> New total: {new_total}")
                        
                        # Update the line
                        ligne.prix_unitaire = new_prix
                        ligne.total_ligne = new_total
                        bc_updated = True
                        total_updated += 1
                else:
                    print(f"  Line {ligne.numero}: {ligne.ref} - No match in Excel")
            
            if bc_updated:
                # Recalculate BC totals
                total_ht = sum(l.total_ligne for l in lignes)
                bc.total_ht = round(total_ht, 2)
                bc.total_ttc = round(total_ht + bc.surcharge, 2)
                print(f"  Updated totals: HT={bc.total_ht}, TTC={bc.total_ttc}")
            
            session.commit()
        
        print(f"\n\nTotal lines updated: {total_updated}")
        
    except Exception as e:
        print(f"Error: {e}")
        session.rollback()
        raise
    finally:
        session.close()

if __name__ == '__main__':
    fix_existing_prices()


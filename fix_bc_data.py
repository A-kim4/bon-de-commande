"""
Script to fix existing BC items that have empty ref and description
This happens when the Excel import didn't map columns correctly
"""
import pandas as pd
from pathlib import Path
from database import get_session
from models import BCItem, BonCommande

# Excel columns mapping
COLUMN_MAPPING = {
    'CODE AGIR': 'code_item',
    'CODE ITEM': 'code_item',
    'LIBELLE ITEM': 'description',
    'DESCRIPTION / DEVELLOPER OU NON': 'description',
    'COLORIS': 'couleur',
    'CODE COLORIS': 'code_couleur',
    'UNITE': 'unite',
    'TOTAL BESOIN': 'total_besoin',
    'FOURNISSEUR': 'fournisseur',
    'STOCK': 'stock',
    'MANQUE': 'manque',
    'PRIX': 'prix_unitaire',
    'PU': 'prix_unitaire',
    'A COMMANDER': 'a_commander',
    'A COMMANDER FF': 'a_commander',
}


def get_source_file_for_bc(bc_id):
    """Get the source file path from BC audit trail or other info"""
    # For now, we'll look at the uploaded files
    # In a more robust solution, we'd store this in the BC
    uploads_dir = Path('uploads')
    if uploads_dir.exists():
        for f in uploads_dir.glob('*.xlsx'):
            return str(f)
    return None


def read_excel_for_bc(bc_id):
    """Read Excel file and extract data for a specific BC"""
    excel_path = get_source_file_for_bc(bc_id)
    if not excel_path:
        print(f"No Excel file found for BC {bc_id}")
        return []
    
    p = Path(excel_path)
    if not p.exists():
        return []
    
    raw_sheets = pd.read_excel(p, sheet_name=None, header=None)
    
    for sheet_name, raw in raw_sheets.items():
        header_index = None
        for i, row in raw.iterrows():
            values = [str(x).strip() for x in row.tolist() if pd.notna(x)]
            if any('FOURNISSEUR' in v for v in values):
                header_index = i
                break
        
        if header_index is None:
            continue
        
        df = pd.read_excel(p, sheet_name=sheet_name, header=header_index)
        df = df.rename(columns=COLUMN_MAPPING)
        
        # Check for A COMMANDER column
        a_commander_col = None
        for col in ['a_commander', 'A COMMANDER FF']:
            if col in df.columns:
                a_commander_col = col
                break
        
        if a_commander_col:
            df[a_commander_col] = pd.to_numeric(df[a_commander_col], errors='coerce').fillna(0)
            filtered = df[df[a_commander_col] > 0].copy()
            
            records = []
            for idx, row in filtered.iterrows():
                rec = row.to_dict()
                rec['_row_index'] = int(idx)
                records.append(rec)
            return records
    
    return []


def fix_bc_items():
    """Fix all BC items with empty ref/description"""
    session = get_session()
    
    try:
        # Get all BCs
        bc_list = session.query(BonCommande).all()
        
        fixed_count = 0
        for bc in bc_list:
            # Get lines for this BC
            lines = session.query(BCItem).filter_by(bon_commande_id=bc.id).all()
            
            # Check if any line has empty ref
            has_empty = any(not l.ref or not l.description for l in lines)
            
            if has_empty:
                print(f"BC {bc.numero_po} (ID: {bc.id}) has empty lines")
                
                # Read Excel data
                excel_data = read_excel_for_bc(bc.id)
                
                if excel_data:
                    # Update each line with data from Excel
                    for i, line in enumerate(lines):
                        if i < len(excel_data):
                            data = excel_data[i]
                            
                            # Get values
                            ref = data.get('code_item', '')
                            description = data.get('description', '')
                            couleur = data.get('couleur', '')
                            code_couleur = data.get('code_couleur', '')
                            qte = float(data.get('a_commander', 0) or data.get('total_besoin', 0))
                            prix = float(data.get('prix_unitaire', 0))
                            
                            if ref and not line.ref:
                                line.ref = ref
                            if description and not line.description:
                                line.description = description
                            if couleur:
                                line.couleur = couleur
                            if code_couleur:
                                line.code = code_couleur
                            if qte > 0:
                                line.qte_cmde = qte
                            if prix > 0:
                                line.prix_unitaire = prix
                            
                            # Recalculate total_ligne
                            line.total_ligne = round(line.qte_cmde * line.prix_unitaire, 2)
                            
                            print(f"  Line {i+1}: ref={ref[:30] if ref else 'None'}...")
                    
                    # Recalculate BC totals
                    total_ht = sum(l.total_ligne for l in lines)
                    bc.total_ht = round(total_ht, 2)
                    bc.total_ttc = round(total_ht + bc.surcharge, 2)
                    
                    session.commit()
                    fixed_count += 1
                    print(f"  Fixed BC {bc.numero_po}")
                else:
                    print(f"  No Excel data found for BC {bc.id}")
        
        print(f"\nTotal BCs fixed: {fixed_count}")
        
    except Exception as e:
        session.rollback()
        print(f"Error: {e}")
    finally:
        session.close()


if __name__ == '__main__':
    fix_bc_items()


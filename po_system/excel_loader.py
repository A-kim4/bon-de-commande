"""
Excel Loader - Processeur Excel pour l'import des fichiers
Format: 8Z et 8U PREPROD.xlsx
"""
import pandas as pd
from pathlib import Path
from openpyxl import load_workbook
import re


def parse_european_price(value):
    """
    Parse European currency format to float.
    Handles: 8,84 €, 5,35 €, 0,9764 €, etc.
    Also handles regular numbers.
    """
    if pd.isna(value):
        return 0.0
    
    # Convert to string
    str_val = str(value).strip()
    
    # Remove euro sign and other currency symbols
    str_val = str_val.replace('€', '').replace('€', '').strip()
    
    # Replace European decimal separator (comma) with dot
    str_val = str_val.replace(',', '.')
    
    # Remove any remaining non-numeric characters except dots and minus
    str_val = re.sub(r'[^\d.\-]', '', str_val)
    
    try:
        return float(str_val) if str_val else 0.0
    except ValueError:
        return 0.0


# Colonnes acceptées pour "à commander" (insensible à la casse, accents tolérés)
COLUMN_A_COMMANDER_ALIASES = [
    'à commander',       # Nom exact
    'a_commander',       # Sans accents
    'A Commander',       # Capitalisé
    'A_COMMANDER',       # Majuscules
    'A COMMANDER',       # Avec espaces
    'a commander',       # Minuscules
    'commander',         # Variante courte
    'qte commander',     # Variante avec qte
    'qte_a_commander',   # Variante underscore
]


def validate_column_exists(df):
    """
    Vérifie si une colonne 'à commander' existe dans le DataFrame.
    Retourne (True, column_name) si trouvé, (False, None) sinon.
    """
    for col in df.columns:
        col_normalized = str(col).strip().lower()
        col_normalized = col_normalized.replace('à', 'a').replace('â', 'a')
        col_normalized = col_normalized.replace('é', 'e').replace('è', 'e').replace('ê', 'e')
        
        for alias in COLUMN_A_COMMANDER_ALIASES:
            alias_normalized = alias.lower()
            if col_normalized == alias_normalized or alias_normalized in col_normalized:
                return True, col
    
    return False, None


def check_excel_has_a_commander_column(excel_path):
    """
    Vérifie si AU MOINS une feuille du fichier Excel contient une colonne 'à commander'.
    Retourne (True, sheet_name) si trouvé, (False, None) sinon.
    """
    p = Path(excel_path)
    if not p.exists():
        return False, None
    
    try:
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
            
            has_column, _ = validate_column_exists(df)
            if has_column:
                return True, sheet_name
        
        return False, None
    except Exception as e:
        print(f"Error checking Excel file: {e}")
        return False, None


def read_and_extract_rows(excel_paths):
    """Read all sheets from given excel files and return filtered DataFrame rows."""
    records = []
    
    for path in excel_paths:
        p = Path(path)
        if not p.exists():
            continue
        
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
            
            # Vérifier la présence de la colonne "à commander"
            has_column, actual_col_name = validate_column_exists(df)
            if not has_column:
                # Cette feuille n'a pas la colonne, on la saute
                continue
            
            # Standard column mapping for CB (Cost Builder) files
            # Handles variations in column names (CODE ITEM, CODE AGIR, etc.)
            column_mapping = {
                'CODE AGIR': 'code_item',
                'CODE ITEM': 'code_item',  # Alternative column name
                'LIBELLE ITEM': 'description',
                'DESCRIPTION / DEVELLOPER OU NON': 'description',  # Alternative description column
                'COLORIS': 'couleur',
                'CODE COLORIS': 'code_couleur',
                'UNITE': 'unite',
                'U': 'unite',  # Alternative unit column name (used in 8U sheets)
                'TOTAL BESOIN': 'total_besoin',
                'FOURNISSEUR': 'fournisseur',
                'STOCK': 'stock',
                'MANQUE': 'manque',
                'PRIX': 'prix_unitaire',  # Alternative price column
                'PU': 'prix_unitaire',
                'A COMMANDER': 'a_commander',  # French: "To Order"
                'A COMMANDER FF': 'a_commander',  # Variant with FF
                'COMMANDER': 'a_commander',
                'QTE A COMMANDER': 'a_commander',
                'QTE COMMANDER': 'a_commander',
                # Supplier contact info columns
                'MAIL': 'mail',
                'MAIL 1': 'mail 1',
                'TELEPHONE': 'telephone',
                'ADRESSE': 'ADRESSE',
                'PAYS': 'PAYS',
            }
            
            df = df.rename(columns=column_mapping)
            
            # Find the quantity column to filter on - check multiple possible columns
            qte_column = None
            for col in ['a_commander', 'total_besoin', 'qte_finale', 'besoin_net']:
                if col in df.columns:
                    qte_column = col
                    break
            
            if qte_column:
                df[qte_column] = pd.to_numeric(df[qte_column], errors='coerce').fillna(0)
                
                # Calculate TOTAL BESOIN from PREPROD columns if empty
                if qte_column == 'total_besoin' and df['total_besoin'].sum() == 0:
                    preprod_cols = [c for c in df.columns if 'PREPROD' in str(c) or 'besoin' in str(c).lower()]
                    if preprod_cols:
                        df['total_besoin'] = df[preprod_cols].apply(pd.to_numeric, errors='coerce').sum(axis=1)
                
                # Filter only rows where A COMMANDER > 0 (strictly greater than 0)
                filtered = df[df[qte_column] > 0].copy()
            else:
                # Fallback: filter rows that have a code_item
                filtered = df[df.get('code_item', pd.Series()).notna()].copy()
            
            if filtered.empty:
                continue
            
            for idx, row in filtered.iterrows():
                rec = row.to_dict()
                rec['_source_file'] = str(p)
                rec['_sheet'] = sheet_name
                rec['_row_index'] = int(idx)
                records.append(rec)
    
    return records


def calculate_item_fields(row):
    """Calculate besoin_brut, besoin_net, qte_finale from row data"""
    
    # Priority: use A COMMANDER value if available (this is the final quantity to order)
    a_commander = float(row.get('a_commander', 0))
    if pd.isna(a_commander):
        a_commander = 0
    
    # If a_commander is available and > 0, use it directly as qte_finale
    if a_commander > 0:
        return {
            'qte_production': a_commander,
            'conso_unitaire': 1,
            'besoin_brut': a_commander,
            'stock': 0,
            'left_over': 0,
            'besoin_net': a_commander,
            'qte_finale': round(a_commander)
        }
    
    # Fallback: calculate from total_besoin
    total_besoin = float(row.get('total_besoin', 0))
    if pd.isna(total_besoin):
        total_besoin = 0
    
    stock = float(row.get('stock', 0))
    if pd.isna(stock):
        stock = 0
    
    manque = float(row.get('manque', 0))
    if pd.isna(manque):
        manque = 0
    
    besoin_brut = total_besoin
    besoin_net = max(0, besoin_brut - stock)
    
    if manque < 0:
        qte_finale = round(-manque)
    else:
        qte_finale = round(besoin_net)
    
    return {
        'qte_production': total_besoin,
        'conso_unitaire': 1,
        'besoin_brut': besoin_brut,
        'stock': stock,
        'left_over': 0,
        'besoin_net': besoin_net,
        'qte_finale': qte_finale
    }


def extract_rows_for_db(excel_paths):
    """Extract rows and standardize field names for database insertion"""
    records = read_and_extract_rows(excel_paths)
    standardized = []
    
    for rec in records:
        calc_fields = calculate_item_fields(rec)
        
        # Parse European price format (e.g., "8,84 €" -> 8.84)
        prix = parse_european_price(rec.get('prix_unitaire', 0))
        
        # Get unite from Excel - NOT default to P, use actual value
        unite = rec.get('unite', '')
        if pd.isna(unite) or not unite:
            unite = 'P'  # Only default to P if empty
        unite = str(unite).strip()
        
        std_rec = {
            'code_item': rec.get('code_item', ''),
            'description': rec.get('description', ''),
            'reference_matiere': rec.get('code_item', ''),  # Use code_item as reference
            'couleur': rec.get('couleur', ''),
            'code_couleur': rec.get('code_couleur', ''),  # Get CODE COLORIS value
            'qte_production': calc_fields['qte_production'],
            'conso_unitaire': calc_fields['conso_unitaire'],
            'besoin_brut': calc_fields['besoin_brut'],
            'stock': calc_fields['stock'],
            'left_over': calc_fields['left_over'],
            'besoin_net': calc_fields['besoin_net'],
            'qte_finale': calc_fields['qte_finale'],
            'prix_unitaire': prix,
            'devise': 'EUR',  # Default to EUR since prices in prompt.txt show € symbol
            'unite': unite,  # Use actual unit from Excel (M, P, C, JX, PCS, etc.)
            'fournisseur': rec.get('fournisseur', 'UNKNOWN'),
            # Supplier contact info extracted from Excel
            'fournisseur_email': rec.get('mail', rec.get('mail 1', '')),
            'fournisseur_telephone': rec.get('telephone', ''),
            'fournisseur_adresse': rec.get('ADRESSE', ''),
            'fournisseur_pays': rec.get('PAYS', ''),
            'of_no': '',
            'lot': '',
            '_source_file': rec.get('_source_file', ''),
            '_sheet': rec.get('_sheet', ''),
            '_row_index': rec.get('_row_index', 0),
        }
        standardized.append(std_rec)
    
    return standardized


def group_by_fournisseur(records):
    """Group records by fournisseur"""
    grouped = {}
    for rec in records:
        supplier = rec.get('fournisseur', 'UNKNOWN')
        if pd.isna(supplier) or not supplier:
            supplier = 'UNKNOWN'
        grouped.setdefault(str(supplier), []).append(rec)
    return grouped


def update_excel_status(excel_path, row_infos, status="Converti en BC"):
    """Update Excel cells to set STATUT BC for rows given in row_infos."""
    wb = load_workbook(excel_path)
    
    for rec in [r for r in row_infos if r.get('_source_file') == excel_path]:
        sheet = wb[rec['_sheet']]
        
        headers = [cell.value for cell in sheet[1]]
        try:
            col_idx = headers.index('STATUT BC') + 1
        except ValueError:
            col_idx = len(headers) + 1
            sheet.cell(row=1, column=col_idx, value='STATUT BC')
        
        excel_row = rec['_row_index'] + 2
        sheet.cell(row=excel_row, column=col_idx, value=status)
    
    wb.save(excel_path)


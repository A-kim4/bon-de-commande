"""
BC Excel Loader - Parser pour importer les fichiers BC au format Excel
Format: BC 001 RT KNITS.xlsx

Les champs marqués avec *variable sont des valeurs dynamiques à extraire.
"""
import re
from pathlib import Path
from datetime import datetime


def clean_value(val):
    """Clean a value by removing *variable suffix and stripping whitespace."""
    if val is None:
        return ''
    val_str = str(val).strip()
    # Remove *variable, * variable, varible (typo), etc.
    val_str = re.sub(r'\s*\*\s*(variable|varible)', '', val_str, flags=re.IGNORECASE)
    return val_str.strip()


def parse_bc_excel(excel_path):
    """
    Parse un fichier Excel de Bon de Commande et retourne un dictionnaire avec toutes les données.
    """
    from openpyxl import load_workbook
    
    wb = load_workbook(excel_path, data_only=True)
    ws = wb.active
    
    result = {
        'fournisseur': '',
        'fournisseur_adresse': '',
        'fournisseur_contact': '',
        'fournisseur_email': '',
        'date': '',
        'po_no': '',
        'of_no': '',
        'devise': 'USD',
        'client': '',
        'contact': '',
        'email': '',
        'adresse': '',
        'semaine_livraison': '',
        'payment_terms': '',
        'items': [],
        'total_ht': 0,
        'surcharge': 0,
        'total_ttc': 0,
        'filename': Path(excel_path).name
    }
    
    # Get all data as list for easier processing
    all_data = []
    for row in ws.iter_rows(values_only=True):
        all_data.append([cell for cell in row])
    
    # Parse each row with known positions based on debug output
    for idx, row in enumerate(all_data):
        # Row 9, Col 8 (index 7): Date: 20/02/2026 W08 *variable
        if idx == 8:  # Row 9 (0-indexed)
            for i, val in enumerate(row):
                if val and isinstance(val, str) and 'Date:' in val:
                    # Extract date and week from the string
                    date_match = re.search(r'(\d{2}/\d{2}/\d{4})', val)
                    if date_match:
                        result['date'] = date_match.group(1)
                    week_match = re.search(r'[WW](\d+)', val)
                    if week_match:
                        result['semaine_livraison'] = 'W' + week_match.group(1)
                    break
        
        # Row 10, Col 1: RT KNITS * variable (fournisseur)
        if idx == 9:  # Row 10
            for val in row:
                if val and isinstance(val, str):
                    if 'RT KNITS' in val.upper() or 'KNITS' in val.upper():
                        result['fournisseur'] = clean_value(val)
                        break
        
        # Row 10, Col 8: PO No: PO/2026/001 RTK * variable
        if idx == 9:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and 'PO No' in val:
                    # Extract PO number after "PO No:"
                    po_match = re.search(r'PO\s*No:\s*([A-Z0-9/\s]+)', val)
                    if po_match:
                        result['po_no'] = clean_value(po_match.group(1))
                    break
        
        # Row 11, Col 8: OF No: * variable
        if idx == 10:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and 'OF No' in val:
                    # Extract OF number after "OF No:"
                    of_match = re.search(r'OF\s*No:\s*(.+)', val)
                    if of_match:
                        result['of_no'] = clean_value(of_match.group(1))
                    break
        
        # Row 12, Col 8: Devise / Currency: USD * variable
        if idx == 11:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and ('Devise' in val or 'Currency' in val):
                    # Extract devise after colon
                    parts = val.split(':')
                    if len(parts) > 1:
                        result['devise'] = clean_value(parts[1])
                    break
        
        # Row 13, Col 8: Client : SB * variable
        if idx == 12:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and 'Client' in val:
                    # Extract client after "Client :"
                    client_match = re.search(r'Client\s*:', val)
                    if client_match:
                        idx_client = val.index(':')
                        client_val = val[idx_client + 1:].strip()
                        if client_val:
                            result['client'] = clean_value(client_val)
                    break
        
        # Row 15, Col 1: Brinda JOORIAH * variable (contact)
        if idx == 14:
            for val in row:
                if val and isinstance(val, str) and val.strip() and '@' not in val:
                    cleaned = clean_value(val)
                    if cleaned and len(cleaned) > 2:
                        result['contact'] = cleaned
                        break
        
        # Row 16, Col 1: email
        if idx == 15:
            for val in row:
                if val and isinstance(val, str) and '@' in val:
                    result['email'] = clean_value(val)
                    break
        
        # Row 36: Date Livraison / Date of delivery : S14
        if idx == 35:
            for val in row:
                if val and isinstance(val, str) and 'Date of delivery' in val:
                    # Extract week number
                    week_match = re.search(r'[WS](\d+)', val)
                    if week_match:
                        result['semaine_livraison'] = 'W' + week_match.group(1)
                    break
        
        # Row 37: Payment Terms
        if idx == 36:
            for val in row:
                if val and isinstance(val, str) and 'Payment Terms' in val:
                    # Extract payment terms after colon
                    parts = val.split(':')
                    if len(parts) > 1:
                        result['payment_terms'] = clean_value(parts[1])
                    break
        
        # Row 28: TOTAL
        if idx == 27:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and val.strip() == 'TOTAL':
                    # Look for value in next columns
                    for j in range(i + 1, len(row)):
                        if row[j]:
                            try:
                                total = float(str(row[j]).replace(',', '.').replace(' ', ''))
                                if total > 0:
                                    result['total_ht'] = total
                                    break
                            except (ValueError, AttributeError):
                                continue
                    break
        
        # Row 29: SURCHARGE
        if idx == 28:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and 'SURCHARGE' in val.upper():
                    for j in range(i + 1, len(row)):
                        if row[j]:
                            try:
                                surcharge = float(str(row[j]).replace(',', '.').replace(' ', ''))
                                result['surcharge'] = surcharge
                                break
                            except (ValueError, AttributeError):
                                continue
                    break
        
        # Row 30: TOTAL TTC
        if idx == 29:
            for i, val in enumerate(row):
                if val and isinstance(val, str) and 'TOTAL TTC' in val.upper():
                    for j in range(i + 1, len(row)):
                        if row[j]:
                            try:
                                total_ttc = float(str(row[j]).replace(',', '.').replace(' ', ''))
                                result['total_ttc'] = total_ttc
                                break
                            except (ValueError, AttributeError):
                                continue
                    break
    
    # Now parse items table
    # Header is at Row 17 (index 16), data starts at Row 18 (index 17)
    header_row = 16  # Row 17 in Excel (1-indexed)
    
    if header_row < len(all_data):
        # Get header columns from that row
        headers = [clean_value(x) for x in all_data[header_row]]
        
        # Find column indices based on header names
        num_col = None
        ref_col = None
        desc_col = None
        couleur_col = None
        code_col = None
        qte_col = None
        unite_col = None
        prix_col = None
        total_col = None
        
        for i, h in enumerate(headers):
            h_upper = h.upper() if h else ''
            if 'N°' in h_upper or 'NUMERO' in h_upper:
                num_col = i
            elif 'REF' in h_upper and 'CODE' not in h_upper:
                ref_col = i
            elif 'DESCRIPTION' in h_upper or 'LIBELLE' in h_upper:
                desc_col = i
            elif 'COULEUR' in h_upper and 'CODE' not in h_upper:
                couleur_col = i
            elif 'CODE' in h_upper and 'COULEUR' in h_upper:
                code_col = i
            elif ('QTE' in h_upper or 'QUANTITY' in h_upper or 'QTY' in h_upper) and 'UNITE' not in h_upper:
                qte_col = i
            elif 'UNITE' in h_upper or 'UNIT' in h_upper:
                unite_col = i
            elif 'PRIX' in h_upper or 'PRICE' in h_upper or 'UNIT PRICE' in h_upper:
                prix_col = i
            elif 'TOTAL' in h_upper and 'TTC' not in h_upper:
                total_col = i
        
        # Parse items from Row 18 to Row 27 (indexes 17 to 26)
        for row_idx in range(17, min(28, len(all_data))):
            row = all_data[row_idx]
            
            # Skip empty rows
            if not any([x for x in row if x is not None]):
                continue
            
            # Parse item - first column should be the line number
            try:
                if num_col is not None and num_col < len(row) and row[num_col]:
                    numero = int(float(row[num_col]))
                else:
                    continue
            except (ValueError, TypeError, IndexError):
                continue
            
            if numero <= 0:
                continue
            
            # Build item dict
            item = {
                'numero': numero,
                'ref': '',
                'description': '',
                'couleur': '',
                'code': '',
                'qte_cmde': 0,
                'unite': 'KG',
                'prix_unitaire': 0,
                'total_ligne': 0
            }
            
            # Parse each field based on column position
            if ref_col is not None and ref_col < len(row) and row[ref_col]:
                item['ref'] = clean_value(row[ref_col])
            
            if desc_col is not None and desc_col < len(row) and row[desc_col]:
                item['description'] = clean_value(row[desc_col])
            
            if couleur_col is not None and couleur_col < len(row) and row[couleur_col]:
                item['couleur'] = clean_value(row[couleur_col])
            
            if code_col is not None and code_col < len(row) and row[code_col]:
                item['code'] = clean_value(row[code_col])
            
            if qte_col is not None and qte_col < len(row) and row[qte_col]:
                try:
                    item['qte_cmde'] = float(str(row[qte_col]).replace(',', '.'))
                except (ValueError, TypeError):
                    pass
            
            if unite_col is not None and unite_col < len(row) and row[unite_col]:
                item['unite'] = clean_value(row[unite_col])
                # Validate unite - should be KG, M, P, etc.
                if item['unite'].upper() not in ['KG', 'M', 'P', 'PCS', 'METRE', 'METRES', 'JRS', 'YDS', 'YARD']:
                    # This might be a price, swap
                    try:
                        price_candidate = float(str(row[unite_col]).replace(',', '.'))
                        if price_candidate > 0:
                            item['unite'] = 'KG'  # Default
                            if item['prix_unitaire'] == 0:
                                item['prix_unitaire'] = price_candidate
                    except (ValueError, TypeError):
                        item['unite'] = 'KG'
            
            if prix_col is not None and prix_col < len(row) and row[prix_col]:
                try:
                    item['prix_unitaire'] = float(str(row[prix_col]).replace(',', '.'))
                except (ValueError, TypeError):
                    pass
            
            if total_col is not None and total_col < len(row) and row[total_col]:
                try:
                    item['total_ligne'] = float(str(row[total_col]).replace(',', '.'))
                except (ValueError, TypeError):
                    pass
            
            # Only add item if it has a ref or description
            if item['ref'] or item['description']:
                result['items'].append(item)
    
    return result


def import_bc_from_excel(excel_path):
    """
    Importe un BC depuis un fichier Excel et retourne les données prêtes pour la création en base.
    """
    bc_data = parse_bc_excel(excel_path)
    
    # Validate required fields
    if not bc_data['fournisseur']:
        # Try to extract from filename
        filename = Path(excel_path).stem
        if 'BC' in filename:
            # Extract supplier code from BC 001 RT KNITS -> RT KNITS
            parts = filename.split()
            if len(parts) >= 2:
                bc_data['fournisseur'] = ' '.join(parts[1:])
    
    if not bc_data['po_no']:
        # Generate PO number from filename
        bc_data['po_no'] = Path(excel_path).stem
    
    return bc_data


if __name__ == '__main__':
    # Test the parser
    import sys
    if len(sys.argv) > 1:
        excel_file = sys.argv[1]
    else:
        excel_file = 'BC 001 RT KNITS.xlsx'
    
    print(f"Parsing: {excel_file}")
    data = parse_bc_excel(excel_file)
    
    print("\n=== BC Data Extracted ===")
    print(f"Fournisseur: {data['fournisseur']}")
    print(f"Date: {data['date']}")
    print(f"PO No: {data['po_no']}")
    print(f"OF No: {data['of_no']}")
    print(f"Devise: {data['devise']}")
    print(f"Client: {data['client']}")
    print(f"Contact: {data['contact']}")
    print(f"Email: {data['email']}")
    print(f"Semaine livraison: {data['semaine_livraison']}")
    print(f"Payment Terms: {data['payment_terms']}")
    print(f"\nItems ({len(data['items'])}):")
    for item in data['items']:
        print(f"  {item['numero']}. ref={item['ref']}, desc={item['description'][:40] if item['description'] else ''}, couleur={item['couleur']}, qte={item['qte_cmde']}, unite={item['unite']}, prix={item['prix_unitaire']}, total={item['total_ligne']}")
    
    print(f"\nTotal HT: {data['total_ht']}")
    print(f"Surcharge: {data['surcharge']}")
    print(f"Total TTC: {data['total_ttc']}")


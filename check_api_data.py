from po_system.excel_loader import extract_rows_for_db

# Test extracting from the uploaded file
records = extract_rows_for_db(['uploads/8Z_et_8U_PREPROD.xlsx'])

print(f"Total records: {len(records)}")
if records:
    print("\nFirst record keys:")
    print(records[0].keys())
    
    print("\nFirst record sample:")
    for k in ['code_item', 'description', 'reference_matiere', 'couleur', 'qte_finale', 'prix_unitaire']:
        print(f"  {k}: {records[0].get(k)}")
    
    # How it's converted to lignes_data
    lignes_data = []
    for row in records[:3]:
        ligne = {
            'ref': row.get('reference_matiere', ''),
            'description': row.get('description', ''),
            'couleur': row.get('couleur', ''),
            'code': row.get('code_couleur', ''),
            'qte_cmde': row.get('qte_finale', 0),
            'unite': row.get('unite', 'KG'),
            'prix_unitaire': row.get('prix_unitaire', 0)
        }
        lignes_data.append(ligne)
    
    print("\nConverted lignes_data:")
    for ld in lignes_data:
        print(f"  {ld}")


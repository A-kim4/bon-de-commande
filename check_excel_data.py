import sys
sys.path.insert(0, 'd:/malalaniaina/bon de commande')
from po_system.excel_loader import extract_rows_for_db

# Check what's in the Excel
records = extract_rows_for_db(["uploads/8Z_et_8U_PREPROD.xlsx"])

print(f"Total records: {len(records)}")
print("\nAll records:")
for i, rec in enumerate(records):
    print(f"\n{i+1}. CODE ITEM: {rec.get('code_item', '')}")
    print(f"   DESCRIPTION: {rec.get('description', '')[:50] if rec.get('description') else 'None'}...")
    print(f"   A COMMANDER: {rec.get('a_commander', 'N/A')}")
    print(f"   PRIX: {rec.get('prix_unitaire', 'N/A')}")
    print(f"   FOURNISSEUR: {rec.get('fournisseur', 'N/A')}")


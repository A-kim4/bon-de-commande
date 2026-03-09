import pandas as pd
from pathlib import Path

# Check what columns are actually in the Excel file
p = Path('uploads/8Z_et_8U_PREPROD.xlsx')
raw_sheets = pd.read_excel(p, sheet_name=None, header=None)

for sheet_name, raw in raw_sheets.items():
    print(f"\n=== Sheet: {sheet_name} ===")
    header_index = None
    for i, row in raw.iterrows():
        values = [str(x).strip() for x in row.tolist() if pd.notna(x)]
        if any('FOURNISSEUR' in v for v in values):
            header_index = i
            print(f"Header found at row {i}")
            break
    
    if header_index is None:
        print("No header found with FOURNISSEUR")
        continue
    
    df = pd.read_excel(p, sheet_name=sheet_name, header=header_index)
    print(f"Columns: {df.columns.tolist()}")
    print(f"\nFirst 3 rows:")
    print(df.head(3).to_string())
    break


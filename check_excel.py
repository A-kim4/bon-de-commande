import pandas as pd
from openpyxl import load_workbook

# Load the Excel file
wb = load_workbook('uploads/8Z_et_8U_PREPROD.xlsx')
print('Sheets:', wb.sheetnames)

for sheet_name in wb.sheetnames:
    print(f'\n=== Sheet: {sheet_name} ===')
    df = pd.read_excel('uploads/8Z_et_8U_PREPROD.xlsx', sheet_name=sheet_name, header=None)
    print('First 25 rows:')
    print(df.head(25).to_string())
    print('\nColumns:', list(df.columns))


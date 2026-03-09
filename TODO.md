# Implementation Plan: BC System Enhancements

## Task Overview
Implement the complete PO generation system with:
- Strict "à commander" column validation
- Per-supplier-per-year PO sequences
- New PO numbering format: `PO-YYYY-XXX-CODE-NOMFEUILLE.pdf`
- Atomic transactions for sequence generation
- Updated storage structure

## Implementation Steps

### Step 1: Update Models (models.py) ✅
- [x] Add `code_fournisseur` field to Fournisseur model
- [x] Add new SupplierPOSequence model for per-supplier-per-year sequences

### Step 2: Update Database Functions (database.py) ✅
- [x] Add `generate_supplier_code()` function
- [x] Add atomic `get_next_po_number_for_supplier()` with SELECT FOR UPDATE for database transactions
- [x] Add `get_or_create_fournisseur_with_code()` function
- [x] Add `get_supplier_output_path()` function
- [x] Add `create_bon_commande_with_failed_status()` function for failed PDF generation

### Step 3: Update Excel Loader (po_system/excel_loader.py) ✅
- [x] Add strict column validation for "à commander"
- [x] Add `check_excel_has_a_commander_column()` function
- [x] Return proper error message if column missing: "Le fichier Excel importé ne contient pas de colonne nommée 'à commander'."
- [x] Use "à commander" as primary filter (qte_cmde)

### Step 4: Update PDF Generator (po_system/puppeteer_generator.py) ✅
- [x] Use template "bon_commande_exact.html"
- [x] Add images_path variable for proper image display
- [x] Update for new output structure

### Step 5: Update PDF Generator JS (pdf_generator.js) ✅
- [x] Add support for bon_commande_exact.html template
- [x] Add `replaceStaticPlaceholders()` function for static template

### Step 6: Update App (app.py) ✅
- [x] Update API import to validate column
- [x] Add import for new database functions
- [x] Update API to return proper error message
- [x] Add POST /api/po-sequence/next endpoint with atomic transaction

## New Features Implemented

### 1. Column Validation
The system now validates that the uploaded Excel file contains a column named "à commander" (or its aliases). If not, the import fails with:
```
"Le fichier Excel importé ne contient pas de colonne nommée 'à commander'."
```

### 2. Supplier Code Generation
Automatic supplier code generation from name:
- RT KNITS → RTK
- GREENTECH → GRT
- UNKNOWN → UNK

### 3. PO Numbering Format
New format: `PO-YYYY-XXX-CODE-NOMFEUILLE`
- YYYY = Year (2025, 2026, etc.)
- XXX = Sequence 001, 002, etc. (resets each year per supplier)
- CODE = Supplier code (RTK, GRT, etc.)
- NOMFEUILLE = Excel sheet name

### 4. Storage Structure
New path format: `/output/{CODE}/{YYYY}/PO-YYYY-XXX-CODE-NOMFEUILLE.pdf`

Example:
- `/output/RTK/2025/PO-2025-001-RTK-8U_PREPROD.pdf`
- `/output/GRT/2025/PO-2025-001-GRT-8Z_PREPROD.pdf`

### 5. Per-Supplier-Per-Year Sequences
- Sequence restarts at 001 for each supplier each year
- Each supplier has independent sequences
- GRT can have 001 even if RTK already has 010

### 6. Atomic Transactions
- Database transactions ensure no duplicate PO numbers in concurrent scenarios
- Uses SELECT ... FOR UPDATE for row-level locking

### 7. Failed Status Handling
- If PDF generation fails, the BC is created with 'failed' status
- PO number is still reserved (no decrement)
- Manual procedure or controlled reuse available

### 8. PDF Template Images
- Images now use absolute file paths
- Support for bon_commande_exact.html template

## API Endpoint

### POST /api/po-sequence/next
Generates a new PO with atomic transaction:

**Request:**
```json
{
    "fournisseur_id": 1,
    "sheet_name": "8U_PREPROD",
    "lignes_data": [...],
    "client": "SB",
    "of_no": "12345",
    "semaine_livraison": "S14",
    "payment_terms": "50% advance",
    "created_by": "user"
}
```

**Response (success):**
```json
{
    "po_no": "PO-2025-001-RTK-8U_PREPROD",
    "bc_id": 123,
    "output_path": "/output/RTK/2025/PO-2025-001-RTK-8U_PREPROD.pdf",
    "status": "success"
}
```

**Response (failed):**
```json
{
    "po_no": "PO-2025-001-RTK-8U_PREPROD",
    "bc_id": 124,
    "output_path": "/output/RTK/2025/PO-2025-001-RTK-8U_PREPROD.pdf",
    "status": "failed",
    "error": "PDF generation error message"
}
```

## Status: COMPLETED ✅


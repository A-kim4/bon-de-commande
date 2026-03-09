"""
Puppeteer-based PDF generator
Uses Node.js Puppeteer to generate PDF from HTML template
"""
import subprocess
import json
import os
from pathlib import Path
from urllib.parse import quote


def validate_rows(rows, allow_negative_surcharge=False):
    """
    Validate rows data for BC generation.
    
    Validations:
    - Prix unitaire must be numeric and present
    - Quantité must be numeric and >= 0
    - Surcharge must be >= 0 (unless allow_negative_surcharge is True for discounts)
    - Devise must be consistent across all lines
    
    Returns:
        tuple: (is_valid, errors_list)
    """
    errors = []
    devises = set()
    
    for idx, row in enumerate(rows):
        line_num = idx + 1
        
        # Validate quantity
        qte = row.get('qte_finale', row.get('quantite', row.get('qte_cmde', 0)))
        try:
            qte_float = float(qte) if qte is not None else 0
            if qte_float < 0:
                errors.append(f"Ligne {line_num}: Quantité négative ({qte_float})")
            # Lines with qte = 0 are excluded from processing but not errors
        except (ValueError, TypeError):
            errors.append(f"Ligne {line_num}: Quantité non numérique ({qte})")
        
        # Validate unit price
        prix = row.get('prix_unitaire', row.get('prix', 0))
        try:
            prix_float = float(prix) if prix is not None else 0
            if prix_float == 0 and prix is None:
                errors.append(f"Ligne {line_num}: Prix unitaire manquant")
            elif prix_float < 0:
                errors.append(f"Ligne {line_num}: Prix unitaire négatif ({prix_float})")
        except (ValueError, TypeError):
            errors.append(f"Ligne {line_num}: Prix unitaire non numérique ({prix})")
        
        # Track devise
        devise = row.get('devise', 'USD')
        if devise:
            devises.add(devise)
    
    # Check devise consistency
    if len(devises) > 1:
        errors.append(f"Devises multiples détectées: {devises}. Normalisation requise.")
    
    return len(errors) == 0, errors


def calculate_totals(rows, surcharge=0, allow_negative_surcharge=False):
    """
    Calculate totals with proper rounding.
    
    Formulas:
    - total_ligne = round(qte_cmde * prix_unitaire, 2)
    - total_ht = sum(total_ligne for all lines)
    - total_ttc = total_ht + surcharge
    
    Args:
        rows: List of row dictionaries
        surcharge: Surcharge amount (default 0)
        allow_negative_surcharge: Whether to allow negative surcharge (for discounts)
    
    Returns:
        dict: {total_ht, surcharge, total_ttc, rows_with_totals}
    """
    # Validate surcharge
    surcharge_value = float(surcharge) if surcharge else 0
    if surcharge_value < 0 and not allow_negative_surcharge:
        raise ValueError(f"Surcharge négative non autorisée: {surcharge_value}")
    
    # Calculate total_ligne for each row with rounding
    rows_with_totals = []
    total_ht = 0
    
    for row in rows:
        qte = float(row.get('qte_finale', row.get('quantite', row.get('qte_cmde', 0))) or 0)
        prix = float(row.get('prix_unitaire', row.get('prix', 0)) or 0)
        
        # Skip lines with qte = 0
        if qte == 0:
            continue
        
        # Calculate and round total_ligne to 2 decimal places
        total_ligne = round(qte * prix, 2)
        
        rows_with_totals.append({
            **row,
            'total_ligne': total_ligne
        })
        
        total_ht += total_ligne
    
    # Round total_ht to 2 decimal places
    total_ht = round(total_ht, 2)
    
    # Calculate total_ttc
    total_ttc = round(total_ht + surcharge_value, 2)
    
    return {
        'total_ht': total_ht,
        'surcharge': surcharge_value,
        'total_ttc': total_ttc,
        'rows_with_totals': rows_with_totals
    }


def format_amount(amount):
    """
    Format amount for display in PDF.
    Uses space as thousands separator and 2 decimal places.
    Example: 1234.56 -> "1 234.56"
    """
    return f"${amount:,.2f}".replace(',', ' ')


def generate_po_pdf(
    rows,
    supplier_name,
    po_no,
    date,
    output_path,
    semaine_livraison="",
    payment_terms="",
    of_no="",
    client="AUBAD",
    contact_info=None,
    surcharge=0,
    email="lucie.vautrin.ave@blueline.mg",
    week="W08",
    devise="EUR",
    allow_negative_surcharge=False
):
    """
    Generate PDF using Puppeteer (Node.js)
    
    Args:
        rows: List of row dictionaries with keys: ref, description, couleur, code, qte, unite, prix
        supplier_name: Name of supplier
        po_no: Purchase order number
        date: Date string
        output_path: Path where PDF will be saved
        semaine_livraison: Delivery week (e.g., "S14")
        payment_terms: Payment terms text
        of_no: OF number
        client: Client name
        contact_info: Dict with 'name', 'email', 'address_line1', 'address_line2', 'country' keys
        surcharge: Surcharge amount (default 0)
        email: Company email
        week: Week number (e.g., "W08")
        devise: Currency code (e.g., "USD", "EUR")
        allow_negative_surcharge: Whether to allow negative surcharge (for discounts)
    
    Returns:
        Path to generated PDF
    
    Raises:
        ValueError: If validation fails
    """
    # Validate rows first
    is_valid, errors = validate_rows(rows, allow_negative_surcharge)
    if not is_valid:
        raise ValueError(f"Validation échouée: {'; '.join(errors)}")
    
    # Calculate totals with proper rounding
    totals = calculate_totals(rows, surcharge, allow_negative_surcharge)
    
    # Get project root (parent of po_system)
    project_root = Path(__file__).parent.parent
    template_path = project_root / "templates" / "bon_commande_exact.html"
    node_script = project_root / "pdf_generator.js"
    images_path = project_root / "images"
    
    # Prepare data for the template
    contact_name = contact_info.get('name', '') if contact_info else ''
    contact_email = contact_info.get('email', '') if contact_info else ''
    
    # Format totals for template
    total_str = format_amount(totals['total_ht'])
    surcharge_str = format_amount(totals['surcharge'])
    total_ttc_str = format_amount(totals['total_ttc'])
    
    # Prepare data object with rows including total_ligne
    data = {
        "email": email,
        "date": date,
        "week": week,
        "supplier_name": supplier_name,
        "po_no": po_no,
        "supplier_address_line1": contact_info.get('address_line1', 'Peupliers Avenue') if contact_info else 'Peupliers Avenue',
        "of_no": of_no,
        "supplier_address_line2": contact_info.get('address_line2', '11123 Pointe aux Sables') if contact_info else '11123 Pointe aux Sables',
        "devise": "EUR" if devise == "EUR" else "USD",
        "supplier_country": contact_info.get('country', 'REP. OF MAURITIUS') if contact_info else 'REP. OF MAURITIUS',
        "client": client,
        "contact_name": contact_name,
        "contact_email": contact_email,
        "delivery_date": semaine_livraison or "S__",
        "payment_terms": payment_terms or "50% à la commande 50% avant livraison",
        "validation_text": "Dept. Achat NLM Le :",
        "approver_name": "Eliane RASOLOMANGA",
        "surcharge": surcharge_str,
        "total": total_str,
        "total_ttc": total_ttc_str,
        "images_path": quote(str(images_path), safe='/'),  # URL-encode path for Windows compatibility
        "rows": [
            {
                "ref": str(r.get('reference_matiere', r.get('ref', ''))) if r.get('reference_matiere', r.get('ref', '')) else '',
                "description": str(r.get('description', '')) if r.get('description', '') else '',
                "couleur": str(r.get('couleur', '')) if r.get('couleur', '') else '',
                "code": str(r.get('code_couleur', r.get('code', ''))) if r.get('code_couleur', r.get('code', '')) and str(r.get('code_couleur', r.get('code', ''))) != 'nan' else '',
                "qte": float(r.get('qte_finale', r.get('quantite', r.get('qte_cmde', 0)))) if r.get('qte_finale', r.get('quantite', r.get('qte_cmde', 0))) else 0,
                "unite": str(r.get('unite', 'KG')) if r.get('unite', 'KG') else 'KG',
                "prix": float(r.get('prix_unitaire', r.get('prix', 0))) if r.get('prix_unitaire', r.get('prix', 0)) else 0.0,
                "total_ligne": float(r.get('total_ligne', 0)) if r.get('total_ligne', 0) else 0.0
            }
            for r in totals['rows_with_totals']
        ]
    }
    
    # Create output directory
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Call Node.js script
    cmd = [
        "node",
        str(node_script),
        str(template_path),
        output_path,
        json.dumps(data)
    ]
    
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=str(project_root)
    )
    
    if result.returncode != 0:
        raise Exception(f"PDF generation failed: {result.stderr}")
    
    return output_path


def generate_supplier_folder(year, supplier_name):
    """Generate folder path for supplier"""
    safe_name = ''.join(c if c.isalnum() or c == '_' else '_' for c in supplier_name)
    return f"output/PO/{year}/{safe_name}.pdf"


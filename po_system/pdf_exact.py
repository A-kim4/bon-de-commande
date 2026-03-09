"""
Générateur PDF pixel-perfect basé sur le template BC 001 RT KNITS.pdf
Coordonnées exactes extraites du template original
"""
import io
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PyPDF2 import PdfReader, PdfWriter
from PIL import Image
import os


# A4 dimensions in points (1mm = 2.834645669 points)
PAGE_WIDTH = 595.2
PAGE_HEIGHT = 841.8

# Company info (from template)
COMPANY_NAME = "L'AVENIR SARL"
COMPANY_ADDRESS = "LOT IVF 24 Fitroafana Ivato - BP 77"
COMPANY_CITY = "105 Antananarivo –MADAGASCAR"
COMPANY_PHONE = "T: +261 32 11 349 12"
COMPANY_EMAIL = "E-mail: lucie.vautrin.ave@blueline.mg"

# Billing info (from template bottom)
BILLING_INFO = {
    'name': "SARL L'avènir",
    'address': "LOT IVF 24   Fitroafana\nIVATO 105 ANTANANARIVO\nMADAGASCAR",
    'nif': "NUMERO NIF 3 000 005 361",
    'stat': "NUMERO STAT 13922 11 1999 0 00136",
    'rcs': "NUMERO RCS199B00738"
}

# Table column positions (from template analysis)
TABLE_COLS = {
    'num': 33.1,
    'ref': 74.9,
    'couleur': 232.0,
    'code': 309.5,
    'qte': 359.0,
    'unite': 410.2,
    'prix': 468.2,
    'total': 531.1
}

# Table header Y position
TABLE_HEADER_Y = 240.7
TABLE_ROW_HEIGHT = 17.2


def _fitz_to_rl(x, y, page_height=PAGE_HEIGHT):
    """Convert coordinate from PDF (origin top-left, y downwards) to ReportLab"""
    return x, page_height - y


def draw_company_header(c, page_w, page_h):
    """Draw the company header (L'AVENIR SARL)"""
    # Company name - positioned at x=153.9, y=12.0 (from template)
    c.setFont('Helvetica-Bold', 12)
    name_x, name_y = _fitz_to_rl(153.9, 12.0, page_h)
    c.drawString(name_x, name_y, COMPANY_NAME)
    
    # Address
    c.setFont('Helvetica', 8)
    addr_x, addr_y = _fitz_to_rl(153.9, 24.3, page_h)
    c.drawString(addr_x, addr_y, COMPANY_ADDRESS)
    
    # City
    city_x, city_y = _fitz_to_rl(153.9, 36.6, page_h)
    c.drawString(city_x, city_y, COMPANY_CITY)
    
    # Phone
    phone_x, phone_y = _fitz_to_rl(153.9, 48.9, page_h)
    c.drawString(phone_x, phone_y, COMPANY_PHONE)
    
    # Email
    email_x, email_y = _fitz_to_rl(153.9, 63.5, page_h)
    c.drawString(email_x, email_y, COMPANY_EMAIL)


def draw_title(c, page_h):
    """Draw the main title 'BON DE COMMANDE / PURCHASE ORDER SHEET'"""
    c.setFont('Helvetica-Bold', 14)
    title_x, title_y = _fitz_to_rl(205.3, 95.1, page_h)
    c.drawString(title_x, title_y, "BON DE COMMANDE / PURCHASE ORDER SHEET")


def draw_supplier_info(c, supplier_name, contact_info, page_h):
    """Draw supplier information block"""
    # "Fournisseur / Supplier" label
    c.setFont('Helvetica', 9)
    label_x, label_y = _fitz_to_rl(21.5, 123.2, page_h)
    c.drawString(label_x, label_y, "Fournisseur / Supplier")
    
    # Supplier name (e.g., RT KNITS)
    c.setFont('Helvetica-Bold', 10)
    name_x, name_y = _fitz_to_rl(21.5, 138.5, page_h)
    c.drawString(name_x, name_y, str(supplier_name))
    
    # Contact info
    if contact_info:
        c.setFont('Helvetica', 8)
        att_x, att_y = _fitz_to_rl(21.5, 193.0, page_h)
        c.drawString(att_x, att_y, "A l'attention de / To the Attention of")
        
        name_contact_x, name_contact_y = _fitz_to_rl(52.0, 206.5, page_h)
        c.drawString(name_contact_x, name_contact_y, contact_info.get('name', ''))
        
        email_x, email_y = _fitz_to_rl(35.8, 221.4, page_h)
        c.drawString(email_x, email_y, contact_info.get('email', ''))


def draw_client_info(c, client_name, of_no, page_h):
    """Draw client information"""
    # Address
    c.setFont('Helvetica', 9)
    addr_x, addr_y = _fitz_to_rl(21.5, 152.0, page_h)
    c.drawString(addr_x, addr_y, "Peupliers Avenue")
    
    addr2_x, addr2_y = _fitz_to_rl(39.7, 165.6, page_h)
    c.drawString(addr2_x, addr2_y, "Pointe aux Sables")
    
    country_x, country_y = _fitz_to_rl(41.8, 179.3, page_h)
    c.drawString(country_x, country_y, "REP. OF MAURITIUS")
    
    # OF No
    c.setFont('Helvetica', 9)
    of_x, of_y = _fitz_to_rl(408.4, 152.1, page_h)
    c.drawString(of_x, of_y, "OF No:")
    c.drawString(of_x + 35, of_y, str(of_no) if of_no else "11123")
    
    # Devise
    curr_x, curr_y = _fitz_to_rl(408.4, 165.8, page_h)
    c.drawString(curr_x, curr_y, "Devise / Currency: USD")
    
    # Client
    client_x, client_y = _fitz_to_rl(408.4, 179.4, page_h)
    c.drawString(client_x, client_y, "Client :")
    c.drawString(client_x + 40, client_y, str(client_name) if client_name else "SB")


def draw_po_info(c, po_no, date, semaine, page_h):
    """Draw PO number, date and week"""
    # "Date:" label
    c.setFont('Helvetica', 9)
    date_label_x, date_label_y = _fitz_to_rl(446.2, 123.1, page_h)
    c.drawString(date_label_x, date_label_y, "Date:")
    
    # Date value
    c.drawString(date_label_x + 30, date_label_y, date)
    
    # Week (W08)
    week_x, week_y = _fitz_to_rl(522.9, 123.1, page_h)
    c.drawString(week_x, week_y, str(semaine) if semaine else "W01")
    
    # "PO No :" label
    c.setFont('Helvetica-Bold', 9)
    po_label_x, po_label_y = _fitz_to_rl(438.5, 138.5, page_h)
    c.drawString(po_label_x, po_label_y, "PO No :")
    
    # PO number (PO/2026/001 RTK)
    po_x, po_y = _fitz_to_rl(465.4, 138.5, page_h)
    c.drawString(po_x, po_y, str(po_no))


def draw_table_header(c, page_h):
    """Draw the table header"""
    # Column headers with positions from template
    c.setFont('Helvetica-Bold', 7)
    
    # N°
    x, y = _fitz_to_rl(TABLE_COLS['num'], TABLE_HEADER_Y, page_h)
    c.drawString(x, y, "N°")
    
    # REF
    x, y = _fitz_to_rl(TABLE_COLS['ref'], TABLE_HEADER_Y, page_h)
    c.drawString(x, y, "REF")
    
    # COULEUR / COLOR
    x, y = _fitz_to_rl(TABLE_COLS['couleur'] - 10, TABLE_HEADER_Y - 5, page_h)
    c.drawString(x, y, "COULEUR/")
    x, y = _fitz_to_rl(TABLE_COLS['couleur'], TABLE_HEADER_Y + 5, page_h)
    c.drawString(x, y, "COLOR")
    
    # CODE
    x, y = _fitz_to_rl(TABLE_COLS['code'], TABLE_HEADER_Y, page_h)
    c.drawString(x, y, "CODE")
    
    # QTE CMDE / QTY ORDER
    x, y = _fitz_to_rl(TABLE_COLS['qte'] - 10, TABLE_HEADER_Y - 5, page_h)
    c.drawString(x, y, "QTE CMDE")
    x, y = _fitz_to_rl(TABLE_COLS['qte'], TABLE_HEADER_Y + 5, page_h)
    c.drawString(x, y, "/ QTY ORDER")
    
    # UNITE / UNIT
    x, y = _fitz_to_rl(TABLE_COLS['unite'], TABLE_HEADER_Y, page_h)
    c.drawString(x, y, "UNITE/")
    x, y = _fitz_to_rl(TABLE_COLS['unite'] + 27, TABLE_HEADER_Y, page_h)
    c.drawString(x, y, "UNIT")
    
    # PRIX UN. / UNIT PRICE
    x, y = _fitz_to_rl(TABLE_COLS['prix'] - 10, TABLE_HEADER_Y - 5, page_h)
    c.drawString(x, y, "PRIX UN./")
    x, y = _fitz_to_rl(TABLE_COLS['prix'] - 5, TABLE_HEADER_Y + 5, page_h)
    c.drawString(x, y, "UNIT PRICE")
    
    # TOTAL
    x, y = _fitz_to_rl(TABLE_COLS['total'], TABLE_HEADER_Y, page_h)
    c.drawString(x, y, "TOTAL")
    
    # Description header
    c.setFont('Helvetica', 7)
    x, y = _fitz_to_rl(137.8, 240.2, page_h)
    c.drawString(x, y, "DESCRIPTION")


def draw_table_rows(c, rows, start_y, page_h, max_rows_per_page=18):
    """Draw table rows and return final Y position"""
    c.setFont('Helvetica', 8)
    current_y = start_y - TABLE_ROW_HEIGHT
    
    for r_i, r in enumerate(rows):
        if r_i >= max_rows_per_page:
            break
            
        row_y = current_y - (r_i * TABLE_ROW_HEIGHT)
        
        # N°
        x, y = _fitz_to_rl(TABLE_COLS['num'], row_y, page_h)
        c.drawString(x, y, str(r_i + 1))
        
        # REF
        ref = str(r.get('reference_matiere', r.get('ref', '')))
        x, y = _fitz_to_rl(TABLE_COLS['ref'], row_y, page_h)
        c.drawString(x, y, ref[:20])
        
        # Description (in DESCRIPTION column)
        desc = str(r.get('description', ''))
        x, y = _fitz_to_rl(115.2, row_y + 3, page_h)
        c.drawString(x, y, desc[:35])
        
        # COULEUR
        couleur = str(r.get('couleur', ''))
        x, y = _fitz_to_rl(TABLE_COLS['couleur'], row_y, page_h)
        c.drawString(x, y, couleur[:15])
        
        # CODE
        code = str(r.get('code_couleur', r.get('code', '')))
        x, y = _fitz_to_rl(TABLE_COLS['code'], row_y, page_h)
        c.drawString(x, y, code[:12])
        
        # QTE
        qty = r.get('qte_finale', r.get('quantite', r.get('qte_cmde', 0)))
        qty_str = f"{float(qty):.2f}".replace('.', ',')
        x, y = _fitz_to_rl(TABLE_COLS['qte'] + 10, row_y, page_h)
        c.drawRightString(x + 40, y, qty_str)
        
        # UNITE
        unite = str(r.get('unite', 'KG'))
        x, y = _fitz_to_rl(TABLE_COLS['unite'], row_y, page_h)
        c.drawString(x, y, unite)
        
        # PRIX
        prix = float(r.get('prix_unitaire', 0))
        prix_str = f"${prix:.2f}"
        x, y = _fitz_to_rl(TABLE_COLS['prix'] + 20, row_y, page_h)
        c.drawRightString(x + 20, y, prix_str)
        
        # TOTAL
        total = float(qty) * prix
        total_str = f"${total:,.2f}".replace(',', ' ')
        x, y = _fitz_to_rl(TABLE_COLS['total'] + 10, row_y, page_h)
        c.drawRightString(x + 30, y, total_str)
    
    rows_drawn = min(len(rows), max_rows_per_page)
    return start_y - (rows_drawn * TABLE_ROW_HEIGHT)


def draw_totals(c, total_ht, surcharge, total_ttc, page_h):
    """Draw totals section"""
    c.setFont('Helvetica-Bold', 8)
    
    # Calculate positions from template
    # TOTAL at x=408.1, y=430.4
    # Value at x=539.0, y=427.9
    
    # TOTAL
    x, y = _fitz_to_rl(408.1, 430.4, page_h)
    c.drawString(x, y, "TOTAL")
    
    total_str = f"${total_ht:,.2f}".replace(',', ' ')
    x, y = _fitz_to_rl(539.0, 427.9, page_h)
    c.drawRightString(x + 30, y, total_str)
    
    # SURCHARGE
    x, y = _fitz_to_rl(408.1, 440.6, page_h)
    c.drawString(x, y, "SURCHARGE")
    
    surcharge_str = f"${surcharge:,.2f}".replace(',', ' ')
    x, y = _fitz_to_rl(556.5, 440.7, page_h)
    c.drawRightString(x + 20, y, surcharge_str)
    
    # TOTAL TTC
    x, y = _fitz_to_rl(408.1, 450.8, page_h)
    c.drawString(x, y, "TOTAL TTC")
    
    ttc_str = f"${total_ttc:,.2f}".replace(',', ' ')
    x, y = _fitz_to_rl(539.0, 451.0, page_h)
    c.drawRightString(x + 30, y, ttc_str)


def draw_delivery_info(c, semaine_livraison, payment_terms, page_h):
    """Draw delivery date and payment terms"""
    c.setFont('Helvetica', 9)
    
    # Date Livraison
    x, y = _fitz_to_rl(21.3, 516.8, page_h)
    c.drawString(x, y, "Date Livraison / Date of delivery          :")
    
    x, y = _fitz_to_rl(169.1, 516.8, page_h)
    c.drawString(x, y, str(semaine_livraison) if semaine_livraison else "S__")
    
    # Payment Terms
    x, y = _fitz_to_rl(21.3, 531.5, page_h)
    c.drawString(x, y, "Termes de Paiement / Payment Terms :")
    
    x, y = _fitz_to_rl(185.0, 531.5, page_h)
    c.drawString(x, y, str(payment_terms) if payment_terms else "50% à la commande 50% avant livraison")


def draw_notes(c, page_h):
    """Draw the notes section"""
    c.setFont('Helvetica', 7)
    
    notes = [
        "1  Merci d'accuser réception de la présente bon de commande / Thank you to acknowledge receipt of the purchase order.",
        "2  Merci de nous confirmer la date de livraison / Thank you for confirming the delivery date.",
        "3  Délais de retour 48hrs a reception du bon de commande / Thanks to revert back within 48hrs after receipt of the purchase order.",
        "4  Merci de nous communiquer votre RIB pour les besoins du reglement.  Thank you for providing us your IBAN number for the purpose of the settlement."
    ]
    
    y_positions = [721.6, 733.9, 746.2, 758.5]
    
    for note, y_pos in zip(notes, y_positions):
        x, y = _fitz_to_rl(21.3, y_pos, page_h)
        c.drawString(x, y, note)


def draw_billing_block(c, page_h):
    """Draw billing information block"""
    c.setFont('Helvetica', 8)
    
    # "Destinataires final sur les factures..."
    x, y = _fitz_to_rl(218.1, 622.1, page_h)
    c.drawString(x, y, "Destinataires final sur les factures et liste de colisages et Adresse de Facturation")
    
    # Company name
    x, y = _fitz_to_rl(481.7, 622.1, page_h)
    c.drawString(x, y, "SARL L'avenir")
    
    # Address
    x, y = _fitz_to_rl(218.1, 632.0, page_h)
    c.drawString(x, y, "LOT IVF 24   Fitroafana")
    
    x, y = _fitz_to_rl(218.1, 641.9, page_h)
    c.drawString(x, y, "IVATO 105 ANTANANARIVO")
    
    x, y = _fitz_to_rl(218.1, 651.8, page_h)
    c.drawString(x, y, "MADAGASCAR")
    
    # NIF
    x, y = _fitz_to_rl(218.1, 661.7, page_h)
    c.drawString(x, y, "NUMERO NIF 3 000 005 361")
    
    # STAT
    x, y = _fitz_to_rl(218.1, 671.6, page_h)
    c.drawString(x, y, "NUMERO STAT 13922 11 1999 0 00136")
    
    # RCS
    x, y = _fitz_to_rl(218.1, 681.5, page_h)
    c.drawString(x, y, "NUMERO RCS199B00738")


def draw_validation(c, page_h):
    """Draw validation section"""
    c.setFont('Helvetica', 9)
    
    # Validation de la Direction
    x, y = _fitz_to_rl(21.3, 557.4, page_h)
    c.drawString(x, y, "Validation de la Direction :")
    
    # Dept. Achat NLM
    x, y = _fitz_to_rl(385.6, 557.3, page_h)
    c.drawString(x, y, "Dept. Achat NLM Le :")
    
    # Eliane RASOLOMANGA
    x, y = _fitz_to_rl(460.6, 574.6, page_h)
    c.drawString(x, y, "Eliane RASOLOMANGA")
    
    # Approbation Responsable
    x, y = _fitz_to_rl(355.8, 575.0, page_h)
    c.drawString(x, y, "Approbation Responsable :")
    
    # Note
    x, y = _fitz_to_rl(21.3, 598.9, page_h)
    c.drawString(x, y, "Note  :")


def draw_footer_company(c, page_h):
    """Draw footer company info"""
    c.setFont('Helvetica', 7)
    
    x, y = _fitz_to_rl(287.1, 784.0, page_h)
    c.drawString(x, y, "L'AVENIR SARL, FILIALE DE")
    
    # Delivery address
    x, y = _fitz_to_rl(21.3, 609.3, page_h)
    c.drawString(x, y, "Ci dessous l'adresse à prendre en consideration pour livraison :")
    
    x, y = _fitz_to_rl(26.5, 644.3, page_h)
    c.drawString(x, y, "Le mode  de livraison vous sera communicator des que vous")
    
    x, y = _fitz_to_rl(41.2, 654.2, page_h)
    c.drawString(x, y, "nous aviser le poids et volume de la marchandise /")
    
    x, y = _fitz_to_rl(25.5, 664.1, page_h)
    c.drawString(x, y, "Shipment mode will be communicated to you as soon as you")
    
    x, y = _fitz_to_rl(48.0, 674.0, page_h)
    c.drawString(x, y, "notify us the weight and volume of the goods.")


def create_pixel_perfect_pdf(
    rows,
    supplier_name,
    po_no,
    date,
    semaine_livraison="",
    payment_terms="",
    of_no="",
    client="SB",
    contact_info=None,
    surcharge=0,
    page_size=(PAGE_WIDTH, PAGE_HEIGHT)
):
    """Create a complete pixel-perfect PDF matching the template exactly"""
    
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=page_size)
    page_w, page_h = page_size
    
    # Calculate totals
    total_ht = 0
    for r in rows:
        qty = r.get('qte_finale', r.get('quantite', r.get('qte_cmde', 0)))
        prix = float(r.get('prix_unitaire', 0))
        total_ht += float(qty) * prix
    
    total_ttc = total_ht + surcharge
    
    # Draw all sections
    draw_company_header(c, page_w, page_h)
    draw_title(c, page_h)
    draw_client_info(c, client, of_no, page_h)
    draw_supplier_info(c, supplier_name, contact_info or {}, page_h)
    draw_po_info(c, po_no, date, semaine_livraison, page_h)
    draw_table_header(c, page_h)
    draw_table_rows(c, rows, TABLE_HEADER_Y, page_h)
    draw_totals(c, total_ht, surcharge, total_ttc, page_h)
    draw_delivery_info(c, semaine_livraison, payment_terms, page_h)
    draw_notes(c, page_h)
    draw_validation(c, page_h)
    draw_billing_block(c, page_h)
    draw_footer_company(c, page_h)
    
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()


def generate_po_pdf(
    rows,
    supplier_name,
    po_no,
    date,
    output_path,
    semaine_livraison="",
    payment_terms="",
    of_no="",
    client="SB",
    contact_info=None,
    surcharge=0
):
    """Generate and save the PDF"""
    pdf_bytes = create_pixel_perfect_pdf(
        rows=rows,
        supplier_name=supplier_name,
        po_no=po_no,
        date=date,
        semaine_livraison=semaine_livraison,
        payment_terms=payment_terms,
        of_no=of_no,
        client=client,
        contact_info=contact_info,
        surcharge=surcharge
    )
    
    # Create output directory
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Write PDF
    with open(output_path, 'wb') as f:
        f.write(pdf_bytes)
    
    return output_path


def generate_supplier_folder(year, supplier_name):
    """Generate folder path for supplier"""
    safe_name = ''.join(c if c.isalnum() or c == '_' else '_' for c in supplier_name)
    return f"output/PO/{year}/{safe_name}.pdf"


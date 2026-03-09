"""
PDF Generator v2 - Uses images extracted from template for exact visual reproduction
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


def _fitz_to_rl(x, y, page_height=PAGE_HEIGHT):
    """Convert coordinate from PDF (origin top-left, y downwards) to ReportLab"""
    return x, page_height - y


def create_pdf_with_images(
    rows, 
    supplier_name, 
    supplier_info, 
    po_info, 
    images_folder,
    page_size=(PAGE_WIDTH, PAGE_HEIGHT)
):
    """
    Create a complete PDF using extracted images as background and overlay text/table.
    
    Args:
        rows: List of row data dicts
        supplier_name: Name of the supplier
        supplier_info: Dict with supplier details (lines, address, etc.)
        po_info: Dict with PO info (po_no, date)
        images_folder: Path to folder containing extracted template images
        page_size: Tuple of (width, height) in points
    
    Returns:
        bytes: PDF content
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=page_size)
    page_w, page_h = page_size
    
    # Draw background images from extracted template (layers)
    # These should be placed in order to recreate the full template
    _draw_template_background(c, images_folder, page_w, page_h)
    
    # Draw supplier block
    _draw_supplier_block(c, supplier_name, supplier_info, page_h)
    
    # Draw PO info (number and date)
    _draw_po_info(c, po_info, page_h)
    
    # Draw table header
    table_y = _draw_table_header(c, page_h)
    
    # Draw rows
    table_y = _draw_table_rows(c, rows, table_y, page_h)
    
    # Draw totals
    _draw_totals(c, rows, page_h)
    
    # Save PDF
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()


def _draw_template_background(c, images_folder, page_w, page_h):
    """Draw the template background using extracted images"""
    images_folder = Path(images_folder)
    
    # Look for extracted images (img_0_35.png to img_0_38.png)
    # These represent different layers of the template
    template_images = sorted(images_folder.glob("img_0_*.png"))
    
    for img_path in template_images:
        try:
            img = Image.open(img_path)
            img_w, img_h = img.size
            
            # Scale image to fit page while maintaining aspect ratio
            scale = min(page_w / img_w, page_h / img_h)
            draw_w = img_w * scale
            draw_h = img_h * scale
            
            # Center the image
            x = (page_w - draw_w) / 2
            y = (page_h - draw_h) / 2
            
            c.drawImage(str(img_path), x, y, width=draw_w, height=draw_h, mask='auto')
        except Exception as e:
            print(f"Warning: Could not load image {img_path}: {e}")


def _draw_supplier_block(c, supplier_name, supplier_info, page_h):
    """Draw supplier information block"""
    # Position based on template coordinates
    sup_x, sup_y = _fitz_to_rl(21.5, 138.52456665039062, page_h)
    
    # Supplier name (bold)
    c.setFont('Helvetica-Bold', 10)
    c.drawString(sup_x, sup_y, str(supplier_name))
    
    # Supplier details
    c.setFont('Helvetica', 9)
    lines = supplier_info.get('lines', [])
    for i, line in enumerate(lines):
        c.drawString(sup_x, sup_y - 14 * (i + 1), str(line))


def _draw_po_info(c, po_info, page_h):
    """Draw PO number and date"""
    # Date position
    date_x, date_y = _fitz_to_rl(446.17999267578125, 123.12460327148438, page_h)
    c.setFont('Helvetica', 9)
    c.drawString(date_x, date_y, str(po_info.get('date', '')))
    
    # PO number position
    po_x, po_y = _fitz_to_rl(465.3800048828125, 138.52456665039062, page_h)
    c.setFont('Helvetica-Bold', 9)
    c.drawString(po_x, po_y, str(po_info.get('po_no', '')))


def _draw_table_header(c, page_h):
    """Draw table header and return the Y position below header"""
    # Header Y position (bottom of header area)
    table_y = _fitz_to_rl(33.1, 240.6592559814453, page_h)[1]
    
    # Column X positions
    cols = [33.1, 74.9, 232.02, 359.05, 468.17, 531.08]
    
    # Headers
    c.setFont('Helvetica-Bold', 8)
    headers = [
        'N° REF',
        'COULEUR / COLOR',
        'CODE',
        'QTE CMDE / QTY ORDER',
        'UNITE / UNIT',
        'PRIX UN. / UNIT PRICE'
    ]
    
    for i, h in enumerate(headers):
        c.drawString(cols[i], table_y, h)
    
    return table_y


def _draw_table_rows(c, rows, table_y, page_h):
    """Draw table rows and return final Y position"""
    c.setFont('Helvetica', 8)
    row_spacing = 14
    
    # Column positions
    cols = [33.1, 74.9, 232.02, 359.05, 468.17, 531.08]
    
    for r_i, r in enumerate(rows):
        ry = table_y - row_spacing * (r_i + 1)
        
        # Reference
        ref = str(r.get('reference_matiere', r.get('reference', '')))
        c.drawString(cols[0], ry, ref[:30])  # Truncate if too long
        
        # Color
        couleur = str(r.get('couleur', r.get('Coloris', '')))
        c.drawString(cols[1], ry, couleur[:30])
        
        # Code
        code = str(r.get('code_couleur', r.get('code', '')))
        c.drawString(cols[2], ry, code[:15])
        
        # Quantity
        qty = r.get('quantite', r.get('QTE', 0))
        c.drawRightString(cols[3] + 40, ry, str(int(qty)) if qty else '0')
        
        # Unit
        unite = str(r.get('unite', 'pcs'))
        c.drawString(cols[4], ry, unite)
        
        # Price
        price = r.get('prix_unitaire', r.get('price', 0))
        c.drawRightString(cols[5] + 40, ry, f"{float(price):.2f}")
    
    return table_y - row_spacing * (len(rows) + 1)


def _draw_totals(c, rows, page_h):
    """Draw totals section"""
    # Calculate total
    total_value = 0
    for r in rows:
        qty = r.get('quantite', 0)
        price = r.get('prix_unitaire', 0)
        total_value += float(qty) * float(price)
    
    surcharge = 0  # Default surcharge
    
    # Positions for totals
    tot_label_x, tot_label_y = _fitz_to_rl(408.1499938964844, 430.3893127441406, page_h)
    tot_val_x, tot_val_y = _fitz_to_rl(538.97998046875, 427.8893127441406, page_h)
    
    surcharge_label_x, surcharge_label_y = _fitz_to_rl(408.1499938964844, 440.58929443359375, page_h)
    surcharge_val_x, surcharge_val_y = _fitz_to_rl(556.469970703125, 440.6893005371094, page_h)
    
    tot_ttc_label_x, tot_ttc_label_y = _fitz_to_rl(408.1499938964844, 450.789306640625, page_h)
    tot_ttc_val_x, tot_ttc_val_y = _fitz_to_rl(538.97998046875, 450.9892883300781, page_h)
    
    c.setFont('Helvetica', 8)
    
    # TOTAL HT
    c.drawString(tot_label_x, tot_label_y, 'TOTAL')
    c.drawRightString(tot_val_x, tot_val_y, f"${total_value:,.2f}")
    
    # SURCHARGE
    c.drawString(surcharge_label_x, surcharge_label_y, 'SURCHARGE')
    c.drawRightString(surcharge_val_x, surcharge_val_y, f"${surcharge:,.2f}")
    
    # TOTAL TTC
    tot_ttc = total_value + surcharge
    c.drawString(tot_ttc_label_x, tot_ttc_label_y, 'TOTAL TTC')
    c.drawRightString(tot_ttc_val_x, tot_ttc_val_y, f"${tot_ttc:,.2f}")


def merge_with_template(template_pdf_path, overlay_bytes, out_pdf_path):
    """Merge overlay with PDF template"""
    reader = PdfReader(str(template_pdf_path))
    overlay = PdfReader(io.BytesIO(overlay_bytes))
    writer = PdfWriter()
    
    template_page = reader.pages[0]
    overlay_page = overlay.pages[0]
    template_page.merge_page(overlay_page)
    writer.add_page(template_page)
    
    Path(out_pdf_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_pdf_path, 'wb') as f:
        writer.write(f)


def generate_po_pdf(
    rows,
    supplier_name,
    supplier_info,
    po_info,
    images_folder,
    output_path,
    use_template=True,
    template_pdf_path=None
):
    """Generate a complete PO PDF"""
    
    # Create overlay with images
    overlay_bytes = create_pdf_with_images(
        rows=rows,
        supplier_name=supplier_name,
        supplier_info=supplier_info,
        po_info=po_info,
        images_folder=images_folder
    )
    
    if use_template and template_pdf_path and Path(template_pdf_path).exists():
        # Merge with template
        merge_with_template(template_pdf_path, overlay_bytes, output_path)
    else:
        # Save directly as standalone PDF
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(overlay_bytes)
    
    return output_path


import io
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from PyPDF2 import PdfReader, PdfWriter
from reportlab.lib.units import mm
import json


def _fitz_to_rl(x, y, page_height=841.8):
    # convert coordinate from PDF (origin top-left, y downwards) to ReportLab
    return x, page_height - y


def create_overlay(rows, supplier_block, po_info, page_size=(595.2, 841.8), config_path=None):
    """Create a PDF overlay (bytes) with superposed text/table using exact
    coordinates measured from the BC 001 RT KNITS.pdf template.
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=page_size)
    page_h = page_size[1]

    # -- header title (already part of template, but we might not need to redraw) --
    # c.setFont('Helvetica-Bold', 14)
    # title_x, title_y = _fitz_to_rl(205.33, 95.1393, page_h)
    # c.drawString(title_x, title_y, po_info.get('title',''))

    # supplier block start position (first line after label)
    sup_x, sup_y = _fitz_to_rl(21.5, 138.52456665039062, page_h)
    c.setFont('Helvetica-Bold', 10)
    # first line is supplier name
    c.drawString(sup_x, sup_y, supplier_block.get('name',''))
    c.setFont('Helvetica', 9)
    for i, line in enumerate(supplier_block.get('lines', [])):
        # approximate 12 units vertical spacing
        c.drawString(sup_x, sup_y - 14*(i+1), line)

    # PO info coordinates
    date_x, date_y = _fitz_to_rl(446.17999267578125, 123.12460327148438, page_h)
    po_x, po_y = _fitz_to_rl(465.3800048828125, 138.52456665039062, page_h)
    c.setFont('Helvetica', 9)
    c.drawString(date_x, date_y, po_info.get('date',''))
    c.setFont('Helvetica-Bold', 9)
    c.drawString(po_x, po_y, po_info.get('po_no',''))

    # table header using exact x positions
    table_y = _fitz_to_rl(33.1, 240.6592559814453, page_h)[1]
    cols = [33.1, 74.9, 232.02, 359.05, 468.17, 531.08]
    cols = [x for x in cols]
    c.setFont('Helvetica-Bold', 8)
    headers = ['N° REF','COULEUR / COLOR','CODE','QTE CMDE / QTY ORDER','UNITE / UNIT','PRIX UN. / UNIT PRICE']
    for i, h in enumerate(headers):
        c.drawString(cols[i], table_y, h)

    # write rows
    c.setFont('Helvetica', 8)
    row_spacing = 14
    total_value = 0
    for r_i, r in enumerate(rows):
        ry = table_y - row_spacing*(r_i+1)
        c.drawString(cols[0], ry, str(r.get('Référence matière', r.get('REF',''))))
        c.drawString(cols[1], ry, str(r.get('Coloris', r.get('COULEUR',''))))
        c.drawString(cols[2], ry, str(r.get('Code couleur', r.get('CODE',''))))
        qty = int(r.get('Quantité finale à commander', r.get('QTE',0)))
        c.drawRightString(cols[3]+40, ry, str(qty))
        c.drawString(cols[4], ry, str(r.get('Unité', 'pcs')))
        price = r.get('Prix unitaire', r.get('PRIX',0))
        c.drawRightString(cols[5]+40, ry, str(price))
        try:
            total_value += qty * float(price)
        except Exception:
            pass

    # totals block
    # coordinates from measured positions
    tot_label_x, tot_label_y = _fitz_to_rl(408.1499938964844, 430.3893127441406, page_h)
    tot_val_x, tot_val_y = _fitz_to_rl(538.97998046875, 427.8893127441406, page_h)
    surcharge_label_x, surcharge_label_y = _fitz_to_rl(408.1499938964844, 440.58929443359375, page_h)
    surcharge_val_x, surcharge_val_y = _fitz_to_rl(556.469970703125, 440.6893005371094, page_h)
    tot_ttc_label_x, tot_ttc_label_y = _fitz_to_rl(408.1499938964844, 450.789306640625, page_h)
    tot_ttc_val_x, tot_ttc_val_y = _fitz_to_rl(538.97998046875, 450.9892883300781, page_h)

    c.setFont('Helvetica', 8)
    c.drawString(tot_label_x, tot_label_y, 'TOTAL')
    c.drawRightString(tot_val_x, tot_val_y, f"${total_value:,.2f}")
    c.drawString(surcharge_label_x, surcharge_label_y, 'SURCHARGE')
    c.drawRightString(surcharge_val_x, surcharge_val_y, '$0.00')
    c.drawString(tot_ttc_label_x, tot_ttc_label_y, 'TOTAL TTC')
    c.drawRightString(tot_ttc_val_x, tot_ttc_val_y, f"${total_value:,.2f}")

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()


def merge_with_template(template_pdf_path, overlay_bytes, out_pdf_path):
    reader = PdfReader(str(template_pdf_path))
    overlay = PdfReader(io.BytesIO(overlay_bytes))
    writer = PdfWriter()
    template_page = reader.pages[0]
    overlay_page = overlay.pages[0]
    template_page.merge_page(overlay_page)
    writer.add_page(template_page)
    with open(out_pdf_path, 'wb') as f:
        writer.write(f)


def generate_po_for_supplier(template_pdf, out_path, supplier_name, rows, po_info, config_path=None):
    # create overlay
    overlay = create_overlay(rows, supplier_block={'name':supplier_name,'lines':[]}, po_info=po_info, config_path=config_path)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    merge_with_template(template_pdf, overlay, out_path)

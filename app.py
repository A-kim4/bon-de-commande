"""
Flask Web Application for Bon de Commande Management
Complete REST API with all endpoints
"""
import os
import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, send_file, flash, jsonify
from werkzeug.utils import secure_filename
from pathlib import Path
import config
from models import init_db
from database import (
    get_all_bons_commande, get_bon_commande_by_id, 
    get_fournisseur_by_nom, create_fournisseur, get_all_fournisseurs,
    update_bon_commande_statut, delete_bon_commande,
    create_import_record, get_all_imports, get_import_by_id,
    create_items, get_items_by_import, get_all_items,
    create_bon_commande, get_lignes_for_bc, get_audit_trail,
    get_next_po_number, update_bc_surcharge, update_bc_ligne,
    update_bon_commande, search_bons_commande, get_fournisseur_by_id,
    get_bons_commande_by_fournisseur, get_or_create_fournisseur_with_code,
    get_next_po_number_for_supplier, get_supplier_output_path,
    create_bon_commande_with_failed_status
)
from po_system.excel_loader import (
    extract_rows_for_db, 
    group_by_fournisseur,
    check_excel_has_a_commander_column
)
from po_system.bc_excel_loader import import_bc_from_excel
from po_system.puppeteer_generator import generate_po_pdf, generate_supplier_folder


# Initialize Flask app
app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = config.OUTPUT_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Allowed extensions
ALLOWED_EXTENSIONS = {'xlsx', 'xls'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def init_app():
    """Initialize the application"""
    # Create database
    init_db()
    # Create necessary directories
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(config.OUTPUT_FOLDER, exist_ok=True)
    # Create PO output directories
    os.makedirs(os.path.join(config.OUTPUT_FOLDER, 'PO'), exist_ok=True)


# ==================== ROUTES ====================

@app.route('/')
def index():
    """Home page - list all POs"""
    # Get filter parameters
    statut = request.args.get('statut')
    fournisseur_id = request.args.get('fournisseur_id')
    
    if statut or fournisseur_id:
        bons_commande = search_bons_commande(
            statut=statut,
            fournisseur_id=int(fournisseur_id) if fournisseur_id else None
        )
    else:
        bons_commande = get_all_bons_commande()
    
    fournisseurs = get_all_fournisseurs()
    return render_template('index.html', 
                          bons_commande=bons_commande, 
                          fournisseurs=fournisseurs,
                          current_statut=statut,
                          current_fournisseur=fournisseur_id)


@app.route('/upload', methods=['GET', 'POST'])
def upload():
    """Upload Excel files and process them"""
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected', 'error')
            return redirect(request.url)
        
        files = request.files.getlist('file')
        if not files or all(f.filename == '' for f in files):
            flash('No files selected', 'error')
            return redirect(request.url)
        
        all_records = []
        file_names = []
        
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                file_names.append(filename)
                
                # Extract data from Excel
                records = extract_rows_for_db([filepath])
                all_records.extend(records)
        
        if all_records:
            # Group by supplier
            grouped = group_by_fournisseur(all_records)
            
            # Generate POs for each supplier
            po_count = 0
            current_year = datetime.now().year
            
            for supplier_name, rows in grouped.items():
                # Get supplier contact info from first row (all rows belong to same supplier)
                supplier_email = rows[0].get('fournisseur_email', '') if rows else ''
                supplier_telephone = rows[0].get('fournisseur_telephone', '') if rows else ''
                supplier_adresse = rows[0].get('fournisseur_adresse', '') if rows else ''
                supplier_pays = rows[0].get('fournisseur_pays', '') if rows else ''
                
                # Create or get supplier with code and contact info
                fournisseur = get_or_create_fournisseur_with_code(
                    supplier_name, 
                    email=supplier_email,
                    telephone=supplier_telephone,
                    adresse=supplier_adresse,
                    pays=supplier_pays
                )
                
                # Get supplier ID
                fournisseur_id = fournisseur.id
                code_fournisseur = fournisseur.code_fournisseur or 'UNKNOWN'
                
                # Get sheet name from first row
                sheet_name = rows[0].get('_sheet', 'UNKNOWN') if rows else 'UNKNOWN'
                safe_sheet_name = ''.join(c if c.isalnum() or c in ['_', '-'] else '_' for c in sheet_name)
                
                # Get next PO number with atomic increment
                try:
                    po_result = get_next_po_number_for_supplier(fournisseur_id, safe_sheet_name)
                    if isinstance(po_result, tuple):
                        po_number, counter = po_result
                    else:
                        po_number = po_result
                        counter = 0
                except Exception as e:
                    # Fallback: generate simple PO number
                    po_number = f"PO-{current_year}-001-{code_fournisseur}-{safe_sheet_name}"
                    counter = 1
                
                # Prepare rows data for BC
                lignes_data = []
                for row in rows:
                    # Get unit from Excel row (M, P, C, JX, PCS, etc.)
                    unite = row.get('unite', 'P')
                    if not unite or unite == '':
                        unite = 'P'
                    
                    ligne = {
                        'ref': row.get('reference_matiere', ''),
                        'description': row.get('description', ''),
                        'couleur': row.get('couleur', ''),
                        'code': row.get('code_couleur', ''),
                        'qte_cmde': row.get('qte_finale', 0),
                        'unite': unite,  # Use actual unit from Excel
                        'prix_unitaire': row.get('prix_unitaire', 0)
                    }
                    lignes_data.append(ligne)
                
                # Get devise from row (default to EUR since prices show €)
                devise = rows[0].get('devise', 'EUR') if rows else 'EUR'
                
                # Generate output path: /output/{CODE}/{YYYY}/PO-YYYY-XXX-CODE-NOMFEUILLE.pdf
                output_dir = os.path.join(config.OUTPUT_FOLDER, code_fournisseur, str(current_year))
                os.makedirs(output_dir, exist_ok=True)
                
                pdf_filename = f"{po_number}.pdf"
                output_path = os.path.join(output_dir, pdf_filename)
                
                # Generate PDF with supplier contact info
                contact_info = {
                    'name': getattr(fournisseur, 'contact', '') or '',
                    'email': getattr(fournisseur, 'email', '') or '',
                    'address_line1': getattr(fournisseur, 'adresse', '') or '',
                    'address_line2': '',
                    'country': getattr(fournisseur, 'pays', '') or ''
                }
                
                generate_po_pdf(
                    rows=rows,
                    supplier_name=supplier_name,
                    po_no=po_number,
                    date=datetime.now().strftime('%d/%m/%Y'),
                    output_path=output_path,
                    semaine_livraison="",  # Will be filled by editor
                    payment_terms="",  # Will be filled by editor
                    contact_info=contact_info
                )
                
                # Save to database with correct devise
                bc_id = create_bon_commande(
                    numero_po=po_number,
                    fournisseur_id=fournisseur_id,
                    lignes_data=lignes_data,
                    client='SB',
                    of_no=rows[0].get('of_no', '') if rows else '',
                    created_by='System',
                    devise=devise
                )
                
                # Update BC with PDF path
                update_bon_commande(bc_id, fichier_pdf=output_path)
                
                po_count += 1
            
            # Record import
            create_import_record(', '.join(file_names), len(all_records), uploaded_by='System')
            
            flash(f'Import successful! {po_count} PO(s) generated from {len(all_records)} rows.', 'success')
        else:
            flash('No valid data found in the uploaded files.', 'warning')
        
        return redirect(url_for('index'))
    
    return render_template('upload.html')


@app.route('/po/<int:po_id>')
def view_po(po_id):
    """View PO details"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    # Get audit trail
    audit_trail = get_audit_trail(po_id)
    
    # Get supplier info
    fournisseur = get_fournisseur_by_id(bc.fournisseur_id) if bc.fournisseur_id else None
    
    return render_template('view_po.html', 
                          bon_commande=bc, 
                          audit_trail=audit_trail,
                          fournisseur=fournisseur)


@app.route('/po/<int:po_id>/edit', methods=['GET', 'POST'])
def edit_po(po_id):
    """Edit PO details (BC must be in Brouillon status)"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    if bc.statut != 'Brouillon':
        flash('Cannot edit PO - not in Brouillon status', 'warning')
        return redirect(url_for('view_po', po_id=po_id))
    
    if request.method == 'POST':
        # Update BC fields
        semaine = request.form.get('semaine_livraison')
        payment_terms = request.form.get('payment_terms')
        surcharge = float(request.form.get('surcharge', 0))
        
        update_bon_commande(
            po_id,
            semaine_livraison=semaine,
            payment_terms=payment_terms,
            surcharge=surcharge
        )
        
        # Update surcharge in database
        update_bc_surcharge(po_id, surcharge)
        
        # Update lines if any
        lignes = get_lignes_for_bc(po_id)
        for ligne in lignes:
            qte_key = f'qte_{ligne.id}'
            prix_key = f'prix_{ligne.id}'
            if qte_key in request.form or prix_key in request.form:
                qte = float(request.form.get(qte_key, ligne.qte_cmde))
                prix = float(request.form.get(prix_key, ligne.prix_unitaire))
                update_bc_ligne(po_id, ligne.id, qte_cmde=qte, prix_unitaire=prix)
        
        # Regenerate PDF with new data
        rows = []
        for ligne in get_lignes_for_bc(po_id):
            rows.append({
                'reference_matiere': ligne.ref,
                'description': ligne.description,
                'couleur': ligne.couleur,
                'code_couleur': ligne.code,
                'qte_finale': ligne.qte_cmde,
                'unite': ligne.unite,
                'prix_unitaire': ligne.prix_unitaire
            })
        
        bc = get_bon_commande_by_id(po_id)
        fournisseur = get_fournisseur_by_id(bc.fournisseur_id) if bc.fournisseur_id else None
        
        # Get supplier contact info
        contact_info = {}
        if fournisseur:
            contact_info = {
                'name': getattr(fournisseur, 'contact', '') or '',
                'email': getattr(fournisseur, 'email', '') or '',
                'address_line1': getattr(fournisseur, 'adresse', '') or '',
                'address_line2': '',
                'country': getattr(fournisseur, 'pays', '') or ''
            }
        
        generate_po_pdf(
            rows=rows,
            supplier_name=bc.fournisseur.nom if bc.fournisseur else 'UNKNOWN',
            po_no=bc.numero_po,
            date=bc.date_creation.strftime('%d/%m/%Y') if bc.date_creation else datetime.now().strftime('%d/%m/%Y'),
            output_path=bc.fichier_pdf,
            semaine_livraison=semaine,
            payment_terms=payment_terms,
            surcharge=surcharge,
            contact_info=contact_info
        )
        
        flash('PO updated successfully', 'success')
        return redirect(url_for('view_po', po_id=po_id))
    
    lignes = get_lignes_for_bc(po_id)
    return render_template('edit_po.html', bon_commande=bc, lignes=lignes)


@app.route('/po/<int:po_id>/download')
def download_po(po_id):
    """Download PO PDF"""
    bc = get_bon_commande_by_id(po_id)
    if not bc or not bc.fichier_pdf:
        flash('PDF not found', 'error')
        return redirect(url_for('index'))
    
    return send_file(bc.fichier_pdf, as_attachment=True)


@app.route('/po/<int:po_id>/submit', methods=['POST'])
def submit_po(po_id):
    """Submit PO for validation (Brouillon -> En validation)"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    if bc.statut != 'Brouillon':
        flash('PO can only be submitted from Brouillon status', 'warning')
        return redirect(url_for('view_po', po_id=po_id))
    
    update_bon_commande_statut(po_id, 'En validation', user='Editor')
    flash('PO submitted for validation', 'success')
    return redirect(url_for('view_po', po_id=po_id))


@app.route('/po/<int:po_id>/approve', methods=['POST'])
def approve_po(po_id):
    """Approve PO (En validation -> Validé)"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    if bc.statut != 'En validation':
        flash('PO can only be approved from En validation status', 'warning')
        return redirect(url_for('view_po', po_id=po_id))
    
    update_bon_commande_statut(po_id, 'Validé', user='Manager')
    flash('PO approved successfully', 'success')
    return redirect(url_for('view_po', po_id=po_id))


@app.route('/po/<int:po_id>/reject', methods=['POST'])
def reject_po(po_id):
    """Reject PO (En validation -> Refusé)"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    if bc.statut != 'En validation':
        flash('PO can only be rejected from En validation status', 'warning')
        return redirect(url_for('view_po', po_id=po_id))
    
    reason = request.form.get('reason', '')
    update_bon_commande_statut(po_id, 'Refusé', user='Manager', reason=reason)
    flash('PO rejected', 'warning')
    return redirect(url_for('view_po', po_id=po_id))


@app.route('/po/<int:po_id>/cancel', methods=['POST'])
def cancel_po(po_id):
    """Cancel PO"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    if bc.statut == 'Validé':
        flash('Cannot cancel validated PO', 'error')
        return redirect(url_for('view_po', po_id=po_id))
    
    update_bon_commande_statut(po_id, 'Annulé', user='Editor')
    flash('PO cancelled', 'success')
    return redirect(url_for('view_po', po_id=po_id))


@app.route('/po/<int:po_id>/delete', methods=['POST'])
def delete_po(po_id):
    """Delete a PO (only in Brouillon status)"""
    bc = get_bon_commande_by_id(po_id)
    if not bc:
        flash('PO not found', 'error')
        return redirect(url_for('index'))
    
    if bc.statut != 'Brouillon':
        flash('Only Brouillon POs can be deleted', 'error')
        return redirect(url_for('index'))
    
    delete_bon_commande(po_id)
    flash('PO deleted successfully', 'success')
    return redirect(url_for('index'))


@app.route('/imports')
def imports():
    """View import history"""
    imports_list = get_all_imports()
    return render_template('imports.html', imports=imports_list)


@app.route('/fournisseurs')
def list_fournisseurs():
    """List all suppliers"""
    fournisseurs = get_all_fournisseurs()
    return render_template('fournisseurs.html', fournisseurs=fournisseurs)


@app.route('/fournisseur/<int:fournisseur_id>')
def view_fournisseur(fournisseur_id):
    """View supplier details and their POs"""
    fournisseur = get_fournisseur_by_id(fournisseur_id)
    if not fournisseur:
        flash('Fournisseur not found', 'error')
        return redirect(url_for('index'))
    
    bons_commande = get_bons_commande_by_fournisseur(fournisseur_id)
    return render_template('view_fournisseur.html', 
                          fournisseur=fournisseur, 
                          bons_commande=bons_commande)


# ==================== API ENDPOINTS ====================

@app.route('/api/imports', methods=['POST'])
def api_upload():
    """API: Upload Excel file with validation for 'à commander' column"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if not file.filename:
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type'}), 400
    
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    # Validate that the Excel has "à commander" column in at least one sheet
    has_column, sheet_name = check_excel_has_a_commander_column(filepath)
    if not has_column:
        return jsonify({
            'error': "Le fichier Excel importé ne contient pas de colonne nommée 'à commander'."
        }), 400
    
    # Process Excel
    records = extract_rows_for_db([filepath])
    
    # Create import record
    imp = create_import_record(filename, len(records), uploaded_by='API')
    
    # Create items
    items_data = []
    for rec in records:
        item_data = {
            'code_item': rec.get('code_item', ''),
            'description': rec.get('description', ''),
            'of_no': rec.get('of_no', ''),
            'lot': rec.get('lot', ''),
            'reference_matiere': rec.get('reference_matiere', ''),
            'couleur': rec.get('couleur', ''),
            'code_coule=': rec.get('code_couleur', ''),
            'qte_production': rec.get('qte_production', 0),
            'conso_unitaire': rec.get('conso_unitaire', 0),
            'besoin_brut': rec.get('besoin_brut', 0),
            'stock': rec.get('stock', 0),
            'left_over': rec.get('left_over', 0),
            'besoin_net': rec.get('besoin_net', 0),
            'qte_finale': rec.get('qte_finale', 0),
            'prix_unitaire': rec.get('prix_unitaire', 0),
            'devise': rec.get('devise', 'USD'),
            'fournisseur': rec.get('fournisseur', 'UNKNOWN')
        }
        items_data.append(item_data)
    
    if items_data:
        create_items(imp.id, items_data)
    
    return jsonify({
        'id': imp.id,
        'filename': imp.nom_fichier,
        'rows': imp.nombre_lignes,
        'status': imp.statut
    }), 201


@app.route('/api/imports/<int:import_id>', methods=['GET'])
def api_get_import(import_id):
    """API: Get import details"""
    imp = get_import_by_id(import_id)
    if not imp:
        return jsonify({'error': 'Import not found'}), 404
    
    return jsonify({
        'id': imp.id,
        'filename': imp.nom_fichier,
        'date_import': imp.date_import.isoformat() if imp.date_import else None,
        'nombre_lignes': imp.nombre_lignes,
        'statut': imp.statut
    })


@app.route('/api/items', methods=['GET'])
def api_get_items():
    """API: Get items (optionally filtered by import_id)"""
    import_id = request.args.get('import_id')
    fournisseur_id = request.args.get('fournisseur_id')
    
    if import_id:
        items = get_items_by_import(import_id)
    else:
        items = get_all_items(fournisseur_id=int(fournisseur_id) if fournisseur_id else None)
    
    return jsonify([{
        'id': item.id,
        'code_item': item.code_item,
        'description': item.description,
        'reference_matiere': item.reference_matiere,
        'couleur': item.couleur,
        'code_couleur': item.code_couleur,
        'qte_production': item.qte_production,
        'conso_unitaire': item.conso_unitaire,
        'besoin_brut': item.besoin_brut,
        'stock': item.stock,
        'left_over': item.left_over,
        'besoin_net': item.besoin_net,
        'qte_finale': item.qte_finale,
        'prix_unitaire': item.prix_unitaire,
        'devise': item.devise,
        'fournisseur': item.fournisseur.nom if item.fournisseur else 'UNKNOWN'
    } for item in items])


@app.route('/api/bc/generate', methods=['POST'])
def api_generate_bc():
    """API: Generate BC draft from import"""
    data = request.json
    
    import_id = data.get('import_id')
    if not import_id:
        return jsonify({'error': 'import_id required'}), 400
    
    # Get items for this import
    items = get_items_by_import(import_id)
    
    # Group by supplier
    grouped = {}
    for item in items:
        supplier = item.fournisseur.nom if item.fournisseur else 'UNKNOWN'
        grouped.setdefault(supplier, []).append(item)
    
    # Generate BC for each supplier
    results = []
    for supplier_name, supplier_items in grouped.items():
        # Get or create supplier
        fournisseur = get_fournisseur_by_nom(supplier_name)
        if not fournisseur:
            fournisseur = create_fournisseur(supplier_name)
        
        # Get PO number
        po_num = get_next_po_number()
        
        # Prepare lines data
        lignes_data = []
        for idx, item in enumerate(supplier_items, 1):
            ligne = {
                'ref': item.reference_matiere,
                'description': item.description,
                'couleur': item.couleur,
                'code': item.code_couleur,
                'qte_cmde': item.qte_finale,
                'unite': item.unite if hasattr(item, 'unite') else 'KG',
                'prix_unitaire': item.prix_unitaire
            }
            lignes_data.append(ligne)
        
        # Create BC
        bc = create_bon_commande(
            numero_po=po_num,
            fournisseur_id=fournisseur.id,
            lignes_data=lignes_data,
            created_by='API'
        )
        
        results.append({
            'bc_id': bc.id,
            'po_no': po_num,
            'supplier': supplier_name
        })
    
    return jsonify({
        'generated': len(results),
        'bons_commande': results
    }), 201


@app.route('/api/bc/<int:bc_id>', methods=['GET'])
def api_get_bc(bc_id):
    """API: Get BC details"""
    bc = get_bon_commande_by_id(bc_id)
    if not bc:
        return jsonify({'error': 'BC not found'}), 404
    
    lignes = get_lignes_for_bc(bc_id)
    
    return jsonify({
        'id': bc.id,
        'numero_po': bc.numero_po,
        'fournisseur': bc.fournisseur.nom if bc.fournisseur else 'UNKNOWN',
        'date': bc.date_creation.strftime('%d/%m/%Y') if bc.date_creation else None,
        'statut': bc.statut,
        'client': bc.client,
        'semaine_livraison': bc.semaine_livraison,
        'payment_terms': bc.payment_terms,
        'devise': bc.devise,
        'of_no': bc.of_no,
        'total_ht': bc.total_ht,
        'surcharge': bc.surcharge,
        'total_ttc': bc.total_ttc,
        'fichier_pdf': bc.fichier_pdf,
        'lignes': [{
            'id': l.id,
            'numero': l.numero,
            'ref': l.ref,
            'description': l.description,
            'couleur': l.couleur,
            'code': l.code,
            'qte_cmde': l.qte_cmde,
            'unite': l.unite,
            'prix_unitaire': l.prix_unitaire,
            'total_ligne': l.total_ligne
        } for l in lignes]
    })


@app.route('/api/bc/<int:bc_id>', methods=['PUT'])
def api_update_bc(bc_id):
    """API: Update BC"""
    bc = get_bon_commande_by_id(bc_id)
    if not bc:
        return jsonify({'error': 'BC not found'}), 404
    
    if bc.statut != 'Brouillon':
        return jsonify({'error': 'Cannot update non-Brouillon BC'}), 400
    
    data = request.json
    
    # Update fields
    update_data = {}
    for field in ['semaine_livraison', 'payment_terms', 'surcharge', 'client', 'of_no']:
        if field in data:
            update_data[field] = data[field]
    
    if update_data:
        update_bon_commande(bc_id, **update_data)
    
    # Update surcharge if provided
    if 'surcharge' in data:
        update_bc_surcharge(bc_id, float(data['surcharge']))
    
    return jsonify({'success': True, 'bc_id': bc_id})


@app.route('/api/bc/<int:bc_id>/submit', methods=['POST'])
def api_submit_bc(bc_id):
    """API: Submit BC for validation"""
    bc = get_bon_commande_by_id(bc_id)
    if not bc:
        return jsonify({'error': 'BC not found'}), 404
    
    if bc.statut != 'Brouillon':
        return jsonify({'error': 'BC must be in Brouillon status'}), 400
    
    update_bon_commande_statut(bc_id, 'En validation', user='API')
    return jsonify({'success': True, 'statut': 'En validation'})


@app.route('/api/bc/<int:bc_id>/approve', methods=['POST'])
def api_approve_bc(bc_id):
    """API: Approve BC"""
    bc = get_bon_commande_by_id(bc_id)
    if not bc:
        return jsonify({'error': 'BC not found'}), 404
    
    if bc.statut != 'En validation':
        return jsonify({'error': 'BC must be in En validation status'}), 400
    
    update_bon_commande_statut(bc_id, 'Validé', user='API')
    return jsonify({'success': True, 'statut': 'Validé'})


@app.route('/api/bc/<int:bc_id>/reject', methods=['POST'])
def api_reject_bc(bc_id):
    """API: Reject BC"""
    bc = get_bon_commande_by_id(bc_id)
    if not bc:
        return jsonify({'error': 'BC not found'}), 404
    
    if bc.statut != 'En validation':
        return jsonify({'error': 'BC must be in En validation status'}), 400
    
    reason = request.json.get('reason', '') if request.json else ''
    update_bon_commande_statut(bc_id, 'Refusé', user='API', reason=reason)
    return jsonify({'success': True, 'statut': 'Refusé'})


@app.route('/api/bc/<int:bc_id>/download', methods=['GET'])
def api_download_bc(bc_id):
    """API: Download BC PDF"""
    bc = get_bon_commande_by_id(bc_id)
    if not bc or not bc.fichier_pdf:
        return jsonify({'error': 'PDF not found'}), 404
    
    return send_file(bc.fichier_pdf, as_attachment=True)


@app.route('/api/fournisseurs', methods=['GET'])
def api_get_fournisseurs():
    """API: Get all suppliers"""
    fournisseurs = get_all_fournisseurs()
    return jsonify([{
        'id': f.id,
        'nom': f.nom,
        'adresse': f.adresse,
        'email': f.email,
        'telephone': f.telephone,
        'pays': f.pays
    } for f in fournisseurs])


@app.route('/api/bc/import-excel', methods=['POST'])
def api_import_bc_excel():
    """
    API: Import BC from Excel file (BC 001 RT KNITS.xlsx format)
    This parses the BC template and creates a BC in the database.
    
    POST: Upload Excel file
    Returns: BC data with ID
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if not file.filename:
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Please upload an Excel file.'}), 400
    
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    try:
        # Parse the BC Excel file
        bc_data = import_bc_from_excel(filepath)
        
        if not bc_data.get('items'):
            return jsonify({'error': 'Aucun article trouvé dans le fichier Excel.'}), 400
        
        # Get or create supplier
        fournisseur_nom = bc_data.get('fournisseur', 'UNKNOWN')
        fournisseur = get_fournisseur_by_nom(fournisseur_nom)
        if not fournisseur:
            # Extract code from supplier name (e.g., "RT KNITS" -> "RTK")
            code = ''.join([w[0] for w in fournisseur_nom.split() if w]).upper()[:3]
            fournisseur = create_fournisseur(fournisseur_nom, code_fournisseur=code)
        
        # Prepare lines data for BC
        lignes_data = []
        for item in bc_data.get('items', []):
            ligne = {
                'ref': item.get('ref', ''),
                'description': item.get('description', ''),
                'couleur': item.get('couleur', ''),
                'code': item.get('code', ''),
                'qte_cmde': item.get('qte_cmde', 0),
                'unite': item.get('unite', 'KG'),
                'prix_unitaire': item.get('prix_unitaire', 0)
            }
            lignes_data.append(ligne)
        
        # Get PO number from data or generate new one
        po_number = bc_data.get('po_no', '')
        if not po_number:
            po_number = get_next_po_number()
        
        # Get other fields
        client = bc_data.get('client', 'SB')
        of_no = bc_data.get('of_no', '')
        semaine_livraison = bc_data.get('semaine_livraison', '')
        payment_terms = bc_data.get('payment_terms', '50% à la commande 50% avant livraison')
        devise = bc_data.get('devise', 'USD')
        total_ht = bc_data.get('total_ht', 0)
        surcharge = bc_data.get('surcharge', 0)
        
        # Create BC in database
        bc_id = create_bon_commande(
            numero_po=po_number,
            fournisseur_id=fournisseur.id,
            lignes_data=lignes_data,
            client=client,
            of_no=of_no,
            semaine_livraison=semaine_livraison,
            payment_terms=payment_terms,
            created_by='Excel Import',
            devise=devise
        )
        
        # Update totals
        if surcharge > 0:
            update_bc_surcharge(bc_id, surcharge)
        
        return jsonify({
            'success': True,
            'bc_id': bc_id,
            'po_no': po_number,
            'fournisseur': fournisseur_nom,
            'client': client,
            'items_count': len(lignes_data),
            'total_ht': total_ht,
            'surcharge': surcharge,
            'devise': devise,
            'data': bc_data
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/po-sequence/next', methods=['POST'])
def api_next_po():
    """
    API: Get next PO number with atomic reservation
    POST body: {
        "fournisseur_id": 1,
        "sheet_name": "8U_PREPROD",
        "lignes_data": [...],
        "client": "SB",
        "of_no": "12345",
        "semaine_livraison": "S14",
        "payment_terms": "50% advance",
        "devise": "EUR",
        "created_by": "user"
    }
    Returns: {
        "po_no": "PO-2025-001-RTK-8U_PREPROD",
        "bc_id": 123,
        "output_path": "/output/RTK/2025/PO-2025-001-RTK-8U_PREPROD.pdf"
    }
    """
    data = request.json
    
    fournisseur_id = data.get('fournisseur_id')
    sheet_name = data.get('sheet_name', 'UNKNOWN')
    lignes_data = data.get('lignes_data', [])
    client = data.get('client', 'SB')
    of_no = data.get('of_no', '')
    semaine_livraison = data.get('semaine_livraison', '')
    payment_terms = data.get('payment_terms', '50% à la commande 50% avant livraison')
    devise = data.get('devise', 'EUR')  # Default to EUR
    created_by = data.get('created_by', 'API')
    
    if not fournisseur_id:
        return jsonify({'error': 'fournisseur_id required'}), 400
    
    try:
        # Get next PO number with atomic increment (returns po_number and counter)
        po_result = get_next_po_number_for_supplier(fournisseur_id, sheet_name)
        
        if isinstance(po_result, tuple):
            po_number, counter = po_result
        else:
            # Fallback for old format
            po_number = po_result
            counter = 0
        
        # Get supplier info for output path
        fournisseur = get_fournisseur_by_id(fournisseur_id)
        if not fournisseur:
            return jsonify({'error': 'Fournisseur non trouvé'}), 404
        
        code_fournisseur = fournisseur.code_fournisseur or 'UNKNOWN'
        current_year = datetime.now().year
        
        # Generate output path: /output/{CODE}/{YYYY}/PO-YYYY-XXX-CODE-NOMFEUILLE.pdf
        output_dir = os.path.join(config.OUTPUT_FOLDER, code_fournisseur, str(current_year))
        os.makedirs(output_dir, exist_ok=True)
        
        pdf_filename = f"{po_number}.pdf"
        output_path = os.path.join(output_dir, pdf_filename)
        
        # Try to generate PDF, reserve BC number even if it fails
        pdf_generated = False
        failure_reason = None
        
        try:
            # Get supplier info for contact
            contact_info = {
                'name': fournisseur.contact if hasattr(fournisseur, 'contact') and fournisseur.contact else '',
                'email': fournisseur.email if hasattr(fournisseur, 'email') and fournisseur.email else '',
                'address_line1': fournisseur.adresse if hasattr(fournisseur, 'adresse') and fournisseur.adresse else '',
                'address_line2': '',
                'country': fournisseur.pays if hasattr(fournisseur, 'pays') and fournisseur.pays else ''
            }
            
            generate_po_pdf(
                rows=lignes_data,
                supplier_name=fournisseur.nom,
                po_no=po_number,
                date=datetime.now().strftime('%d/%m/%Y'),
                output_path=output_path,
                semaine_livraison=semaine_livraison,
                payment_terms=payment_terms,
                client=client,
                of_no=of_no,
                devise=devise,
                contact_info=contact_info
            )
            pdf_generated = True
        except Exception as e:
            failure_reason = str(e)
            # Reserve BC with failed status instead of raising error
            bc_id = create_bon_commande_with_failed_status(
                numero_po=po_number,
                fournisseur_id=fournisseur_id,
                lignes_data=lignes_data,
                client=client,
                of_no=of_no,
                semaine_livraison=semaine_livraison,
                payment_terms=payment_terms,
                created_by=created_by,
                pdf_path=None,
                failure_reason=failure_reason,
                devise=devise
            )
            
            return jsonify({
                'po_no': po_number,
                'bc_id': bc_id,
                'output_path': output_path,
                'status': 'failed',
                'error': failure_reason
            }), 201
        
        # If PDF generated successfully, create BC with Brouillon status
        if pdf_generated:
            bc_id = create_bon_commande(
                numero_po=po_number,
                fournisseur_id=fournisseur_id,
                lignes_data=lignes_data,
                client=client,
                of_no=of_no,
                semaine_livraison=semaine_livraison,
                payment_terms=payment_terms,
                created_by=created_by,
                devise=devise
            )
            
            # Update BC with PDF path
            update_bon_commande(bc_id, fichier_pdf=output_path)
            
            return jsonify({
                'po_no': po_number,
                'bc_id': bc_id,
                'output_path': output_path,
                'status': 'success'
            }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ==================== INIT ====================

init_app()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)


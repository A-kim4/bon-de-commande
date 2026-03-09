"""
Fonctions de base de données pour le système de Bons de Commande
"""
import os
import re
from models import (
    Fournisseur, BonCommande, BCItem, ImportExcel, Item, AuditTrail, POSequence, SupplierPOSequence,
    get_engine, init_db, get_session
)
from sqlalchemy.exc import IntegrityError
from datetime import datetime


# ==================== FOURNISSEURS ====================

def create_fournisseur(nom, adresse=None, telephone=None, email=None, pays=None, contact=None):
    """Créer ou récupérer un fournisseur"""
    session = get_session()
    try:
        fournisseur = session.query(Fournisseur).filter_by(nom=nom).first()
        if fournisseur:
            # Get ID before expunging
            fournisseur_id = fournisseur.id
            session.expunge(fournisseur)
            # Re-attach with same ID
            session = get_session()
            fournisseur = session.query(Fournisseur).filter_by(id=fournisseur_id).first()
            session.expunge(fournisseur)
            return fournisseur
        
        fournisseur = Fournisseur(
            nom=nom,
            adresse=adresse,
            telephone=telephone,
            email=email,
            pays=pays,
            contact=contact
        )
        session.add(fournisseur)
        session.flush()  # Get the ID
        fournisseur_id = fournisseur.id
        session.commit()
        session.expunge(fournisseur)
        # Re-query to get a clean object
        session = get_session()
        fournisseur = session.query(Fournisseur).filter_by(id=fournisseur_id).first()
        session.expunge(fournisseur)
        return fournisseur
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_fournisseur_by_nom(nom):
    """Récupérer un fournisseur par nom"""
    session = get_session()
    try:
        fournisseur = session.query(Fournisseur).filter_by(nom=nom).first()
        if fournisseur:
            session.expunge(fournisseur)
        return fournisseur
    finally:
        session.close()


def get_fournisseur_by_id(fournisseur_id):
    """Récupérer un fournisseur par ID"""
    session = get_session()
    try:
        fournisseur = session.query(Fournisseur).filter_by(id=fournisseur_id).first()
        if fournisseur:
            session.expunge(fournisseur)
        return fournisseur
    finally:
        session.close()


def get_all_fournisseurs():
    """Récupérer tous les fournisseurs"""
    session = get_session()
    try:
        fournisseurs = session.query(Fournisseur).order_by(Fournisseur.nom).all()
        for f in fournisseurs:
            session.expunge(f)
        return fournisseurs
    finally:
        session.close()


# ==================== IMPORTS ====================

def create_import_record(nom_fichier, nombre_lignes, uploaded_by=None, statut='Terminé'):
    """Enregistrer un import"""
    session = get_session()
    try:
        imp = ImportExcel(
            nom_fichier=nom_fichier,
            nombre_lignes=nombre_lignes,
            uploaded_by=uploaded_by,
            statut=statut
        )
        session.add(imp)
        session.commit()
        session.expunge(imp)
        return imp
    finally:
        session.close()


def get_import_by_id(import_id):
    """Récupérer un import par ID"""
    session = get_session()
    try:
        imp = session.query(ImportExcel).filter_by(id=import_id).first()
        if imp:
            session.expunge(imp)
        return imp
    finally:
        session.close()


def get_all_imports():
    """Récupérer tous les imports"""
    session = get_session()
    try:
        imports = session.query(ImportExcel).order_by(ImportExcel.date_import.desc()).all()
        for i in imports:
            session.expunge(i)
        return imports
    finally:
        session.close()


def update_import_statut(import_id, statut):
    """Mettre à jour le statut d'un import"""
    session = get_session()
    try:
        imp = session.query(ImportExcel).filter_by(id=import_id).first()
        if imp:
            imp.statut = statut
            session.commit()
        return imp
    finally:
        session.close()


# ==================== ITEMS ====================

def create_items(import_id, items_data):
    """Créer plusieurs items pour un import"""
    session = get_session()
    try:
        items = []
        for item_data in items_data:
            item = Item(
                import_id=import_id,
                **item_data
            )
            session.add(item)
            items.append(item)
        session.commit()
        
        # Expunge all items
        for item in items:
            session.expunge(item)
        return items
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_items_by_import(import_id):
    """Récupérer les items d'un import"""
    session = get_session()
    try:
        items = session.query(Item).filter_by(import_id=import_id).all()
        for i in items:
            session.expunge(i)
        return items
    finally:
        session.close()


def get_items_by_fournisseur(fournisseur_id):
    """Récupérer les items d'un fournisseur"""
    session = get_session()
    try:
        items = session.query(Item).filter_by(fournisseur_id=fournisseur_id).all()
        for i in items:
            session.expunge(i)
        return items
    finally:
        session.close()


def get_all_items(fournisseur_id=None):
    """Récupérer tous les items ou par fournisseur"""
    session = get_session()
    try:
        query = session.query(Item)
        if fournisseur_id:
            query = query.filter_by(fournisseur_id=fournisseur_id)
        items = query.all()
        for i in items:
            session.expunge(i)
        return items
    finally:
        session.close()


# ==================== BONS DE COMMANDE ====================

def get_next_po_number():
    """Obtenir le prochain numéro PO (format: PO/YYYY/NNN RTK)"""
    session = get_session()
    try:
        current_year = datetime.now().year
        
        # Récupérer ou créer la séquence pour l'année
        seq = session.query(POSequence).filter_by(year=current_year).first()
        if not seq:
            seq = POSequence(year=current_year, counter=0)
            session.add(seq)
        
        seq.counter += 1
        session.commit()
        
        po_number = f"PO/{current_year}/{seq.counter:03d} RTK"
        return po_number
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def create_bon_commande(numero_po, fournisseur_id, lignes_data=None, 
                       client=None, of_no=None, devise='USD',
                       semaine_livraison=None, payment_terms=None,
                       created_by=None, surcharge=0):
    """Créer un bon de commande avec ses lignes"""
    session = get_session()
    try:
        # Créer le BC
        bc = BonCommande(
            numero_po=numero_po,
            fournisseur_id=fournisseur_id,
            client=client,
            of_no=of_no,
            devise=devise,
            semaine_livraison=semaine_livraison,
            payment_terms=payment_terms,
            created_by=created_by,
            statut='Brouillon',
            surcharge=surcharge
        )
        session.add(bc)
        session.flush()  # Pour obtenir l'ID
        
        total_ht = 0
        
        # Ajouter les lignes avec proper rounding
        if lignes_data:
            for idx, ligne_data in enumerate(lignes_data, 1):
                qte = float(ligne_data.get('qte_cmde', 0) or 0)
                prix = float(ligne_data.get('prix_unitaire', 0) or 0)
                
                # Calculate total_ligne with rounding to 2 decimal places
                total_ligne = round(qte * prix, 2)
                
                ligne = BCItem(
                    bon_commande_id=bc.id,
                    item_id=ligne_data.get('item_id'),
                    numero=idx,
                    ref=ligne_data.get('ref'),
                    description=ligne_data.get('description'),
                    couleur=ligne_data.get('couleur'),
                    code=ligne_data.get('code'),
                    qte_cmde=qte,
                    unite=ligne_data.get('unite', 'pcs'),
                    prix_unitaire=prix,
                    total_ligne=total_ligne
                )
                session.add(ligne)
                total_ht += total_ligne
        
        # Round total_ht to 2 decimal places
        total_ht = round(total_ht, 2)
        
        # Calculate total_ttc
        surcharge_value = float(surcharge) if surcharge else 0
        total_ttc = round(total_ht + surcharge_value, 2)
        
        # Calculer les totaux
        bc.total_ht = total_ht
        bc.total_ttc = total_ttc
        
        # Créer entrée audit
        audit = AuditTrail(
            bon_commande_id=bc.id,
            action='CREATE',
            user=created_by,
            new_value=f'Création du BC {numero_po}'
        )
        session.add(audit)
        
        session.commit()
        
        # Get the BC ID before expunging
        bc_id = bc.id
        
        session.expunge(bc)
        return bc_id
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_all_bons_commande():
    """Récupérer tous les bons de commande"""
    from sqlalchemy.orm import joinedload
    session = get_session()
    try:
        bc_list = session.query(BonCommande).options(joinedload(BonCommande.fournisseur)).order_by(BonCommande.date_creation.desc()).all()
        for bc in bc_list:
            session.expunge(bc)
        return bc_list
    finally:
        session.close()


def get_bon_commande_by_id(bc_id):
    """Récupérer un bon de commande par ID"""
    from sqlalchemy.orm import joinedload
    session = get_session()
    try:
        bc = session.query(BonCommande).options(
            joinedload(BonCommande.fournisseur),
            joinedload(BonCommande.lignes)
        ).filter_by(id=bc_id).first()
        if bc:
            session.expunge(bc)
        return bc
    finally:
        session.close()


def get_bon_commande_by_numero(numero_po):
    """Récupérer un bon de commande par numéro"""
    session = get_session()
    try:
        bc = session.query(BonCommande).filter_by(numero_po=numero_po).first()
        if bc:
            session.expunge(bc)
        return bc
    finally:
        session.close()


def update_bon_commande(bc_id, **kwargs):
    """Mettre à jour un BC"""
    session = get_session()
    try:
        bc = session.query(BonCommande).filter_by(id=bc_id).first()
        if bc:
            # Enregistrer les modifications pour l'audit
            for key, value in kwargs.items():
                if hasattr(bc, key):
                    old_value = getattr(bc, key)
                    if old_value != value:
                        audit = AuditTrail(
                            bon_commande_id=bc.id,
                            action='UPDATE',
                            field_name=key,
                            old_value=str(old_value),
                            new_value=str(value)
                        )
                        session.add(audit)
                        setattr(bc, key, value)
            
            bc.date_modification = datetime.utcnow()
            session.commit()
            session.expunge(bc)
        return bc
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def update_bon_commande_statut(bc_id, statut, user=None, reason=None):
    """Mettre à jour le statut d'un BC avec audit trail"""
    session = get_session()
    try:
        bc = session.query(BonCommande).filter_by(id=bc_id).first()
        if bc:
            old_statut = bc.statut
            bc.statut = statut
            
            # Actions spécifiques selon le statut
            if statut == 'Validé':
                bc.validated_by = user
                bc.validated_at = datetime.utcnow()
            elif statut == 'Refusé':
                bc.rejection_reason = reason
            
            # Audit trail
            audit = AuditTrail(
                bon_commande_id=bc.id,
                action='STATUS_CHANGE',
                field_name='statut',
                old_value=old_statut,
                new_value=statut,
                user=user
            )
            session.add(audit)
            
            bc.date_modification = datetime.utcnow()
            session.commit()
            session.expunge(bc)
        return bc
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def update_bc_ligne(bc_id, ligne_id, qte_cmde=None, prix_unitaire=None):
    """Mettre à jour une ligne de BC et recalculer les totaux"""
    session = get_session()
    try:
        ligne = session.query(BCItem).filter_by(id=ligne_id, bon_commande_id=bc_id).first()
        if ligne:
            if qte_cmde is not None:
                ligne.qte_cmde = qte_cmde
            if prix_unitaire is not None:
                ligne.prix_unitaire = prix_unitaire
            
            # Calculate total_ligne with rounding to 2 decimal places
            ligne.total_ligne = round(ligne.qte_cmde * ligne.prix_unitaire, 2)
            
            # Recalculer les totaux du BC
            bc = session.query(BonCommande).filter_by(id=bc_id).first()
            if bc:
                total = sum(l.total_ligne for l in bc.lignes)
                bc.total_ht = round(total, 2)
                bc.total_ttc = round(total + bc.surcharge, 2)
                bc.date_modification = datetime.utcnow()
            
            session.commit()
            session.expunge(ligne)
        return ligne
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def update_bc_surcharge(bc_id, surcharge):
    """Mettre à jour la surcharge d'un BC"""
    session = get_session()
    try:
        bc = session.query(BonCommande).filter_by(id=bc_id).first()
        if bc:
            old_surcharge = bc.surcharge
            bc.surcharge = surcharge
            bc.total_ttc = bc.total_ht + surcharge
            bc.date_modification = datetime.utcnow()
            
            # Audit trail
            audit = AuditTrail(
                bon_commande_id=bc.id,
                action='UPDATE',
                field_name='surcharge',
                old_value=str(old_surcharge),
                new_value=str(surcharge)
            )
            session.add(audit)
            
            session.commit()
            session.expunge(bc)
        return bc
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def delete_bon_commande(bc_id):
    """Supprimer un bon de commande"""
    session = get_session()
    try:
        bc = session.query(BonCommande).filter_by(id=bc_id).first()
        if bc:
            session.delete(bc)
            session.commit()
        return True
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_lignes_for_bc(bc_id):
    """Récupérer les lignes d'un BC"""
    session = get_session()
    try:
        lignes = session.query(BCItem).filter_by(bon_commande_id=bc_id).all()
        for l in lignes:
            session.expunge(l)
        return lignes
    finally:
        session.close()


# ==================== AUDIT TRAIL ====================

def get_audit_trail(bc_id):
    """Récupérer l'historique des modifications d'un BC"""
    session = get_session()
    try:
        trails = session.query(AuditTrail).filter_by(bon_commande_id=bc_id).order_by(AuditTrail.timestamp.desc()).all()
        for t in trails:
            session.expunge(t)
        return trails
    finally:
        session.close()


# ==================== RECHERCHE ====================

def search_bons_commande(statut=None, fournisseur_id=None, year=None):
    """Rechercher des BCs par critères"""
    session = get_session()
    try:
        query = session.query(BonCommande)
        
        if statut:
            query = query.filter_by(statut=statut)
        if fournisseur_id:
            query = query.filter_by(fournisseur_id=fournisseur_id)
        if year:
            query = query.filter(BonCommande.date_creation.contains(str(year)))
        
        bc_list = query.order_by(BonCommande.date_creation.desc()).all()
        for bc in bc_list:
            session.expunge(bc)
        return bc_list
    finally:
        session.close()


def get_bons_commande_by_fournisseur(fournisseur_id):
    """Récupérer tous les BCs d'un fournisseur"""
    session = get_session()
    try:
        bc_list = session.query(BonCommande).filter_by(fournisseur_id=fournisseur_id).order_by(BonCommande.date_creation.desc()).all()
        for bc in bc_list:
            session.expunge(bc)
        return bc_list
    finally:
        session.close()


# ==================== NOUVELLES FONCTIONS POUR PO SÉQUENCÉ ====================

def generate_supplier_code(nom_fournisseur):
    """Générer un code fournisseur à partir du nom (ex: RT KNITS -> RTK, GREENTECH -> GRT)"""
    # Supprimer les mots vides et prendre les premières lettres
    mots_vides = ['SARL', 'LLC', 'LTDA', 'SA', 'INC', 'LTD']
    
    # Nettoyer le nom
    cleaned = re.sub(r'[^\w\s]', '', nom_fournisseur.upper())
    words = cleaned.split()
    
    # Filtrer les mots vides
    words = [w for w in words if w not in mots_vides]
    
    if len(words) == 0:
        return 'UNK'
    
    if len(words) == 1:
        # Prendre les 3 premières lettres
        return words[0][:3] if len(words[0]) >= 3 else words[0]
    
    # Prendre la première lettre de chaque mot (max 3)
    code = ''.join([w[0] for w in words[:3]])
    return code


def get_or_create_fournisseur_with_code(nom_fournisseur, email=None, telephone=None, adresse=None, pays=None, contact=None):
    """Créer ou récupérer un fournisseur avec génération automatique du code"""
    session = get_session()
    try:
        fournisseur = session.query(Fournisseur).filter_by(nom=nom_fournisseur).first()
        
        if fournisseur:
            # Si le fournisseur existe mais n'a pas de code, générer le code
            if not fournisseur.code_fournisseur:
                fournisseur.code_fournisseur = generate_supplier_code(nom_fournisseur)
                session.commit()
            # Get values BEFORE expunging to avoid DetachedInstanceError
            fournisseur_id = fournisseur.id
            code_fournisseur = fournisseur.code_fournisseur
            nom = fournisseur.nom
            # Use existing values or update with new ones if provided
            existing_contact = fournisseur.contact
            existing_email = fournisseur.email
            existing_adresse = fournisseur.adresse
            existing_telephone = fournisseur.telephone
            existing_pays = fournisseur.pays
            
            # Update with new values if provided and existing are None/empty
            if email and not existing_email:
                fournisseur.email = email
            if telephone and not existing_telephone:
                fournisseur.telephone = telephone
            if adresse and not existing_adresse:
                fournisseur.adresse = adresse
            if pays and not existing_pays:
                fournisseur.pays = pays
            if contact and not existing_contact:
                fournisseur.contact = contact
            
            # Commit updates if any
            if email or telephone or adresse or pays or contact:
                session.commit()
            
            # Re-fetch after update
            session.refresh(fournisseur)
            contact = fournisseur.contact
            email = fournisseur.email
            adresse = fournisseur.adresse
            telephone = fournisseur.telephone
            pays = fournisseur.pays
            
            session.expunge(fournisseur)
            # Return a simple object with the values
            class FournisseurObj:
                def __init__(self, id, code, nom, contact=None, email=None, adresse=None, telephone=None, pays=None):
                    self.id = id
                    self.code_fournisseur = code
                    self.nom = nom
                    self.contact = contact
                    self.email = email
                    self.adresse = adresse
                    self.telephone = telephone
                    self.pays = pays
            return FournisseurObj(fournisseur_id, code_fournisseur, nom, contact, email, adresse, telephone, pays)
        
        # Créer nouveau fournisseur avec code
        code = generate_supplier_code(nom_fournisseur)
        
        # Vérifier unicité du code
        existing = session.query(Fournisseur).filter_by(code_fournisseur=code).first()
        if existing:
            # Ajouter un suffixe numérique si le code existe déjà
            counter = 1
            while session.query(Fournisseur).filter_by(code_fournisseur=f"{code}{counter}").first():
                counter += 1
            code = f"{code}{counter}"
        
        fournisseur = Fournisseur(
            nom=nom_fournisseur,
            code_fournisseur=code,
            email=email,
            telephone=telephone,
            adresse=adresse,
            pays=pays,
            contact=contact
        )
        session.add(fournisseur)
        session.flush()
        fournisseur_id = fournisseur.id
        session.commit()
        
        # Return a simple object with the values to avoid DetachedInstanceError
        class FournisseurObj:
            def __init__(self, id, code, nom, contact=None, email=None, adresse=None, telephone=None, pays=None):
                self.id = id
                self.code_fournisseur = code
                self.nom = nom
                self.contact = contact
                self.email = email
                self.adresse = adresse
                self.telephone = telephone
                self.pays = pays
        return FournisseurObj(fournisseur_id, code, nom_fournisseur, contact, email, adresse, telephone, pays)
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_next_po_number_for_supplier(fournisseur_id, sheet_name):
    """
    Obtenir le prochain numéro PO au nouveau format: PO-YYYY-XXX-CODE-NOMFEUILLE.pdf
    Format atomique avec verrouillage pour éviter les doublons en concurrence
    Utilise SELECT ... FOR UPDATE pour garantir l'atomicité en cas de génération concurrente
    """
    from sqlalchemy import text
    session = get_session()
    try:
        current_year = datetime.now().year
        
        # Récupérer le fournisseur pour avoir le code
        fournisseur = session.query(Fournisseur).filter_by(id=fournisseur_id).first()
        if not fournisseur:
            raise ValueError(f"Fournisseur {fournisseur_id} non trouvé")
        
        code_fournisseur = fournisseur.code_fournisseur or 'UNK'
        
        # Nettoyer le nom de la feuille pour le nom de fichier
        safe_sheet_name = ''.join(c if c.isalnum() or c in ['_', '-'] else '_' for c in sheet_name)
        
        # Rechercher ou créer la séquence pour ce fournisseur et cette année
        # Utiliser SELECT ... FOR UPDATE pour verrouiller la ligne et éviter les doublons
        seq = session.query(SupplierPOSequence).filter_by(
            fournisseur_id=fournisseur_id,
            year=current_year
        ).with_for_update().first()
        
        if not seq:
            seq = SupplierPOSequence(
                fournisseur_id=fournisseur_id,
                year=current_year,
                counter=0
            )
            session.add(seq)
            session.flush()  # Flush to get the ID before committing
        
        # Incrémenter le compteur (dans la transaction avec verrou)
        seq.counter += 1
        session.commit()
        
        # Générer le numéro PO
        po_number = f"PO-{current_year}-{seq.counter:03d}-{code_fournisseur}-{safe_sheet_name}"
        
        return po_number, seq.counter
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_supplier_output_path(fournisseur_id):
    """Générer le chemin de sortie pour un fournisseur (ex: /output/RTK/2025/)"""
    session = get_session()
    try:
        from config import OUTPUT_FOLDER
        
        fournisseur = session.query(Fournisseur).filter_by(id=fournisseur_id).first()
        if not fournisseur:
            raise ValueError(f"Fournisseur {fournisseur_id} non trouvé")
        
        code_fournisseur = fournisseur.code_fournisseur or 'UNKNOWN'
        current_year = datetime.now().year
        
        output_path = os.path.join(OUTPUT_FOLDER, code_fournisseur, str(current_year))
        os.makedirs(output_path, exist_ok=True)
        
        return output_path
    finally:
        session.close()


def create_bon_commande_with_failed_status(numero_po, fournisseur_id, lignes_data=None, 
                                            client=None, of_no=None, devise='USD',
                                            semaine_livraison=None, payment_terms=None,
                                            created_by=None, pdf_path=None, failure_reason=None,
                                            surcharge=0):
    """
    Créer un bon de commande avec statut 'failed' en cas d'échec de génération PDF.
    Le numéro PO est réservé même si la génération PDF a échoué.
    """
    session = get_session()
    try:
        # Créer le BC avec statut 'failed'
        bc = BonCommande(
            numero_po=numero_po,
            fournisseur_id=fournisseur_id,
            client=client,
            of_no=of_no,
            devise=devise,
            semaine_livraison=semaine_livraison,
            payment_terms=payment_terms,
            created_by=created_by,
            statut='failed',
            fichier_pdf=pdf_path,  # Peut être None ou le chemin du PDF partiel
            surcharge=surcharge
        )
        session.add(bc)
        session.flush()  # Pour obtenir l'ID
        
        total_ht = 0
        
        # Ajouter les lignes avec proper rounding
        if lignes_data:
            for idx, ligne_data in enumerate(lignes_data, 1):
                qte = float(ligne_data.get('qte_cmde', 0) or 0)
                prix = float(ligne_data.get('prix_unitaire', 0) or 0)
                
                # Calculate total_ligne with rounding to 2 decimal places
                total_ligne = round(qte * prix, 2)
                
                ligne = BCItem(
                    bon_commande_id=bc.id,
                    item_id=ligne_data.get('item_id'),
                    numero=idx,
                    ref=ligne_data.get('ref'),
                    description=ligne_data.get('description'),
                    couleur=ligne_data.get('couleur'),
                    code=ligne_data.get('code'),
                    qte_cmde=qte,
                    unite=ligne_data.get('unite', 'pcs'),
                    prix_unitaire=prix,
                    total_ligne=total_ligne
                )
                session.add(ligne)
                total_ht += total_ligne
        
        # Round total_ht to 2 decimal places
        total_ht = round(total_ht, 2)
        
        # Calculate total_ttc
        surcharge_value = float(surcharge) if surcharge else 0
        total_ttc = round(total_ht + surcharge_value, 2)
        
        # Calculer les totaux
        bc.total_ht = total_ht
        bc.total_ttc = total_ttc
        
        # Créer entrée audit avec motif d'échec
        audit = AuditTrail(
            bon_commande_id=bc.id,
            action='CREATE_FAILED',
            user=created_by,
            new_value=f'Echec génération PDF pour {numero_po}. Raison: {failure_reason}'
        )
        session.add(audit)
        
        session.commit()
        
        # Get the BC ID before expunging
        bc_id = bc.id
        
        session.expunge(bc)
        return bc_id
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


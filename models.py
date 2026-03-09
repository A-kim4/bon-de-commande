"""
Modèles de base de données pour le système de Bons de Commande
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime

Base = declarative_base()


class Fournisseur(Base):
    """Table des fournisseurs"""
    __tablename__ = 'fournisseurs'
    
    id = Column(Integer, primary_key=True)
    nom = Column(String(255), nullable=False, unique=True)
    code_fournisseur = Column(String(20), nullable=True, unique=True)  # e.g., RTK, GRT
    adresse = Column(Text, nullable=True)
    telephone = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    pays = Column(String(100), nullable=True)
    contact = Column(String(255), nullable=True)
    date_creation = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    bons_commande = relationship("BonCommande", back_populates="fournisseur")
    
    def __repr__(self):
        return f"<Fournisseur {self.nom}>"


class ImportExcel(Base):
    """Historique des imports Excel"""
    __tablename__ = 'imports_excel'
    
    id = Column(Integer, primary_key=True)
    nom_fichier = Column(String(255), nullable=False)
    date_import = Column(DateTime, default=datetime.utcnow)
    nombre_lignes = Column(Integer, default=0)
    nombre_bons_commande = Column(Integer, default=0)
    statut = Column(String(50), default='En cours')
    uploaded_by = Column(String(100), nullable=True)
    
    # Relations
    items = relationship("Item", back_populates="import_record")
    
    def __repr__(self):
        return f"<ImportExcel {self.nom_fichier}>"


class Item(Base):
    """Items importés depuis Excel avec calculs"""
    __tablename__ = 'items'
    
    id = Column(Integer, primary_key=True)
    import_id = Column(Integer, ForeignKey('imports_excel.id'), nullable=True)
    
    # Données originales Excel
    code_item = Column(String(100), nullable=True)
    description = Column(String(500), nullable=True)
    of_no = Column(String(50), nullable=True)
    lot = Column(String(50), nullable=True)
    
    # Informations article
    reference_matiere = Column(String(100), nullable=True)
    couleur = Column(String(100), nullable=True)
    code_couleur = Column(String(50), nullable=True)
    
    # Calculs
    qte_production = Column(Float, default=0)
    conso_unitaire = Column(Float, default=0)
    besoin_brut = Column(Float, default=0)
    stock = Column(Float, default=0)
    left_over = Column(Float, default=0)
    besoin_net = Column(Float, default=0)
    qte_finale = Column(Float, default=0)
    
    # Informations commande
    prix_unitaire = Column(Float, default=0)
    devise = Column(String(10), default='USD')
    semaine_livraison = Column(String(20), nullable=True)
    payment_terms = Column(String(255), nullable=True)
    
    # Relations
    fournisseur_id = Column(Integer, ForeignKey('fournisseurs.id'), nullable=True)
    import_record = relationship("ImportExcel", back_populates="items")
    fournisseur = relationship("Fournisseur")
    bc_items = relationship("BCItem", back_populates="item")
    
    def __repr__(self):
        return f"<Item {self.code_item}>"


class BonCommande(Base):
    """Table des Bons de Commande (PO)"""
    __tablename__ = 'bons_commande'
    
    id = Column(Integer, primary_key=True)
    numero_po = Column(String(50), nullable=False, unique=True)
    date_creation = Column(DateTime, default=datetime.utcnow)
    date_modification = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Statut workflow: Brouillon, En validation, Validé, Refusé, Annulé, Converti en BC
    statut = Column(String(50), default='Brouillon')
    
    # Informations BC
    client = Column(String(255), nullable=True)
    date_livraison = Column(String(20), nullable=True)
    semaine_livraison = Column(String(20), nullable=True)
    payment_terms = Column(String(255), nullable=True)
    devise = Column(String(10), default='USD')
    of_no = Column(String(50), nullable=True)
    
    # Totaux
    total_ht = Column(Float, default=0)
    surcharge = Column(Float, default=0)
    total_ttc = Column(Float, default=0)
    
    # Fichier PDF
    fichier_pdf = Column(String(500), nullable=True)
    
    # Validation
    created_by = Column(String(100), nullable=True)
    validated_by = Column(String(100), nullable=True)
    validated_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    # Clé étrangère
    fournisseur_id = Column(Integer, ForeignKey('fournisseurs.id'), nullable=True)
    
    # Relations
    fournisseur = relationship("Fournisseur", back_populates="bons_commande")
    lignes = relationship("BCItem", back_populates="bon_commande", cascade="all, delete-orphan")
    audit_trails = relationship("AuditTrail", back_populates="bon_commande", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<BonCommande {self.numero_po}>"


class BCItem(Base):
    """Lignes de commande (détail des articles)"""
    __tablename__ = 'bc_items'
    
    id = Column(Integer, primary_key=True)
    bon_commande_id = Column(Integer, ForeignKey('bons_commande.id'), nullable=True)
    item_id = Column(Integer, ForeignKey('items.id'), nullable=True)
    
    # Données affichées
    numero = Column(Integer, default=0)
    ref = Column(String(100), nullable=True)
    description = Column(String(500), nullable=True)
    couleur = Column(String(100), nullable=True)
    code = Column(String(50), nullable=True)
    qte_cmde = Column(Float, default=0)
    unite = Column(String(20), default='pcs')
    prix_unitaire = Column(Float, default=0)
    total_ligne = Column(Float, default=0)
    
    # Relations
    bon_commande = relationship("BonCommande", back_populates="lignes")
    item = relationship("Item", back_populates="bc_items")
    
    def __repr__(self):
        return f"<BCItem {self.ref}>"


class AuditTrail(Base):
    """Journal d'audit pour suivre les modifications"""
    __tablename__ = 'audit_trail'
    
    id = Column(Integer, primary_key=True)
    bon_commande_id = Column(Integer, ForeignKey('bons_commande.id'), nullable=True)
    action = Column(String(50), nullable=False)  # CREATE, UPDATE, SUBMIT, APPROVE, REJECT
    field_name = Column(String(50), nullable=True)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    user = Column(String(100), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    bon_commande = relationship("BonCommande", back_populates="audit_trails")
    
    def __repr__(self):
        return f"<AuditTrail {self.action} - {self.timestamp}>"


class POSequence(Base):
    """Séquence des numéros PO par année (legacy - kept for compatibility)"""
    __tablename__ = 'po_sequence'
    
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False, unique=True)
    counter = Column(Integer, default=0)
    
    def __repr__(self):
        return f"<POSequence {self.year}: {self.counter}>"


class SupplierPOSequence(Base):
    """Séquence des numéros PO par fournisseur et par année"""
    __tablename__ = 'supplier_po_sequence'
    
    id = Column(Integer, primary_key=True)
    fournisseur_id = Column(Integer, ForeignKey('fournisseurs.id'), nullable=False)
    year = Column(Integer, nullable=False)
    counter = Column(Integer, default=0)
    
    # Relations
    fournisseur = relationship("Fournisseur")
    
    def __repr__(self):
        return f"<SupplierPOSequence {self.fournisseur_id}/{self.year}: {self.counter}>"


# Configuration de la base de données
def get_engine(db_path=None):
    """Créer le moteur de base de données"""
    if db_path is None:
        from config import DATABASE_PATH
        db_path = DATABASE_PATH
    return create_engine(f'sqlite:///{db_path}', echo=False)


def init_db(db_path=None):
    """Initialiser la base de données"""
    engine = get_engine(db_path)
    Base.metadata.create_all(engine)
    return engine


def get_session(db_path=None):
    """Créer une session de base de données"""
    engine = get_engine(db_path)
    Session = sessionmaker(bind=engine)
    return Session()


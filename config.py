import os

# Configuration Flask
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-bon-commande')
DEBUG = True

# Chemins
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
OUTPUT_FOLDER = os.path.join(BASE_DIR, 'output')
TEMPLATE_IMAGES_FOLDER = os.path.join(BASE_DIR, 'images')
DATABASE_PATH = os.path.join(BASE_DIR, 'bon_commande.db')

# Configuration PDF
PDF_TEMPLATE = os.path.join(BASE_DIR, 'BC 001 RT KNITS.pdf')
PAGE_WIDTH = 595.2  # A4 width in points
PAGE_HEIGHT = 841.8  # A4 height in points

# Créer les dossiers si nécessaire
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


"""Database migration script to add new columns and tables"""
import sqlite3
import os

db_path = 'bon_commande.db'

# Connect to the database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Add the code_fournisseur column to fournisseurs table
try:
    cursor.execute('ALTER TABLE fournisseurs ADD COLUMN code_fournisseur VARCHAR(20)')
    print('Column code_fournisseur added successfully')
except sqlite3.OperationalError as e:
    if 'duplicate column name' in str(e).lower():
        print('Column already exists')
    else:
        print(f'Error adding column: {e}')

# Create the supplier_po_sequence table if it doesn't exist
try:
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS supplier_po_sequence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fournisseur_id INTEGER NOT NULL,
            year INTEGER NOT NULL,
            counter INTEGER DEFAULT 0,
            FOREIGN KEY (fournisseur_id) REFERENCES fournisseurs(id)
        )
    ''')
    print('Table supplier_po_sequence created successfully')
except sqlite3.OperationalError as e:
    print(f'Error creating table: {e}')

conn.commit()
conn.close()
print('Database updated successfully!')


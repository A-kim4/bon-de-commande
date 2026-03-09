import sys
sys.path.insert(0, 'd:/malalaniaina/bon de commande')
from po_system.excel_loader import parse_european_price

# Test various European price formats
test_cases = [
    ("8,84 €", 8.84),
    ("5,35 €", 5.35),
    ("0,9764 €", 0.9764),
    ("50", 50.0),
    ("8.84", 8.84),
    (None, 0.0),
    ("", 0.0),
    ("EN COURS/FOURNISSEUR CONTACTÉ PAR MAIL", 0.0),  # Non-numeric
    ("0,0415", 0.0415),
    ("0,1443", 0.1443),
    ("0,0963", 0.0963),
]

print("Testing price parsing:")
for input_val, expected in test_cases:
    result = parse_european_price(input_val)
    status = "✓" if abs(result - expected) < 0.001 else "✗"
    print(f"  {status} parse_european_price({repr(input_val)}) = {result} (expected {expected})")


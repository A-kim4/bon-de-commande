"""Analyze the template PDF structure"""
from PyPDF2 import PdfReader
import fitz  # PyMuPDF

# First, analyze with PyPDF2
print("=== PyPDF2 Analysis ===")
reader = PdfReader('BC 001 RT KNITS.pdf')
print(f'Number of pages: {len(reader.pages)}')
page = reader.pages[0]
print(f'Page size: {page.mediabox}')
text = page.extract_text()
print('=== TEXT CONTENT ===')
print(text)

# Now analyze with PyMuPDF for better extraction
print("\n\n=== PyMuPDF Analysis ===")
doc = fitz.open('BC 001 RT KNITS.pdf')
page = doc[0]
print(f'Page size: {page.rect}')
print(f'Page dimensions: width={page.rect.width}, height={page.rect.height}')

# Get all text with positions
blocks = page.get_text("dict")["blocks"]
print(f"\n=== Text Blocks ===")
for i, block in enumerate(blocks):
    if "lines" in block:
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if text:
                    x = span["bbox"][0]
                    y = span["bbox"][1]
                    print(f"Text: {text[:50]:<50} | Pos: x={x:.1f}, y={y:.1f}")


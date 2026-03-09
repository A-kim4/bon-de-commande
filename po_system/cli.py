import argparse
from pathlib import Path
import pandas as pd
from .excel_processor import read_and_extract_rows, update_excel_status
from .pdf_generator import generate_po_for_supplier
import json

PO_INDEX = []


def cmd_import(args):
    records = read_and_extract_rows(args.excel)
    # group by supplier
    grouped = {}
    for r in records:
        supplier = r.get('Fournisseur', r.get('Supplier', 'UNKNOWN'))
        grouped.setdefault(supplier, []).append(r)
    # write a small index file
    idx = {'groups': {k: len(v) for k,v in grouped.items()}, 'records_total': len(records), 'files': args.excel}
    Path('po_index.json').write_text(json.dumps(idx, indent=2))
    print(f"Imported {len(records)} rows across {len(grouped)} fournisseurs. Index saved to po_index.json")


def cmd_generate(args):
    # load index and regenerate groups from actual extraction
    records = read_and_extract_rows(args.excel)
    # group by supplier ignoring case and spaces
    grouped = {}
    for r in records:
        # find any key that looks like fournisseur
        supplier = None
        for k, v in r.items():
            if isinstance(k, str) and 'fourn' in k.lower():
                supplier = v
                break
        if not supplier or pd.isna(supplier):
            supplier = 'UNKNOWN'
        grouped.setdefault(str(supplier), []).append(r)
    out_dir = Path(args.out_dir)
    i = 1
    for supplier, rows in grouped.items():
        po_no = f"PO/{2026}/{i:03d}"
        po_info = {'po_no': po_no, 'date': args.date or ''}
        safe_name = ''.join(c if c.isalnum() or c=='_' else '_' for c in supplier)
        out_path = out_dir / f"PO_{safe_name}_{i}.pdf"
        generate_po_for_supplier(args.template, str(out_path), supplier, rows, po_info, config_path='po_system/config.json')
        i += 1
    # update excels status
    # group row infos per source file
    for path in args.excel:
        p = Path(path)
        recs_for_file = [r for r in records if r.get('_source_file') == str(p)]
        if recs_for_file:
            update_excel_status(str(p), recs_for_file, status='Converti en BC')
    print(f"Generated {len(grouped)} PO(s) in {out_dir}")


def cmd_list(args):
    import json
    if Path('po_index.json').exists():
        print(Path('po_index.json').read_text())
    else:
        print('No index found. Run import first.')


def cmd_validate(args):
    """Mark rows for a given supplier as having a specific status.
    """
    if not args.supplier:
        print('Please specify --supplier name to validate.');
        return
    status = args.status or 'Validé'
    # re-read records to know which rows correspond to this supplier
    records = read_and_extract_rows(args.excel)
    to_update = []
    for r in records:
        # determine supplier field value
        sup = None
        for k,v in r.items():
            if isinstance(k, str) and 'fourn' in k.lower():
                sup = v
                break
        if sup and args.supplier.lower() in str(sup).lower():
            to_update.append(r)
    if not to_update:
        print('No matching rows found for supplier', args.supplier)
        return
    # update each related excel
    seen_files = set()
    for rec in to_update:
        path = rec.get('_source_file')
        if path not in seen_files:
            update_excel_status(path, [rec], status=status)
            seen_files.add(path)
    print(f"Updated {len(to_update)} rows to status '{status}'")
        # Not implementing per-row fine-grained mapping in this quick script


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd')
    imp = sub.add_parser('import')
    imp.add_argument('--excel', nargs='+', required=True)
    gen = sub.add_parser('generate')
    gen.add_argument('--template', required=True)
    gen.add_argument('--out-dir', default='./output')
    gen.add_argument('--excel', nargs='+', required=True)
    gen.add_argument('--date', required=False)
    ls = sub.add_parser('list')
    val = sub.add_parser('validate')
    val.add_argument('--excel', nargs='+', required=False, default=[])
    val.add_argument('--supplier', required=False, help='Supplier name to update')
    val.add_argument('--status', required=False, help='Status to write (Validé, Refusé, etc)')

    args = parser.parse_args()
    if args.cmd == 'import':
        cmd_import(args)
    elif args.cmd == 'generate':
        cmd_generate(args)
    elif args.cmd == 'list':
        cmd_list(args)
    elif args.cmd == 'validate':
        cmd_validate(args)
    else:
        parser.print_help()

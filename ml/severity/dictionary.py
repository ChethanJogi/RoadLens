"""Rebuild selected context code labels from the pinned official XLSX guide."""
import json
from pathlib import Path
from .data import ROOT, CATEGORICAL


def run():
    import openpyxl
    book = openpyxl.load_workbook(ROOT / 'data/external/stats19/data-guide.xlsx', read_only=True, data_only=True)
    options = {name: {} for name in CATEGORICAL}
    for table, field, code, label, *_ in book['2024_code_list'].iter_rows(min_row=2, values_only=True):
        if table == 'collision' and field in options and isinstance(code, (int, float)) and label:
            options[field][str(int(code))] = str(label)
    if any(not values for values in options.values()):
        raise ValueError('Official dictionary is missing required feature labels')
    path = ROOT / 'ml/severity/options.json'
    path.write_text(json.dumps(options, indent=2) + '\n', encoding='utf-8')
    print('Official code dictionaries:', len(options))

if __name__ == '__main__': run()

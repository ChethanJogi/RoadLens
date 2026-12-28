"""Stage the 2023–2025 Bengaluru Traffic Police station CSVs for manual review."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
from pathlib import Path

FIELD_MAP = {
    2023: {'fatal_crashes': '2023 - fatal cases', 'non_fatal_crashes': '2023 - non-fatal',
           'total_crashes': '2023 - total cases', 'killed': '2023 - killed people', 'injured': '2023 - injured people'},
    2024: {'fatal_crashes': '2024-fatal crashes', 'non_fatal_crashes': '2024-non fatal', 'total_crashes': '2024-total crashes'},
    2025: {'fatal_crashes': '2025-fatal crashes', 'non_fatal_crashes': '2025-non fatal', 'total_crashes': '2025-total crashes'},
}
OUTPUT_FIELDS = ['scope', 'region', 'zone', 'year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes', 'source']


def inspect_csv(content: bytes, year: int) -> tuple[list[dict], dict]:
    fields = FIELD_MAP[year]
    reader = csv.DictReader(io.StringIO(content.decode('utf-8-sig')), strict=True)
    headers = [' '.join(name.casefold().split()) for name in (reader.fieldnames or [])]
    required = {'station', 'zone', 'sub-division', *fields.values()}
    if len(set(headers)) != len(headers) or not required.issubset(headers):
        raise ValueError(f'Unexpected headers. Missing fields: {", ".join(sorted(required - set(headers))) or "none (duplicate headers)"}.')
    reader.fieldnames = headers
    rows, seen, aggregate = [], set(), None
    for number, row in enumerate(reader, 2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f'Row {number} has the wrong column count.')
        name = ' '.join(row['station'].split())
        zone = ' '.join(row['zone'].split())
        if not name and not any(row.values()):
            continue
        aggregate_names = ('total', 'grand total', 'overall total')
        is_total = name.casefold() in aggregate_names or (not name and zone.casefold() in aggregate_names)
        if not is_total and (not name or not zone or not row['sub-division'].strip()):
            raise ValueError(f'Row {number} is missing station, zone or sub-division.')
        counts = {}
        for key, heading in fields.items():
            value = row[heading].strip()
            if not value and key in ('killed', 'injured'):
                continue
            if not re.fullmatch(r'[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+', value):
                raise ValueError(f'Row {number} has an invalid count in {heading}.')
            counts[key] = int(value.replace(',', ''))
        if counts['fatal_crashes'] + counts['non_fatal_crashes'] != counts['total_crashes']:
            raise ValueError(f'Row {number} has inconsistent fatal, non-fatal and total crashes.')
        if is_total:
            if aggregate is not None:
                raise ValueError('More than one aggregate row. Review the source table before importing.')
            aggregate = counts
            continue
        key = name.casefold()
        if key in seen:
            raise ValueError(f'Duplicate station name at row {number}: {name}. Review station jurisdictions.')
        seen.add(key)
        rows.append({'scope': 'Bengaluru station', 'region': name, 'zone': zone, 'year': year,
                     'source': 'Bengaluru Traffic Police (OpenCity)', **counts})
    if not rows:
        raise ValueError('No station rows.')
    totals = {key: sum(row[key] for row in rows) for key in fields if all(key in row for row in rows)}
    if aggregate and any(value != aggregate[key] for key, value in totals.items() if key in aggregate):
        raise ValueError('Station totals do not reconcile with the source aggregate row.')
    return rows, {'year': year, 'stations': len(rows), 'totals': totals, 'source_aggregate_present': aggregate is not None,
                  'missing_person_counts': {key: sum(key not in row for row in rows) for key in ('killed', 'injured')}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--year', required=True, type=int, choices=FIELD_MAP)
    parser.add_argument('--output', type=Path, help='Optional new staging CSV path')
    args = parser.parse_args()
    try:
        rows, summary = inspect_csv(args.source.read_bytes(), args.year)
        if args.output:
            with args.output.open('x', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS)
                writer.writeheader()
                writer.writerows(rows)
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        parser.exit(1, f'Station CSV rejected: {error}\n')
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

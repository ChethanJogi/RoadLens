"""Validation checks that return structured results instead of printing only."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pandas as pd

from .schema import KNOWN_NAME_VARIANTS, OUTPUT_TABLES, TABLES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, 'data', 'raw')
FILES_DIR = os.path.join(ROOT, 'files')


def sha256(path: str) -> str:
    h = hashlib.sha256()
    # Git checks text CSVs out with LF on every platform. Hash the canonical bytes
    # too, so a Windows source copy with CRLF produces the same published digest.
    if Path(path).suffix.lower() == '.csv':
        with open(path, 'rb') as f:
            h.update(f.read().replace(b'\r\n', b'\n').replace(b'\r', b'\n'))
    else:
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
    return h.hexdigest()


def table_path(name: str) -> str:
    for base in (FILES_DIR, RAW_DIR):
        p = os.path.join(base, name)
        if os.path.exists(p):
            return p
    return os.path.join(FILES_DIR, name)


def relative_path(path: str) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(Path(ROOT).resolve()).as_posix()
    except ValueError:
        # Test fixtures and external imports may be on another drive. Keep reports
        # deterministic and avoid emitting a machine-specific absolute path.
        return 'external/' + resolved.name


def validate_table(path: str, spec: dict) -> dict:
    result = {'file': relative_path(path), 'label': spec.get('label', ''), 'errors': [], 'warnings': [],
              'missing': {}, 'checks': {}}
    if not os.path.exists(path):
        result['errors'].append('file not found')
        return result
    try:
        df = pd.read_csv(path, dtype={'year': int} if 'year' in spec.get('required', []) else None)
    except Exception as exc:
        result['errors'].append(f'cannot read CSV: {exc}')
        return result
    result['rows'] = int(len(df))
    result['columns'] = list(df.columns)
    result['sha256'] = sha256(path)
    missing_cols = [c for c in spec.get('required', []) if c not in df.columns]
    if missing_cols:
        result['errors'].append('missing required columns: ' + ', '.join(missing_cols))
    result['checks']['duplicate_rows'] = int(df.duplicated().sum())
    if result['checks']['duplicate_rows']:
        result['warnings'].append(f"{result['checks']['duplicate_rows']} duplicate full rows")
    keys = [k for k in spec.get('keys', []) if k in df.columns]
    if keys:
        dup_keys = int(df.duplicated(subset=keys).sum())
        result['checks']['duplicate_keys'] = dup_keys
        if dup_keys:
            result['errors'].append(f'{dup_keys} duplicate keys on {keys}')
    miss = df.isna().sum()
    result['missing'] = {c: int(n) for c, n in miss.items() if n > 0}
    for c in spec.get('numeric', []):
        if c not in df.columns:
            continue
        raw = df[c]
        coerced = pd.to_numeric(raw, errors='coerce')
        bad = int((raw.notna() & coerced.isna()).sum())
        if bad:
            result['errors'].append(f'{c}: {bad} non-numeric values')
    for c in spec.get('non_negative', []):
        if c not in df.columns:
            continue
        num = pd.to_numeric(df[c], errors='coerce')
        neg = int((num < 0).sum())
        if neg:
            result['errors'].append(f'{c}: {neg} negative values')
    yr = spec.get('year_range')
    if yr and 'year' in df.columns:
        years = pd.to_numeric(df['year'], errors='coerce').dropna()
        result['years'] = sorted(set(int(y) for y in years))
        out = years[(years < yr[0]) | (years > yr[1])]
        if len(out):
            result['errors'].append(f'year outside {yr[0]}-{yr[1]}: {sorted(set(out.tolist()))}')
    if spec.get('allowed_scopes') and 'scope' in df.columns:
        bad_scopes = sorted(set(df['scope'].dropna()) - set(spec['allowed_scopes']))
        if bad_scopes:
            result['warnings'].append('unexpected scopes: ' + ', '.join(bad_scopes))
    if spec.get('allowed_groups') and 'feature_group' in df.columns:
        bad_groups = sorted(set(df['feature_group'].dropna()) - set(spec['allowed_groups']))
        if bad_groups:
            result['errors'].append('unexpected feature groups: ' + ', '.join(bad_groups))
    cons = spec.get('consistency')
    if cons:
        left, right = cons['sum'], cons['equals']
        if all(c in df.columns for c in left + [right]):
            a = pd.to_numeric(df[left[0]], errors='coerce')
            b = pd.to_numeric(df[left[1]], errors='coerce')
            t = pd.to_numeric(df[right], errors='coerce')
            both = a.notna() & b.notna() & t.notna()
            bad = int((both & ((a + b) != t)).sum())
            result['checks']['sum_consistency_violations'] = bad
            if bad:
                result['errors'].append(f'{bad} rows where {left[0]} + {left[1]} != {right}')
            partial = int((~both & (t.notna())).sum())
            result['checks']['rows_without_full_breakdown'] = partial
    return result


def cross_checks(results: dict) -> list[dict]:
    """Checks that need more than one table."""
    out = []
    long_path = table_path('karnataka_bengaluru_accidents_long.csv')
    feat_path = table_path('karnataka_accident_features_long.csv')
    if not (os.path.exists(long_path) and os.path.exists(feat_path)):
        return out
    long_df = pd.read_csv(long_path)
    feat_df = pd.read_csv(feat_path)
    units_long = set(long_df[long_df['scope'] == 'Karnataka district/unit']['region'].dropna())
    units_feat = set(feat_df['region'].dropna())
    only_long = sorted(units_long - units_feat)
    only_feat = sorted(units_feat - units_long)
    out.append({'check': 'region names match between totals and feature tables', 'status': 'pass' if not (only_long or only_feat) else 'warn',
                'detail': {'only_in_totals': only_long, 'only_in_features': only_feat}})
    for name in only_feat:
        if name in KNOWN_NAME_VARIANTS:
            out.append({'check': f'known name variant: {name}', 'status': 'warn', 'detail': KNOWN_NAME_VARIANTS[name]})
    # year availability for the model inputs
    cov = long_df[long_df['scope'] == 'Karnataka district/unit'].groupby('year')[
        ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes']].count()
    incomplete = {str(int(y)): [c for c in cov.columns if cov.loc[y, c] == 0] for y in cov.index if (cov.loc[y] == 0).any()}
    if incomplete:
        out.append({'check': 'model input availability by year', 'status': 'info',
                    'detail': {'years_without_column': incomplete,
                               'note': '2020-2022 rows have only total_crashes and killed. Chronological training uses those two inputs.'}})
    # Vijayanagara early years
    vij = long_df[(long_df['region'] == 'Vijayanagara') & (long_df['scope'] == 'Karnataka district/unit')]
    if len(vij):
        missing_years = sorted(set(range(2020, 2025)) - set(vij['year'].astype(int)))
        if missing_years:
            out.append({'check': 'Vijayanagara early years', 'status': 'warn',
                        'detail': f'No rows for {missing_years} (district formed in 2021). Kept blank, not zero-filled.'})
    return out


def validate_all() -> dict:
    tables = {}
    for name, spec in {**TABLES, **OUTPUT_TABLES}.items():
        path = table_path(name)
        tables[name] = validate_table(path, spec)
    cross = cross_checks(tables)
    errors = sum(len(t['errors']) for t in tables.values())
    warnings = sum(len(t['warnings']) for t in tables.values()) + sum(1 for c in cross if c['status'] == 'warn')
    return {
        'tables': tables,
        'cross_checks': cross,
        'summary': {'tables': len(tables), 'errors': errors, 'warnings': warnings,
                    'ok': errors == 0},
    }

"""Model registry: stores versions and status; promotion and rollback are explicit."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTIFACTS = os.path.join(ROOT, 'ml', 'artifacts')
REPORTS = os.path.join(ROOT, 'ml', 'reports')
REGISTRY_PATH = os.path.join(ARTIFACTS, 'registry.json')


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def empty_registry() -> dict:
    return {
        'schema': 1, 'updated': None,
        'active_forecast': None, 'explanation_model': None,
        'forecast_history': [], 'models': {},
    }


def load_registry(path: str | None = None) -> dict:
    p = path or REGISTRY_PATH
    if not os.path.exists(p):
        return empty_registry()
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def save_registry(reg: dict, path: str | None = None) -> str:
    p = path or REGISTRY_PATH
    directory = os.path.dirname(os.path.abspath(p))
    os.makedirs(directory, exist_ok=True)
    reg['updated'] = now_iso()
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=directory, delete=False) as f:
            temp = f.name
            json.dump(reg, f, indent=2, sort_keys=False)
            f.write('\n')
        os.replace(temp, p)
        temp = None
    finally:
        if temp is not None:
            os.unlink(temp)
    return p


def register_model(reg: dict, model_id: str, entry: dict) -> dict:
    """Add or update a model entry. Never changes the active model."""
    old = reg['models'].get(model_id, {})
    merged = {**old, **entry}
    merged.setdefault('status', 'candidate')
    merged.setdefault('registered_at', now_iso())
    reg['models'][model_id] = merged
    return merged


def promote_forecast(reg: dict, model_id: str, actor: str = 'system', reason: str = '') -> dict:
    """Explicitly make model_id the active forecast model. Records the change in history."""
    if model_id not in reg['models']:
        raise KeyError(f'unknown model: {model_id}')
    previous = reg.get('active_forecast')
    if previous and previous in reg['models'] and previous != model_id:
        reg['models'][previous]['status'] = 'retired'
    reg['models'][model_id]['status'] = 'active_forecast'
    reg['active_forecast'] = model_id
    reg['forecast_history'].append({'time': now_iso(), 'action': 'promote', 'to': model_id,
                                    'from': previous, 'actor': actor, 'reason': reason})
    return reg['models'][model_id]


def rollback_forecast(reg: dict, model_id: str, actor: str = 'system', reason: str = '') -> dict:
    if model_id not in reg['models']:
        raise KeyError(f'unknown model: {model_id}')
    previous = reg.get('active_forecast')
    if previous == model_id:
        raise ValueError('model is already the active forecast model')
    if previous and previous in reg['models']:
        reg['models'][previous]['status'] = 'retired'
    reg['models'][model_id]['status'] = 'active_forecast'
    reg['active_forecast'] = model_id
    reg['forecast_history'].append({'time': now_iso(), 'action': 'rollback', 'to': model_id,
                                    'from': previous, 'actor': actor, 'reason': reason})
    return reg['models'][model_id]


def public_summary(reg: dict) -> dict:
    """Small summary for the API and frontend."""
    return {
        'active_forecast': reg.get('active_forecast'),
        'explanation_model': reg.get('explanation_model'),
        'updated': reg.get('updated'),
        'models': [
            {k: v for k, v in m.items() if k not in ('artifact_path', 'notes')}
            | {'id': mid}
            for mid, m in reg.get('models', {}).items()
        ],
    }

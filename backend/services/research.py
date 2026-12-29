"""Read-only, versioned research evidence. No promotion or prediction serving."""
import hashlib
import json
from pathlib import Path
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[2]
FILES = {'severity_explanations': ROOT / 'ml/artifacts/severity/explanations.json',
         'severity': ROOT / 'ml/artifacts/severity/evaluation.json',
         'forecast': ROOT / 'ml/reports/phase5/forecast-experiment.json',
         'intelligence': ROOT / 'ml/reports/phase5/context-associations.json'}


def summary():
    try:
        body = {name: json.loads(path.read_text(encoding='utf-8')) for name, path in FILES.items()}
    except (OSError, ValueError):
        raise HTTPException(503, 'Research evaluation artifacts unavailable') from None
    body['severity']['prediction_enabled'] = False
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
    return {'research_version': 'phase5-' + digest, **body}

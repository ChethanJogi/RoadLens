"""Regenerate the offline research evidence from the same backend artifacts."""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.services.research import summary


def main():
    path = ROOT / 'files/roadlens-site/research-data.js'
    path.write_text('window.ROADLENS_RESEARCH = ' + json.dumps(summary(), separators=(',', ':'), allow_nan=False) + ';\n', encoding='utf-8')
    print('Research snapshot:', summary()['research_version'])

if __name__ == '__main__':main()

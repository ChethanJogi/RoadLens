"""Optional LLM rephrasing adapter. No key means no LLM: the deterministic assistant
stays active. The LLM never receives database access, tools or raw user SQL; it only
sees the verified tool output already computed by the deterministic assistant."""
from __future__ import annotations

import json
import urllib.request

from ..config import settings

SAFE_SYSTEM = (
    'You are the RoadLens assistant. Rephrase the verified answer in simple English, '
    'keeping every number exactly as given. Do not add numbers, causes, forecasts or claims '
    'that are not in the data. '
    'Keep the answer under 90 words.'
)


def configured() -> bool:
    return bool(settings.gemini_api_key or settings.openai_api_key)


def rephrase(base: dict) -> str | None:
    payload = {
        'verified_answer': base['answer'],
        'source': base['source'],
        'period': base['period'],
    }
    user_msg = 'Verified data (JSON):\n' + json.dumps(payload, ensure_ascii=False)
    if settings.gemini_api_key:
        model = settings.llm_model or 'gemini-2.0-flash'
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={settings.gemini_api_key}'
        body = {
            'system_instruction': {'parts': [{'text': SAFE_SYSTEM}]},
            'contents': [{'role': 'user', 'parts': [{'text': user_msg}]}],
            'generationConfig': {'temperature': 0.1, 'maxOutputTokens': 220},
        }
        req = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=settings.llm_timeout) as r:
            data = json.loads(r.read().decode('utf-8'))
        return data['candidates'][0]['content']['parts'][0]['text'].strip()
    if settings.openai_api_key:
        model = settings.llm_model or 'gpt-4o-mini'
        body = {
            'model': model,
            'temperature': 0.1,
            'max_tokens': 240,
            'messages': [{'role': 'system', 'content': SAFE_SYSTEM}, {'role': 'user', 'content': user_msg}],
        }
        req = urllib.request.Request('https://api.openai.com/v1/chat/completions', data=json.dumps(body).encode('utf-8'),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + settings.openai_api_key})
        with urllib.request.urlopen(req, timeout=settings.llm_timeout) as r:
            data = json.loads(r.read().decode('utf-8'))
        return data['choices'][0]['message']['content'].strip()
    return None

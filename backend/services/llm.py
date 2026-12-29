"""Opt-in provider summaries grounded exclusively in validated RoadLens tool results."""
from __future__ import annotations

import json
import os
import re
import urllib.request

from ..config import settings

SAFE_SYSTEM = (
    'You write a short explanation of a verified RoadLens analytical result. '
    'Use only the JSON evidence object supplied by the server. Do not answer a user query, '
    'add facts, numbers, years, causes, citations, recommendations, SQL, code or external knowledge. '
    'Explain what the supplied result says and one limitation already present in the evidence. '
    'Do not infer causation or convert counts to risk/probability. Return exactly JSON with keys '
    'summary, explanation, evidence_refs. evidence_refs must be ["R1"]. The verified result and its '
    'citation remain authoritative; if the evidence is insufficient, use a brief insufficiency statement.'
)


def configured() -> bool:
    provider = os.environ.get('ROADLENS_LLM_PROVIDER', '').strip()
    key = settings.openai_api_key if provider == 'openai' else settings.gemini_api_key if provider == 'gemini' else ''
    return os.environ.get('ROADLENS_LLM_ENABLED', '0') == '1' and bool(settings.llm_model) and provider in ('openai', 'gemini') and bool(key)


def _extract_text(provider: str, data: dict) -> str:
    if provider == 'gemini':
        return data['candidates'][0]['content']['parts'][0]['text']
    return data['choices'][0]['message']['content']


def _validate(result: object, evidence_text: str) -> dict | None:
    if not isinstance(result, dict) or set(result) != {'summary', 'explanation', 'evidence_refs'}:
        return None
    summary, explanation = result['summary'], result['explanation']
    if (not isinstance(summary, str) or not isinstance(explanation, str)
            or not summary.strip() or not explanation.strip()
            or len(summary) > 360 or len(explanation) > 600
            or not isinstance(result['evidence_refs'], list) or result['evidence_refs'] != ['R1']):
        return None
    # Generated prose cannot introduce numeric values absent from the deterministic tool result.
    numbers = lambda text: {token.replace(',', '') for token in re.findall(r'(?<![A-Za-z])\d[\d,]*(?:\.\d+)?%?', text)}
    if not numbers(summary + ' ' + explanation).issubset(numbers(evidence_text)):
        return None
    return {'summary': summary.strip(), 'explanation': explanation.strip(), 'evidence_refs': ['R1']}


def summarize(base: dict) -> dict | None:
    """Ask an opted-in provider to explain one bounded, already-computed answer.

    The raw user question and conversation history are never sent. All facts and the
    citation were selected server-side; provider output is display text only.
    """
    if not configured():
        return None
    provider = os.environ.get('ROADLENS_LLM_PROVIDER', '').strip()
    model = settings.llm_model
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}', model):
        return None
    evidence = {
        'intent': base.get('intent'),
        'verified_answer': base.get('answer', ''),
        'period': base.get('period', ''),
        'source': base.get('source', ''),
        'tool_data': base.get('tool_data', {}),
        'chart': base.get('chart'),
        'citation': base.get('citation_evidence', 'R1'),
        'limitations': base.get('limitations', []),
    }
    evidence_text = json.dumps(evidence, ensure_ascii=False, sort_keys=True)
    if len(evidence_text) > 12000:
        return None
    user_message = json.dumps({'evidence_id': 'R1', 'evidence': evidence}, ensure_ascii=False, sort_keys=True)
    if provider == 'gemini':
        url = 'https://generativelanguage.googleapis.com/v1beta/models/' + model + ':generateContent'
        headers = {'Content-Type': 'application/json', 'x-goog-api-key': settings.gemini_api_key}
        body = {'systemInstruction': {'parts': [{'text': SAFE_SYSTEM}]},
                'contents': [{'role': 'user', 'parts': [{'text': user_message}]}],
                'generationConfig': {'maxOutputTokens': 260, 'responseMimeType': 'application/json'}}
    else:
        url = 'https://api.openai.com/v1/chat/completions'
        headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + settings.openai_api_key}
        body = {'model': model, 'messages': [{'role': 'system', 'content': SAFE_SYSTEM},
                                               {'role': 'user', 'content': user_message}],
                'max_completion_tokens': 260, 'response_format': {'type': 'json_object'}}

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise ValueError('Provider redirects are not allowed')

    request = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), headers=headers)
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(request, timeout=max(1, min(settings.llm_timeout, 20))) as response:
        raw = response.read(16385)
    if len(raw) > 16384:
        return None
    outer = json.loads(raw)
    generated = json.loads(_extract_text(provider, outer))
    return _validate(generated, evidence_text)

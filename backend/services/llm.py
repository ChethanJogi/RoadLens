"""Opt-in provider adapter. Providers select presentation only, never facts/tools."""
import json
import os
import re
import urllib.request
from ..config import settings

SAFE_SYSTEM = 'Return exactly one JSON object: {"style":"concise"} or {"style":"detailed"}. You select presentation only. Do not output facts, tools, code or extra keys.'


def configured():
    provider = os.environ.get('ROADLENS_LLM_PROVIDER', '').strip()
    return (os.environ.get('ROADLENS_LLM_ENABLED', '0') == '1' and bool(settings.llm_model)
            and provider in ('openai','gemini') and bool(settings.openai_api_key if provider == 'openai' else settings.gemini_api_key))


def select_style(base):
    if not configured(): return None
    model = settings.llm_model
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}', model): return None
    message = json.dumps({'verified_answer': base['answer'], 'source':base['source'], 'period':base['period']})
    provider = os.environ.get('ROADLENS_LLM_PROVIDER')
    if provider == 'gemini':
        url = 'https://generativelanguage.googleapis.com/v1beta/models/' + model + ':generateContent'
        headers = {'Content-Type':'application/json','x-goog-api-key':settings.gemini_api_key}
        body = {'systemInstruction':{'parts':[{'text':SAFE_SYSTEM}]}, 'contents':[{'role':'user','parts':[{'text':message}]}], 'generationConfig':{'maxOutputTokens':80,'responseMimeType':'application/json'}}
    else:
        url = 'https://api.openai.com/v1/chat/completions'
        headers = {'Content-Type':'application/json','Authorization':'Bearer '+settings.openai_api_key}
        body = {'model':model,'messages':[{'role':'system','content':SAFE_SYSTEM},{'role':'user','content':message}], 'max_completion_tokens':100}
    class SameHostRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise ValueError('Provider redirects are not allowed')
    opener = urllib.request.build_opener(SameHostRedirect)
    request = urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers)
    with opener.open(request,timeout=max(1,min(settings.llm_timeout,20))) as response:
        raw=response.read(65537)
    if len(raw)>65536: return None
    data=json.loads(raw)
    text=data['candidates'][0]['content']['parts'][0]['text'] if provider=='gemini' else data['choices'][0]['message']['content']
    result=json.loads(text)
    if not isinstance(result,dict) or set(result)!={'style'} or result['style'] not in ('concise','detailed'): return None
    return result['style']

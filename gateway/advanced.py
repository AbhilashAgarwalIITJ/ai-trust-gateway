"""V2 detection and provider adapters. No external service is needed in demo mode."""
from __future__ import annotations

import re
from urllib.parse import urlsplit
import httpx

from .core import Match, Rejected, RuleDetector


def loopback_url(url: str) -> str:
    """Accept an administrator-configured loopback base URL, never a request URL."""
    u = urlsplit(url)
    if (u.scheme != 'http' or u.hostname != '127.0.0.1' or not u.port
            or u.username or u.password or u.path not in ('', '/') or u.query or u.fragment):
        raise ValueError('Use a loopback HTTP base URL such as http://127.0.0.1:5002')
    return url.rstrip('/')


# This is a deliberately small, documented, English synthetic-data policy pack.
# It is not a semantic classifier or a general sensitive-information detector.
CONTEXT_RULES = (
    (re.compile(r'(?i)\bEMP-\d{5}\b'), 'EMPLOYEE_ID', 'tokenize'),
    (re.compile(r'(?i)\bCASE-\d{5}\b'), 'CASE_ID', 'tokenize'),
    (re.compile(r'(?i)\bunreleased\s+(?:product\s+roadmap|pricing\s+strategy|design\s+specification)\b'), 'CONFIDENTIAL_CONTEXT', 'block'),
    (re.compile(r'(?i)\binternal\s+margin\s+\d{1,3}(?:\.\d+)?%'), 'MARGIN', 'redact'),
)


class AdvancedDetector:
    """Add domain-pattern policies and an optional local detection engine to V1."""
    def __init__(self, engine=None):
        self.engine = engine
        self.rules = RuleDetector()
        self.name = 'rules + context pack + Presidio' if engine else 'rules + synthetic context pack'

    def detect(self, text, policy):
        matches = self.rules.detect(text, policy)
        for regex, category, action in CONTEXT_RULES:
            matches.extend(Match(m.start(), m.end(), category, action) for m in regex.finditer(text))
        if self.engine is not None:
            # Failure must propagate: never silently downgrade to V1 rules.
            matches.extend(self.engine.detect(text, policy))
        return matches


# Map the selected Presidio recognizers to wrapper-owned policy actions. The
# wrapper, not the external analyzer, controls token creation and restoration.
ENTITY_ACTIONS = {
    'PERSON': ('PERSON', 'tokenize'),
    'EMAIL_ADDRESS': ('EMAIL', 'tokenize'),
    'PHONE_NUMBER': ('PHONE', 'tokenize'),
    'CREDIT_CARD': ('CREDIT_CARD', 'redact'),
    'US_SSN': ('GOV_ID', 'redact'),
    'IBAN_CODE': ('BANK_ID', 'redact'),
    'IP_ADDRESS': ('IP_ADDRESS', 'tokenize'),
    'LOCATION': ('LOCATION', 'tokenize'),
}


class PresidioDetector:
    """Call the self-hosted Analyzer REST API on loopback; no remote raw-data processor."""
    def __init__(self, base_url, transport=None):
        self.url = loopback_url(base_url) + '/analyze'
        self.transport = transport

    def detect(self, text, policy):
        if not text.strip():
            return []
        try:
            with httpx.Client(timeout=httpx.Timeout(15, connect=3), trust_env=False,
                              follow_redirects=False, transport=self.transport) as client:
                r = client.post(self.url, json={'text': text, 'language': 'en',
                    'entities': list(ENTITY_ACTIONS), 'score_threshold': 0.5})
                if r.status_code != 200:
                    raise Rejected('presidio_unavailable')
                items = r.json()
            if not isinstance(items, list) or len(items) > 5000:
                raise Rejected('invalid_presidio_result')
            out = []
            for item in items:
                if not isinstance(item, dict):
                    raise Rejected('invalid_presidio_result')
                entity, start, end, score = (item.get(k) for k in ('entity_type', 'start', 'end', 'score'))
                if (entity not in ENTITY_ACTIONS or type(start) is not int or type(end) is not int
                        or not 0 <= start < end <= len(text) or type(score) not in (float, int)
                        or not 0.5 <= score <= 1):
                    raise Rejected('invalid_presidio_result')
                category, action = ENTITY_ACTIONS[entity]
                out.append(Match(start, end, category, action))
            return out
        except Rejected:
            raise
        except Exception:
            raise Rejected('presidio_unavailable') from None


class AdvancedOfflineProvider:
    name = 'v2-offline-echo'
    def complete(self, sanitized_text):
        return sanitized_text


class LiteLLMProvider:
    """Send only the wrapper-approved text to a separately configured local proxy."""
    name = 'litellm-local-proxy'
    def __init__(self, base_url, api_key, model, transport=None):
        self.url = loopback_url(base_url) + '/v1/chat/completions'
        if not api_key or not model:
            raise ValueError('Explicit LiteLLM key and model alias required')
        self.api_key, self.model, self.transport = api_key, model, transport

    def complete(self, sanitized_text):
        try:
            with httpx.Client(timeout=httpx.Timeout(60, connect=5), trust_env=False,
                              follow_redirects=False, transport=self.transport) as client:
                r = client.post(self.url, headers={'Authorization': 'Bearer ' + self.api_key},
                    json={'model': self.model, 'messages': [{'role': 'user', 'content': sanitized_text}],
                          'stream': False, 'max_tokens': 1024})
                if r.status_code != 200:
                    raise Rejected('litellm_unavailable')
                choices = r.json().get('choices')
            if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
                raise Rejected('unsupported_provider_output')
            choice = choices[0]
            message = choice.get('message')
            if (choice.get('finish_reason') != 'stop' or not isinstance(message, dict)
                    or message.get('role') != 'assistant' or message.get('tool_calls')
                    or message.get('function_call') or message.get('refusal')
                    or not isinstance(message.get('content'), str)):
                raise Rejected('unsupported_provider_output')
            return message['content']
        except Rejected:
            raise
        except Exception:
            raise Rejected('litellm_unavailable') from None

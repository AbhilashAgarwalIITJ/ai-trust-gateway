"""Policy enforcement and scoped restoration. No model or network dependency here."""
from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import secrets
from threading import RLock
import time
import unicodedata
from typing import Protocol

from cryptography.fernet import Fernet


class Rejected(Exception):
    """A fixed, content-free rejection code safe for a client or audit event."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Principal:
    tenant: str
    user: str
    can_restore: bool = True


@dataclass(frozen=True)
class Match:
    start: int
    end: int
    category: str
    action: str


TOKEN = re.compile(r"\[T_[A-Z_]+_[0-9a-f]{24}\]")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w.-])", re.I)
PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")
SECRET = re.compile(r"(?i)(?:api[_ -]?key|password|secret)\s*[:=]\s*\S+")


def normalize(text: str) -> str:
    if any(unicodedata.category(c) == 'Cf' or (unicodedata.category(c) == 'Cc' and c not in '\n\r\t') for c in text):
        raise Rejected('unsupported_control_characters')
    text = unicodedata.normalize('NFKC', text)
    if '[T_' in text:
        raise Rejected('reserved_token_syntax')
    return text


class Detector(Protocol):
    def detect(self, text: str, policy: dict) -> list[Match]: ...


class RuleDetector:
    """Limited deterministic baseline; NOT a general PII or semantics detector."""
    def detect(self, text: str, policy: dict) -> list[Match]:
        matches = []
        for regex, category, action in [(EMAIL, 'EMAIL', 'tokenize'), (PHONE, 'PHONE', 'tokenize'), (SECRET, 'SECRET', 'block')]:
            for m in regex.finditer(text):
                if category == 'PHONE' and not 10 <= len(re.sub(r'\D', '', m.group())) <= 15:
                    continue
                matches.append(Match(m.start(), m.end(), category, action))
        for rule in policy['terms']:
            # Literal matching avoids loading executable regex from customer policy.
            regex = re.compile(r'(?<!\w)' + re.escape(rule['value']) + r'(?!\w)', re.I)
            matches.extend(Match(m.start(), m.end(), rule['category'], rule['action']) for m in regex.finditer(text))
        return matches


def load_policies(directory: Path) -> dict:
    policies = {}
    for path in sorted(directory.glob('*.json')):
        policy = json.loads(path.read_text())
        if set(policy) != {'tenant', 'name', 'version', 'terms'} or not isinstance(policy['terms'], list):
            raise ValueError('Invalid policy schema')
        if not re.fullmatch(r'[a-z0-9_-]{1,50}', policy['tenant']) or policy['tenant'] in policies:
            raise ValueError('Invalid or duplicate tenant')
        if not isinstance(policy['version'], str) or not policy['version']:
            raise ValueError('Policy version required')
        for rule in policy['terms']:
            if set(rule) != {'value','category','action'} or rule['action'] not in {'tokenize','redact','block'}:
                raise ValueError('Invalid rule')
            if not isinstance(rule['value'],str) or not rule['value'] or not re.fullmatch(r'[A-Z_]{1,30}',rule['category']):
                raise ValueError('Invalid literal or category')
            normalize(rule['value'])
        policies[policy['tenant']] = policy
    if not policies:
        raise ValueError('No policies configured')
    return policies


@dataclass
class Session:
    principal: Principal
    deadline: float
    # Only encrypted values are retained. No plaintext reverse index.
    values: dict[str, bytes] = field(default_factory=dict)


class MemoryVault:
    """Encrypted, process-local demo store. Restart discards all sessions and keys."""
    def __init__(self, ttl: float = 900, clock=time.monotonic):
        self.ttl, self.clock = ttl, clock
        self._cipher = Fernet(Fernet.generate_key())
        self._sessions: dict[str, Session] = {}
        self._lock = RLock()

    def _prune(self):
        for sid in list(self._sessions):
            if self._sessions[sid].deadline <= self.clock():
                del self._sessions[sid]

    def _get(self, principal, sid):
        self._prune()
        session = self._sessions.get(sid)
        if not session or (session.principal.tenant, session.principal.user) != (principal.tenant, principal.user):
            raise Rejected('session_unavailable')
        return session

    def create(self, principal: Principal):
        with self._lock:
            self._prune()
            if len(self._sessions) >= 500:
                raise Rejected('session_capacity')
            sid = secrets.token_hex(24)
            self._sessions[sid] = Session(principal, self.clock()+self.ttl)
            return sid

    def check(self, principal, sid):
        with self._lock:
            self._get(principal, sid)

    def issue(self, principal, sid, category, raw):
        with self._lock:
            session = self._get(principal, sid)
            prefix = f'[T_{category}_'
            for token, value in session.values.items():
                if token.startswith(prefix) and self._cipher.decrypt(value).decode() == raw:
                    return token
            if len(session.values) >= 1000:
                raise Rejected('mapping_capacity')
            token = f'[T_{category}_{secrets.token_hex(12)}]'
            session.values[token] = self._cipher.encrypt(raw.encode())
            return token

    def restore(self, principal, sid, text, allowed):
        with self._lock:
            session = self._get(principal, sid)
            found = set(TOKEN.findall(text))
            if not found <= allowed or not found <= session.values.keys():
                raise Rejected('untrusted_output_token')
            if '[T_' in TOKEN.sub('', text):
                raise Rejected('malformed_output_token')
            if not principal.can_restore:
                return text
            # Single-pass substitution: restored values are never interpreted as tokens.
            return TOKEN.sub(lambda m: self._cipher.decrypt(session.values[m.group()]).decode(), text)

    def delete(self, principal, sid):
        with self._lock:
            self._get(principal, sid)
            del self._sessions[sid]


class MemoryAudit:
    """Bounded, metadata-only demo audit. Not durable compliance storage."""
    def __init__(self):
        self.events = deque(maxlen=1000)
        self.lock = RLock()

    def emit(self, principal, event):
        with self.lock:
            self.events.append((principal.tenant, principal.user, dict(event)))

    def list_for(self, principal):
        with self.lock:
            return [dict(e) for tenant,user,e in self.events if (tenant,user)==(principal.tenant,principal.user)][-30:]


class Provider(Protocol):
    name: str
    def complete(self, sanitized_text: str) -> str: ...


class MockProvider:
    name = 'offline-demonstration'
    def complete(self, sanitized_text):
        return 'Offline demonstration: the provider received only the following transformed text.\n\n' + sanitized_text


class Gateway:
    def __init__(self, policies, provider=None, detector=None, vault=None, audit=None, mode="basic"):
        self.policies = policies
        self.mode = mode
        self.provider = provider or MockProvider()
        self.detector = detector or RuleDetector()
        self.vault = vault or MemoryVault()
        self.audit = audit or MemoryAudit()

    def _scan(self, text, policy):
        matches = self.detector.detect(text, policy)
        for m in matches:
            if not (0 <= m.start < m.end <= len(text)) or not re.fullmatch(r'[A-Z_]{1,30}',m.category) or m.action not in {'block','redact','tokenize'}:
                raise Rejected('invalid_detector_result')
        return matches

    def run(self, principal, sid, text, *, send=False):
        correlation = secrets.token_hex(12)
        start = time.monotonic()
        policy = self.policies.get(principal.tenant)
        if policy is None:
            raise Rejected('policy_unavailable')
        event = {'request_id':correlation,'mode':self.mode,'policy_version':policy['version'],'provider':self.provider.name if send else 'none','action':'blocked'}
        try:
            self.vault.check(principal, sid)
            if not isinstance(text,str) or not 1 <= len(text) <= 50000:
                raise Rejected('input_size')
            text = normalize(text)
            matches = self._scan(text, policy)
            counts = dict(Counter(m.category for m in matches))
            event['categories'] = counts
            if any(m.action == 'block' for m in matches):
                raise Rejected('policy_block')
            # Merge overlapping spans. Any redaction dominates tokenization so a
            # larger token cannot later restore a smaller must-redact value.
            chosen = []
            for m in sorted(matches,key=lambda x:(x.start,x.end)):
                if chosen and m.start < chosen[-1].end:
                    prev=chosen.pop()
                    action='redact' if 'redact' in (m.action,prev.action) else 'tokenize'
                    category=prev.category if (prev.end-prev.start)>=(m.end-m.start) else m.category
                    chosen.append(Match(prev.start,max(prev.end,m.end),category,action))
                else:chosen.append(m)
            parts=[];last=0
            for m in sorted(chosen,key=lambda x:x.start):
                parts.append(text[last:m.start])
                parts.append('[REDACTED]' if m.action=='redact' else self.vault.issue(principal,sid,m.category,text[m.start:m.end]))
                last=m.end
            parts.append(text[last:]);sanitized=''.join(parts)
            # Exclude our own opaque tokens from the residual detector.
            if self._scan(TOKEN.sub('',sanitized),policy):
                raise Rejected('residual_detection')
            allowed = set(TOKEN.findall(sanitized))
            action='transformed' if chosen else 'allowed'
            response=None
            if send:
                # If audit storage is unavailable, no provider call is attempted.
                self.audit.emit(principal,{**event,'action':'egress_approved','categories':counts})
                output=self.provider.complete(sanitized)
                if not isinstance(output,str) or len(output)>100000:
                    raise Rejected('invalid_provider_output')
                # Validate non-token text for unsupported controls and normalize
                # width variants before both output inspection and release.
                normalize(TOKEN.sub('',output))
                output=unicodedata.normalize('NFKC',output)
                if self._scan(TOKEN.sub('',output),policy):
                    raise Rejected('output_policy_block')
                response=self.vault.restore(principal,sid,output,allowed)
            self.audit.emit(principal,{**event,'action':action,'elapsed_ms':round((time.monotonic()-start)*1000,2)})
            return {'request_id':correlation,'mode':self.mode,'action':action,'policy_version':policy['version'],'categories':counts,'sanitized_text':sanitized,'response':response,'provider':self.provider.name if send else 'none','restoration_allowed':principal.can_restore}
        except Exception as exc:
            code=exc.code if isinstance(exc,Rejected) else 'processing_unavailable'
            try:self.audit.emit(principal,{**event,'reason':code,'elapsed_ms':round((time.monotonic()-start)*1000,2)})
            except Exception:pass
            raise Rejected(code) from None

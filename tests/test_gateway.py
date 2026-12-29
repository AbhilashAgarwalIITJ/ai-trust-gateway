import json
from pathlib import Path
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient

from gateway.core import Gateway, MemoryVault, MemoryAudit, Principal, Rejected, RuleDetector, TOKEN, load_policies
from gateway.providers import AnthropicProvider
from gateway.app import create_app, DEMO_KEYS

ROOT=Path(__file__).resolve().parents[1]


class Spy:
    name='spy'
    def __init__(self,output=None):self.calls=[];self.output=output
    def complete(self,text):self.calls.append(text);return self.output if self.output is not None else text


class Tests(unittest.TestCase):
    def setUp(self):
        self.policies=load_policies(ROOT/'policies');self.p=Principal('manufacturing','alice');self.spy=Spy()
        self.g=Gateway(self.policies,provider=self.spy);self.sid=self.g.vault.create(self.p)

    def test_raw_values_never_reach_provider_and_restore_locally(self):
        text='Meera Rao meera@example.invalid Project Orion +91 98765 43210'
        out=self.g.run(self.p,self.sid,text,send=True)
        self.assertEqual(out['response'],text)
        for raw in ['Meera Rao','meera@example.invalid','Project Orion','98765']:
            self.assertNotIn(raw,self.spy.calls[0])

    def test_stable_tokens_same_session(self):
        a=self.g.run(self.p,self.sid,'Meera Rao')['sanitized_text'];b=self.g.run(self.p,self.sid,'Meera Rao')['sanitized_text']
        self.assertEqual(a,b)

    def test_tokens_differ_across_sessions(self):
        a=self.g.run(self.p,self.sid,'Meera Rao')['sanitized_text'];sid=self.g.vault.create(self.p)
        self.assertNotEqual(a,self.g.run(self.p,sid,'Meera Rao')['sanitized_text'])

    def test_cross_tenant_session_denied(self):
        with self.assertRaisesRegex(Rejected,'session_unavailable'):self.g.run(Principal('healthcare','alice'),self.sid,'hello',send=True)
        self.assertEqual(self.spy.calls,[])

    def test_cross_user_session_denied(self):
        with self.assertRaises(Rejected):self.g.run(Principal('manufacturing','bob'),self.sid,'hello')

    def test_viewer_does_not_restore(self):
        p=Principal('manufacturing','viewer',False);sid=self.g.vault.create(p)
        out=self.g.run(p,sid,'Meera Rao',send=True)
        self.assertIn('[T_PERSON_',out['response']);self.assertNotIn('Meera',out['response'])

    def test_expiration_blocks_before_egress(self):
        now=[1.0];v=MemoryVault(ttl=2,clock=lambda:now[0]);g=Gateway(self.policies,provider=self.spy,vault=v);sid=v.create(self.p);now[0]=4
        with self.assertRaisesRegex(Rejected,'session_unavailable'):g.run(self.p,sid,'hello',send=True)
        self.assertEqual(self.spy.calls,[])

    def test_delete_revokes(self):
        self.g.vault.delete(self.p,self.sid)
        with self.assertRaises(Rejected):self.g.run(self.p,self.sid,'hello',send=True)

    def test_secret_blocks(self):
        with self.assertRaisesRegex(Rejected,'policy_block'):self.g.run(self.p,self.sid,'api_key=synthetic-secret',send=True)
        self.assertEqual(self.spy.calls,[])

    def test_confidential_phrase_blocks(self):
        with self.assertRaises(Rejected):self.g.run(self.p,self.sid,'unreleased acquisition plan',send=True)
        self.assertEqual(self.spy.calls,[])

    def test_customer_specific_policy(self):
        self.assertEqual(self.g.run(self.p,self.sid,'Project Orion')['action'],'transformed')
        p=Principal('consulting','alice');sid=self.g.vault.create(p)
        with self.assertRaises(Rejected):self.g.run(p,sid,'Project Orion')

    def test_redaction_not_reversible(self):
        out=self.g.run(self.p,self.sid,'internal margin 42%',send=True)
        self.assertEqual(out['response'],'[REDACTED]')

    def test_overlapping_token_cannot_restore_redacted_value(self):
        self.policies['manufacturing']['terms'].append({'value':'status internal margin 42%','category':'SECTION','action':'tokenize'})
        out=self.g.run(self.p,self.sid,'status internal margin 42%',send=True)
        self.assertEqual(out['response'],'[REDACTED]')

    def test_audit_has_no_raw_values_or_mappings(self):
        self.g.run(self.p,self.sid,'Meera Rao meera@example.invalid',send=True)
        audit=json.dumps(self.g.audit.list_for(self.p))
        for raw in ['Meera','example.invalid','[T_']:self.assertNotIn(raw,audit)

    def test_audit_scope(self):
        self.g.run(self.p,self.sid,'hello')
        self.assertEqual(self.g.audit.list_for(Principal('manufacturing','bob')),[])

    def test_detector_failure_blocks_without_leaking_exception(self):
        class Broken:
            def detect(self,text,policy):raise RuntimeError('secret personal data')
        self.g.detector=Broken()
        with self.assertRaisesRegex(Rejected,'processing_unavailable'):self.g.run(self.p,self.sid,'hello',send=True)
        self.assertEqual(self.spy.calls,[]);self.assertNotIn('secret personal',json.dumps(self.g.audit.list_for(self.p)))

    def test_audit_failure_prevents_provider_call(self):
        class Broken(MemoryAudit):
            def emit(self,*args):raise RuntimeError('audit unavailable')
        self.g.audit=Broken()
        with self.assertRaises(Rejected):self.g.run(self.p,self.sid,'hello',send=True)
        self.assertEqual(self.spy.calls,[])

    def test_vault_failure_prevents_provider_call(self):
        with patch.object(self.g.vault,'issue',side_effect=RuntimeError('vault down')):
            with self.assertRaises(Rejected):self.g.run(self.p,self.sid,'Meera Rao',send=True)
        self.assertEqual(self.spy.calls,[])

    def test_provider_failure_no_raw_fallback(self):
        with patch.object(self.spy,'complete',side_effect=RuntimeError('provider body contains secrets')) as call:
            with self.assertRaisesRegex(Rejected,'processing_unavailable'):self.g.run(self.p,self.sid,'Meera Rao',send=True)
            self.assertEqual(call.call_count,1);self.assertNotIn('Meera',call.call_args.args[0])

    def test_unknown_token_in_output_blocks(self):
        self.spy.output='[T_PERSON_'+'a'*24+']'
        with self.assertRaisesRegex(Rejected,'untrusted_output_token'):self.g.run(self.p,self.sid,'hello',send=True)

    def test_earlier_token_not_in_current_request_cannot_restore(self):
        token=self.g.run(self.p,self.sid,'Meera Rao')['sanitized_text'];self.spy.output=token
        with self.assertRaisesRegex(Rejected,'untrusted_output_token'):self.g.run(self.p,self.sid,'hello',send=True)

    def test_malformed_token_blocks(self):
        self.spy.output='[T_PERSON_wrong]'
        with self.assertRaisesRegex(Rejected,'reserved_token_syntax'):self.g.run(self.p,self.sid,'hello',send=True)

    def test_obfuscated_output_rejected(self):
        self.spy.output='mee\u200bra@example.invalid'
        with self.assertRaises(Rejected):self.g.run(self.p,self.sid,'hello',send=True)

    def test_provider_raw_pii_blocked(self):
        self.spy.output='contact meera@example.invalid'
        with self.assertRaisesRegex(Rejected,'output_policy_block'):self.g.run(self.p,self.sid,'hello',send=True)

    def test_user_cannot_inject_reserved_tokens(self):
        with self.assertRaisesRegex(Rejected,'reserved_token_syntax'):self.g.run(self.p,self.sid,'[T_EMAIL_fake]')

    def test_invisible_controls_block(self):
        with self.assertRaisesRegex(Rejected,'unsupported_control_characters'):self.g.run(self.p,self.sid,'mee\u200bra@example.invalid')

    def test_full_width_normalization(self):
        out=self.g.run(self.p,self.sid,'ｍｅｅｒａ＠ｅｘａｍｐｌｅ．ｉｎｖａｌｉｄ')
        self.assertIn('[T_EMAIL_',out['sanitized_text'])

    def test_clean_request_allowed(self):
        self.assertEqual(self.g.run(self.p,self.sid,'Explain a queue')['action'],'allowed')

    def test_mappings_stored_as_ciphertext(self):
        self.g.run(self.p,self.sid,'Meera Rao')
        for value in self.g.vault._sessions[self.sid].values.values():self.assertNotIn(b'Meera',value)

    def test_live_adapter_request_contract_and_no_redirect(self):
        captured=[]
        def fake(request):
            captured.append(request);return httpx.Response(200,json={'content':[{'type':'text','text':'Done'}]})
        provider=AnthropicProvider('fake-api-key','test-model',transport=httpx.MockTransport(fake))
        self.g.provider=provider;out=self.g.run(self.p,self.sid,'Meera Rao',send=True)
        self.assertEqual(out['response'],'Done');self.assertNotIn(b'Meera',captured[0].content)
        self.assertEqual(str(captured[0].url),'https://api.anthropic.com/v1/messages')


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(create_app(keys=DEMO_KEYS,live=False));self.headers={'Authorization':'Bearer demo-manufacturing-key'}
        self.sid=self.client.post('/v1/sessions',headers=self.headers,json={}).json()['session_id']

    def test_auth_required(self):self.assertEqual(self.client.post('/v1/sessions',json={}).status_code,401)

    def test_api_round_trip(self):
        r=self.client.post('/v1/chat',headers=self.headers,json={'session_id':self.sid,'text':'Meera Rao'})
        self.assertEqual(r.status_code,200);self.assertNotIn('Meera',r.json()['sanitized_text']);self.assertIn('Meera',r.json()['response'])

    def test_validation_never_echoes_input(self):
        r=self.client.post('/v1/analyze',headers=self.headers,json={'session_id':'private-invalid-session','text':'private raw data'})
        self.assertEqual(r.status_code,422);self.assertNotIn('private',r.text)

    def test_unknown_tenant_field_rejected(self):
        r=self.client.post('/v1/analyze',headers=self.headers,json={'session_id':self.sid,'text':'hello','tenant':'healthcare'})
        self.assertEqual(r.status_code,422)

    def test_documents_supported_scope(self):
        r=self.client.post('/v1/document',headers=self.headers,json={'session_id':self.sid,'text':'Meera Rao','format':'txt'})
        self.assertEqual(r.status_code,200);self.assertIn('[T_PERSON_',r.json()['sanitized_text'])

    def test_pdf_rejected_explicitly(self):
        r=self.client.post('/v1/document',headers=self.headers,json={'session_id':self.sid,'text':'Meera Rao','format':'pdf'})
        self.assertEqual(r.status_code,422)

    def test_cache_control(self):
        self.assertEqual(self.client.get('/health').headers['cache-control'],'no-store')

    def test_host_rebinding_rejected(self):
        self.assertEqual(self.client.get('/health',headers={'Host':'evil.invalid'}).status_code,400)

    def test_live_requires_explicit_identities(self):
        with patch.dict('os.environ',{},clear=True):
            with self.assertRaises(ValueError):create_app(live=True)


if __name__=='__main__':unittest.main()

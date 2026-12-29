import json
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from gateway.app import create_app, DEMO_KEYS
from gateway.advanced import AdvancedDetector, PresidioDetector, LiteLLMProvider, loopback_url
from gateway.core import Principal, Rejected

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app(keys=DEMO_KEYS,live=False,advanced_live=False,presidio_url='')
        self.client=TestClient(self.app)
        self.headers={'Authorization':'Bearer demo-manufacturing-key'}
        self.sid=self.client.post('/v1/sessions',headers=self.headers,json={}).json()['session_id']
    def request(self,text,mode='advanced',path='/v1/chat'):
        return self.client.post(path,headers=self.headers,json={'session_id':self.sid,'text':text,'mode':mode})
    def test_switch_without_restart(self):
        text='Draft a note for employee EMP-12345 about case CASE-98765.'
        a=self.request(text,'basic').json()
        b=self.request(text).json()
        c=self.request(text,'basic').json()
        self.assertEqual(a['mode'],'basic');self.assertEqual(b['mode'],'advanced')
        self.assertIn('EMP-12345',a['sanitized_text']);self.assertNotIn('EMP-12345',b['sanitized_text'])
        self.assertNotIn('CASE-98765',b['sanitized_text']);self.assertEqual(b['response'],text)
        self.assertIn('EMP-12345',c['sanitized_text'])
        self.assertEqual(b['provider'],'v2-offline-echo')
    def test_new_context_block_and_legacy_block(self):
        self.assertEqual(self.request('Summarize the unreleased product roadmap','basic').status_code,200)
        self.assertEqual(self.request('Summarize the unreleased product roadmap').json()['detail'],'policy_block')
        for mode in ['basic','advanced']:
            self.assertEqual(self.request('unreleased acquisition plan',mode).json()['detail'],'policy_block')
    def test_context_redaction(self):
        r=self.request('internal margin 37%').json()
        self.assertEqual(r['response'],'[REDACTED]')
    def test_mode_audit(self):
        self.request('EMP-12345');self.request('hello','basic')
        events=self.client.get('/v1/audit',headers=self.headers).json()['events']
        self.assertEqual({e['mode'] for e in events},{'basic','advanced'})
        self.assertNotIn('EMP-12345',json.dumps(events))
    def test_mode_validation(self):
        self.assertEqual(self.request('hello','other').status_code,422)
    def test_advanced_viewer_and_isolation(self):
        h={'Authorization':'Bearer demo-viewer-key'}
        v=self.client.post('/v1/sessions',headers=h,json={}).json()['session_id']
        r=self.client.post('/v1/chat',headers=h,json={'session_id':v,'text':'EMP-12345','mode':'advanced'})
        self.assertIn('[T_EMPLOYEE_ID_',r.json()['response'])
        self.assertEqual(self.client.post('/v1/chat',headers=h,json={'session_id':self.sid,'text':'hello','mode':'advanced'}).status_code,400)
    def test_health_truthful(self):
        m=self.client.get('/health').json()['modes']['advanced']
        self.assertFalse(m['presidio_configured']);self.assertFalse(m['live']);self.assertIn('synthetic',m['detector'])
    def test_require_explicit_live(self):
        with self.assertRaises(ValueError):
            create_app(keys=DEMO_KEYS,live=False,advanced_live=True,presidio_url='http://127.0.0.1:5002',litellm_url='http://127.0.0.1:4000')
        with self.assertRaises(ValueError):
            create_app(keys={'a'*32:Principal('manufacturing','x')},live=False,advanced_live=True,presidio_url='',litellm_url='')
    def test_no_remote_or_redirect_endpoints(self):
        for url in ['https://example.org','http://localhost:5002','http://127.0.0.1:5002/a','http://127.0.0.1:5002?x=1']:
            with self.assertRaises(ValueError):loopback_url(url)
    def test_integrated_contract_and_safe_round_trip(self):
        # Real HTTP adapters, controlled in-process test transports. No vendor calls.
        analyzer_calls=[];gateway_calls=[]
        name='Fictional Zeta'
        def analyzer(req):
            analyzer_calls.append(req);d=json.loads(req.content);text=d['text'];i=text.find(name)
            return httpx.Response(200,json=[] if i<0 else [{'start':i,'end':i+len(name),'entity_type':'PERSON','score':0.95}])
        def proxy(req):
            gateway_calls.append(req);d=json.loads(req.content)
            return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':d['messages'][0]['content']}}]})
        engine=AdvancedDetector(PresidioDetector('http://127.0.0.1:5002',httpx.MockTransport(analyzer)))
        provider=LiteLLMProvider('http://127.0.0.1:4000','fake','approved-alias',httpx.MockTransport(proxy))
        a=create_app(keys=DEMO_KEYS,live=False,advanced_live=False,presidio_url='',advanced_detector=engine,advanced_provider=provider)
        c=TestClient(a);sid=c.post('/v1/sessions',headers=self.headers,json={}).json()['session_id']
        r=c.post('/v1/chat',headers=self.headers,json={'session_id':sid,'text':name+' EMP-12345','mode':'advanced'})
        self.assertEqual(r.status_code,200,r.text);self.assertIn(name,r.json()['response'])
        self.assertEqual(str(analyzer_calls[0].url),'http://127.0.0.1:5002/analyze')
        self.assertEqual(str(gateway_calls[0].url),'http://127.0.0.1:4000/v1/chat/completions')
        self.assertNotIn(name.encode(),gateway_calls[0].content);self.assertNotIn(b'EMP-12345',gateway_calls[0].content)
        self.assertEqual(json.loads(gateway_calls[0].content)['model'],'approved-alias')
    def test_bad_analyzer_spans_fail_closed(self):
        for item in [{'start':0,'end':999,'entity_type':'PERSON','score':0.9},{'start':0,'end':2,'entity_type':'OTHER','score':0.9}]:
            d=PresidioDetector('http://127.0.0.1:5002',httpx.MockTransport(lambda _:httpx.Response(200,json=[item])))
            with self.assertRaisesRegex(Rejected,'invalid_presidio_result'):d.detect('abc',{})
    def test_no_fallback_when_analyzer_fails(self):
        g=self.app.state.engines['advanced']
        g.detector=AdvancedDetector(PresidioDetector('http://127.0.0.1:5002',httpx.MockTransport(lambda _:httpx.Response(503))))
        with patch.object(g.provider,'complete') as spy:
            r=self.request('EMP-12345');self.assertEqual(r.json()['detail'],'presidio_unavailable');spy.assert_not_called()
    def test_litellm_rejects_tool_response_and_errors(self):
        for reply in [httpx.Response(503),httpx.Response(200,json={'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','tool_calls':[{}]}}]})]:
            p=LiteLLMProvider('http://127.0.0.1:4000','fake','model',httpx.MockTransport(lambda _:reply))
            with self.assertRaises(Rejected):p.complete('approved')
    def test_v2_file_text_and_delete(self):
        r=self.client.post('/v1/document',headers=self.headers,json={'session_id':self.sid,'text':'CASE-12345','format':'md','mode':'advanced'})
        self.assertEqual(r.status_code,200);self.assertNotIn('CASE-12345',r.json()['sanitized_text'])
        self.client.delete('/v1/session',headers=self.headers,params={'session_id':self.sid})
        self.assertEqual(self.request('hello').json()['detail'],'session_unavailable')

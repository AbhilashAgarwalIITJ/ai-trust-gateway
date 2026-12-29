"""Local demo server. Production deployment is intentionally out of scope."""
import json
import os
from pathlib import Path
import secrets
from typing import Literal

from fastapi import FastAPI, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core import Gateway, Principal, Rejected, load_policies
from .providers import AnthropicProvider

ROOT=Path(__file__).resolve().parents[1]
DEMO_KEYS={
    'demo-manufacturing-key':Principal('manufacturing','demo-owner'),
    'demo-healthcare-key':Principal('healthcare','demo-owner'),
    'demo-consulting-key':Principal('consulting','demo-owner'),
    'demo-viewer-key':Principal('manufacturing','demo-viewer',False),
}


class Message(BaseModel):
    model_config=ConfigDict(extra='forbid')
    session_id: str=Field(min_length=48,max_length=48,pattern=r'^[a-f0-9]+$')
    text: str=Field(min_length=1,max_length=50000)


class Document(Message):
    format: Literal['txt','md']


def create_app(gateway=None, keys=None, live=None):
    live = os.getenv('AI_GATEWAY_LIVE')=='1' if live is None else live
    demo_mode=False
    if keys is None:
        configured=os.getenv('AI_GATEWAY_IDENTITIES')
        if configured:
            raw=json.loads(configured)
            keys={key:Principal(**value) for key,value in raw.items()}
            if not keys or any(len(key)<32 or key.startswith('demo-') for key in keys):
                raise ValueError('Use unique non-demo authentication tokens of at least 32 characters')
        elif live:
            raise ValueError('Live mode requires explicit non-demo identities')
        else:
            keys=DEMO_KEYS;demo_mode=True
    if gateway is None:
        provider=AnthropicProvider(os.getenv('ANTHROPIC_API_KEY',''),os.getenv('ANTHROPIC_MODEL','')) if live else None
        gateway=Gateway(load_policies(ROOT/'policies'),provider=provider)
    if any(p.tenant not in gateway.policies for p in keys.values()):
        raise ValueError('Identity references unknown tenant policy')
    app=FastAPI(title='AI Trust Gateway',version='0.1.0',docs_url='/docs',redoc_url=None)
    app.state.gateway=gateway
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])
    bearer=HTTPBearer(auto_error=False)

    def identity(credentials: HTTPAuthorizationCredentials | None=Depends(bearer)):
        token=credentials.credentials if credentials else ''
        for key,principal in keys.items():
            if secrets.compare_digest(token.encode(),key.encode()):return principal
        raise HTTPException(401,'Authentication required')

    @app.middleware('http')
    async def headers(request,call_next):
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request,exc):
        # Framework default errors can echo sensitive request values.
        return JSONResponse({'detail':'invalid_request'},status_code=422)

    @app.exception_handler(Rejected)
    async def rejection(request,exc):
        return JSONResponse({'detail':exc.code},status_code=400)

    @app.get('/health')
    def health():return {'status':'ok','provider':gateway.provider.name,'demo_mode':demo_mode}

    @app.get('/v1/me')
    def me(principal=Depends(identity)):
        p=gateway.policies[principal.tenant]
        return {'tenant':principal.tenant,'name':p['name'],'policy_version':p['version'],'can_restore':principal.can_restore}

    @app.post('/v1/sessions')
    def session(principal=Depends(identity)):
        return {'session_id':gateway.vault.create(principal),'ttl_seconds':gateway.vault.ttl}

    @app.delete('/v1/session')
    def delete_session(session_id:str,principal=Depends(identity)):
        gateway.vault.delete(principal,session_id);return {'deleted':True}

    @app.post('/v1/analyze')
    def analyze(body:Message,principal=Depends(identity)):
        return gateway.run(principal,body.session_id,body.text)

    @app.post('/v1/chat')
    def chat(body:Message,principal=Depends(identity)):
        return gateway.run(principal,body.session_id,body.text,send=True)

    @app.post('/v1/document')
    def document(body:Document,principal=Depends(identity)):
        # UTF-8 text is the explicit document scope. No raw file or filename egress.
        return gateway.run(principal,body.session_id,body.text)

    @app.get('/v1/audit')
    def audit(principal=Depends(identity)):return {'events':gateway.audit.list_for(principal)}

    @app.get('/')
    def home():return FileResponse(ROOT/'gateway/static/index.html')

    app.mount('/static',StaticFiles(directory=ROOT/'gateway/static'),name='static')
    return app


app=create_app()

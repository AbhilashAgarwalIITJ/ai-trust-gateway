"""Optional live provider. The gateway supplies sanitized text only."""
import httpx
from .core import Rejected


class AnthropicProvider:
    name = 'anthropic-api'
    def __init__(self, api_key: str, model: str, transport=None):
        if not api_key or not model:
            raise ValueError('Explicit API key and model required')
        self.api_key, self.model, self.transport = api_key, model, transport

    def complete(self, sanitized_text: str) -> str:
        # Fixed endpoint; redirects/proxy environment are disabled to constrain egress.
        with httpx.Client(timeout=httpx.Timeout(30,connect=5),follow_redirects=False,trust_env=False,transport=self.transport) as client:
            response=client.post('https://api.anthropic.com/v1/messages',headers={'x-api-key':self.api_key,'anthropic-version':'2023-06-01'},json={'model':self.model,'max_tokens':1024,'messages':[{'role':'user','content':sanitized_text}]})
            if response.status_code != 200:
                raise Rejected('provider_unavailable')
            data=response.json()
        content=data.get('content')
        if not isinstance(content,list) or not content or any(c.get('type')!='text' or not isinstance(c.get('text'),str) for c in content):
            raise Rejected('unsupported_provider_output')
        return '\n'.join(c['text'] for c in content)

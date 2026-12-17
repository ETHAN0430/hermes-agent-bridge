"""Explicit, single-message Feishu DM client. No model tools or automatic forwarding."""
import re
import httpx


def get_secret(name):
    from agent.secret_scope import get_secret as scoped_secret
    return scoped_secret(name)


def send(raw_args: str) -> str:
    args = raw_args.strip().split(maxsplit=1)
    if len(args) != 2 or not re.fullmatch(r'[a-z][a-z0-9-]{0,40}', args[0]) or len(args[1]) > 4000:
        return 'Usage: /feishu-dm ROUTE MESSAGE (sends as you; 4000 characters max)'
    key = get_secret('FEISHU_BRIDGE_ROUTE_KEY')
    if not key:
        return 'Configure FEISHU_BRIDGE_ROUTE_KEY in Hermes first.'
    try:
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=110) as client:
            response = client.post('http://127.0.0.1:18770/v1/chat/completions',
                headers={'Authorization': 'Bearer ' + key},
                json={'model': args[0], 'messages': [{'role':'user','content':args[1]}]})
            response.raise_for_status()
            return str(response.json()['choices'][0]['message']['content'])
    except (httpx.HTTPError, ValueError, LookupError, TypeError):
        return 'Bridge error. Check Feishu before retrying; no automatic retry.'


def register(ctx):
    ctx.register_command('feishu-dm', handler=send, description='Send text as your Feishu user via a configured local Agent Bridge route.')

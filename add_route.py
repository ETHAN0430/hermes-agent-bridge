"""Register a local model name without copying credentials into this repo."""
import json
import re
import secrets
from bridge import H, routes

H.mkdir(parents=True, exist_ok=True)
path = H / 'routes.json'
items = routes() if path.exists() else {}
name = input('New model name: ').strip()
if name in items or not re.fullmatch('[a-z][a-z0-9-]{0,40}', name):
    raise SystemExit('Choose a unique lowercase model name.')
chat = input('Feishu P2P chat ID: ').strip()
bot = input('Target bot app ID: ').strip()
if not re.fullmatch('oc_[a-zA-Z0-9]+', chat) or not re.fullmatch('cli_[a-zA-Z0-9]+', bot):
    raise SystemExit('Invalid ID format.')
items[name] = dict(chat_id=chat, app_id=bot, key=secrets.token_hex(32))
tmp = path.with_suffix('.tmp')
tmp.write_text(json.dumps(items, indent=2), encoding='utf8')
tmp.replace(path)
print('Copy your route key privately from', path)

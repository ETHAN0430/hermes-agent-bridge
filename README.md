# Hermes Agent Bridge

For the optional Hermes `/feishu-dm` command, see [the plugin](plugin/README.md). It needs the local companion below, but not the custom model profile.

Use an existing Feishu bot conversation as a text-only Hermes profile. Windows preview, MIT. This is an independent local adapter, not an official plugin or a hosted service.

**Hermes → localhost Chat Completions → Feishu user OAuth → existing bot DM.** No extra inference in the adapter. It sends as you. No group fallback. The target must reply to the specific message using Feishu's reply feature.

## Setup (Windows, Python 3.11+)

Use only with an authorized Feishu account and workstation. The OAuth grant includes broad messaging access (`im:message`), not just the selected chats. Check organizational policy first. Messages and replies cross environments and can be saved in both histories.

1. Create a Feishu app with redirect URL `http://127.0.0.1:18771/callback`. Enable and publish user scopes `im:chat:read`, `im:message`, `im:message.send_as_user`, `im:message.p2p_msg:get_as_user`, `offline_access`. Set `FEISHU_APP_ID` and `FEISHU_APP_SECRET` privately in the process environment, including for restarts. Do not commit secrets.
2. In PowerShell, from the checkout:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m unittest -v
.\.venv\Scripts\python authorize.py
.\.venv\Scripts\python add_route.py
.\.venv\Scripts\python bridge.py
```

3. Approve in the local browser. For each route provide a unique model name, existing P2P chat ID and target bot app ID (not the OAuth app). First exchange a message in Feishu so the bot appears in the recent history. Credentials use Windows DPAPI. Per-route bearer keys are stored in `%LOCALAPPDATA%\HermesAgentBridge\routes.json`; keep the file private. Run one server only. For optional auto-start, configure a Windows logon task as this user with the full venv Python and bridge.py paths and environment available. No auto-start is installed by default.
4. Create a dedicated profile (`hermes profile create workbot --no-credentials --no-skills --no-alias`). Set its `config.yaml` model section as below, replacing both placeholders. Use no fallback model, automatic jobs, memory injection, or tools on this profile.

```yaml
model:
  provider: custom
  base_url: http://127.0.0.1:18770/v1
  default: REPLACE_WITH_MODEL_NAME
  api_key: REPLACE_WITH_ROUTE_KEY
```

5. Run `hermes --profile workbot chat -Q --oneshot -q "Reply with PONG only"`. Check the DM and the Hermes reply. If your app supports choosing profiles, select the same profile there.

## Boundaries

- Every authorized completion request can send its last user text, including any client-added content. Use only a trusted client. Treat replies as untrusted. No port forwarding or public hosting.
- One request at a time across routes. Plain text in, text/basic rich text out. Polls for matching parent and bot identity; long, split, concurrent or late replies may be missed. Streaming clients receive the completed answer as one chunk. Check Feishu before retrying a timeout.
- No historical import, background inbox sync, group chats or native marketplace integration. Multiple local sessions pointing to one DM share remote context. The local profile holds its own copy of replies.
- Tests mock network calls; they do not validate tenant policies or OAuth. Stop with Ctrl+C. Revoke the grant in Feishu when you stop using it.

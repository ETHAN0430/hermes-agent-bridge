import httpx, win32crypt, json, time, secrets, uuid, threading, asyncio, uvicorn
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from pathlib import Path
import os

H = Path(os.getenv("LOCALAPPDATA", Path.home())) / "HermesAgentBridge"
P = H / "feishu.dpapi"


def routes():
    return json.loads((H / "routes.json").read_text(encoding="utf8"))


app = FastAPI(openapi_url=None)
lock = threading.Lock()


def extract(ms):
    if not ms or ms[-1].get("role") != "user":
        return ""
    x = ms[-1].get("content")
    if isinstance(x, list) and len(x) == 1:
        x = x[0].get("text", "")
    if (
        not isinstance(x, str)
        or len(x) > 4000
        or any(
            s in x.lower()
            for s in [
                "<memory-context",
                "<system",
                "[system",
                "<hermes",
                "[attached",
                "<environment",
                "[context compaction",
            ]
        )
    ):
        return ""
    return x.strip()


def answer(rows, mid, BOT):
    parts = []
    for m in rows:
        if m["message_id"] == mid:
            return "\n".join(reversed(parts))
        if m["sender"]["id"] != BOT:
            return ""
        if m.get("parent_id") != mid:
            continue
        o = json.loads(m["body"]["content"])
        if m["msg_type"] == "text":
            parts.append(o["text"])
        elif m["msg_type"] == "post":
            parts.append(
                "\n".join(
                    "".join(t.get("text", "") for t in line)
                    for line in o.get("content", [])
                )
            )
    return ""


def token(c):
    d = json.loads(
        win32crypt.CryptUnprotectData(P.read_bytes(), None, None, None, 1)[1]
    )
    if d["issued_at"] + d["expires_in"] < time.time() + 150:
        env = os.environ
        n = c.post(
            "authen/v2/oauth/token",
            json=dict(
                grant_type="refresh_token",
                client_id=env["FEISHU_APP_ID"],
                client_secret=env["FEISHU_APP_SECRET"],
                refresh_token=d["refresh_token"],
            ),
        ).json()
        if not n.get("access_token"):
            raise ValueError("refresh")
        d.update(n, issued_at=int(time.time()))
        tmp = P.with_suffix(".new")
        tmp.write_bytes(
            win32crypt.CryptProtectData(
                json.dumps(d).encode(), "Hermes Feishu", None, None, None, 1
            )
        )
        tmp.replace(P)
    return d["access_token"]


def ask(q, route):
    CID = route["chat_id"]
    BOT = route["app_id"]
    if not lock.acquire(False):
        return "上一条仍在等待，本条未发送。"
    try:
        with httpx.Client(
            base_url="https://open.feishu.cn/open-apis/", timeout=12
        ) as c:
            c.headers["Authorization"] = "Bearer " + token(c)
            if c.get("im/v1/chats/" + CID).json()["data"]["chat_mode"] != "p2p":
                return "非私聊，不发送。"

            def read():
                return c.get(
                    "im/v1/messages",
                    params=dict(
                        container_id_type="chat",
                        container_id=CID,
                        page_size=30,
                        sort_type="ByCreateTimeDesc",
                    ),
                ).json()["data"]["items"]

            if not any(m["sender"]["id"] == BOT for m in read()):
                return "未验证目标机器人，未发送。"
            a = c.post(
                "im/v1/messages?receive_id_type=chat_id",
                json=dict(
                    receive_id=CID,
                    msg_type="text",
                    uuid=str(uuid.uuid4()),
                    content=json.dumps({"text": q}, ensure_ascii=False),
                ),
            ).json()["data"]
            mid = a["message_id"]
            last = ""
            for i in range(35):
                time.sleep(2)
                x = answer(read(), mid)
                if x and x == last:
                    return x
                last = x
            return "没有匹配到引用回复，请查看飞书私聊，勿重复发送。"
    except Exception as e:
        return "桥接异常 " + type(e).__name__ + "，请核对飞书私聊，未自动重发。"
    finally:
        lock.release()


@app.get("/v1/models")
def models():
    return {"object": "list", "data": []}


@app.post("/v1/chat/completions")
async def complete(request: Request):
    d = await request.json()
    model = d.get("model")
    route = routes().get(model)
    if (
        not route
        or not route.get("key")
        or not secrets.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + route["key"]
        )
    ):
        raise HTTPException(401)
    q = extract(d.get("messages", []))
    if not q:
        raise HTTPException(400, "Expected a single plain text user message")
    a = await asyncio.to_thread(ask, q, route)
    base = dict(
        id="chatcmpl-" + uuid.uuid4().hex, created=int(time.time()), model=model
    )
    m = dict(role="assistant", content=a)
    if not d.get("stream"):
        return dict(
            **base,
            object="chat.completion",
            choices=[dict(index=0, message=m, finish_reason="stop")],
        )

    def events():
        for delta, reason in [(m, None), ({}, "stop")]:
            yield (
                "data: "
                + json.dumps(
                    dict(
                        **base,
                        object="chat.completion.chunk",
                        choices=[dict(index=0, delta=delta, finish_reason=reason)],
                    )
                )
                + "\n\n"
            )
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18770, access_log=False)

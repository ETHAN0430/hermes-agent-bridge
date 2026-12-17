import unittest
from bridge import extract, answer, app
from fastapi.testclient import TestClient
from unittest.mock import patch


class Test(unittest.TestCase):
    def test_only_current(self):
        self.assertEqual(
            extract(
                [
                    {"role": "system", "content": "secret"},
                    {"role": "user", "content": "hello"},
                ]
            ),
            "hello",
        )
        for role, text in [
            ("tool", "x"),
            ("user", "<memory-context>private"),
            ("assistant", "x"),
        ]:
            self.assertFalse(extract([dict(role=role, content=text)]))

    def test_match(self):
        root = dict(message_id="req", sender={"id": "self"})
        msg = dict(
            sender={"id": "bot"},
            message_id="response",
            parent_id="req",
            msg_type="text",
            body={"content": '{"text":"ok"}'},
        )
        self.assertEqual(answer([msg, root], "req", "bot"), "ok")
        self.assertFalse(answer([msg, root], "req", "other"))
        self.assertFalse(answer([dict(msg, parent_id="other"), root], "req", "bot"))
        self.assertFalse(answer([msg], "req", "bot"))

    def test_api(self):
        c = TestClient(app)
        data = {"model": "demo", "messages": [{"role": "user", "content": "hi"}]}
        with (
            patch("bridge.routes", return_value={"demo": {"key": "secret"}}),
            patch("bridge.ask", return_value="ok") as ask,
        ):
            url = "/v1/chat/completions"
            self.assertEqual(c.post(url, json=data).status_code, 401)
            self.assertEqual(
                c.post(
                    url,
                    json=dict(data, model="other"),
                    headers={"Authorization": "Bearer secret"},
                ).status_code,
                401,
            )
            ask.assert_not_called()
            self.assertIn(
                "[DONE]",
                c.post(
                    url,
                    json=dict(data, stream=True),
                    headers={"Authorization": "Bearer secret"},
                ).text,
            )
            ask.assert_called_once()

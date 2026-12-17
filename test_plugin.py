import unittest
from unittest.mock import Mock, patch
import httpx
import plugin


class Commands(unittest.TestCase):
    def test_command(self):
        ctx = Mock()
        plugin.register(ctx)
        send = ctx.register_command.call_args.kwargs['handler']
        with patch.object(plugin, 'get_secret', return_value='key'), patch.object(httpx, 'Client') as client:
            self.assertIn('Usage', send(''))
            self.assertIn('Usage', send('../wrong test'))
            client.assert_not_called()
            post = client.return_value.__enter__.return_value.post
            post.return_value.json.return_value = {'choices': [{'message': {'content': 'ok'}}]}
            self.assertEqual(send('work hello'), 'ok')
            self.assertEqual(post.call_args.kwargs['json']['messages'], [{'role':'user','content':'hello'}])
            post.side_effect = httpx.ReadTimeout('timeout')
            self.assertIn('Check Feishu', send('work hello'))
            self.assertEqual(post.call_count, 2)

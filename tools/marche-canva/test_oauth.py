import json
import unittest
from unittest.mock import patch

from oauth import access_token


class TokenRefreshTests(unittest.TestCase):
    @patch.dict('os.environ', {}, clear=True)
    @patch('oauth.Path.exists', return_value=True)
    @patch('oauth.Path.read_text')
    @patch('oauth.exchange')
    @patch('oauth.save_tokens')
    def test_rotated_refresh_token_is_saved(self, save, exchange, read, _):
        read.return_value = json.dumps({'access_token': 'expired', 'refresh_token': 'old-refresh', 'expires_at': 0})
        exchange.return_value = {'access_token': 'fresh', 'refresh_token': 'rotated', 'expires_in': 3600}
        self.assertEqual(access_token('canva'), 'fresh')
        self.assertEqual(save.call_args.args[1]['refresh_token'], 'rotated')

    @patch.dict('os.environ', {}, clear=True)
    @patch('oauth.Path.exists', return_value=True)
    @patch('oauth.Path.read_text')
    @patch('oauth.exchange')
    @patch('oauth.save_tokens')
    def test_google_refresh_preserves_token_if_provider_omits_replacement(self, save, exchange, read, _):
        read.return_value = json.dumps({'access_token': 'expired', 'refresh_token': 'keep-this', 'expires_at': 0})
        exchange.return_value = {'access_token': 'fresh', 'expires_in': 3600}
        self.assertEqual(access_token('google'), 'fresh')
        self.assertEqual(save.call_args.args[1]['refresh_token'], 'keep-this')

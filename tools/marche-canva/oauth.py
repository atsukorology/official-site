"""One-time local OAuth setup; refresh tokens stay in ignored local files."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import time
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = Path(__file__).resolve().parent
CONFIG = {
    'canva': dict(authorize='https://www.canva.com/api/oauth/authorize',
                  token='https://api.canva.com/rest/v1/oauth/token',
                  scope='design:content:read design:content:write asset:write'),
    'google': dict(authorize='https://accounts.google.com/o/oauth2/v2/auth',
                   token='https://oauth2.googleapis.com/token',
                   scope='https://www.googleapis.com/auth/calendar.events.readonly'),
}


def token_path(provider):
    return Path(os.environ.get(provider.upper()+'_TOKEN_FILE', str(ROOT/f'{provider}-tokens.local.json')))


def exchange(provider, values):
    prefix = provider.upper()
    client_id = os.environ.get(prefix+'_CLIENT_ID')
    secret = os.environ.get(prefix+'_CLIENT_SECRET')
    if not client_id or not secret:
        raise ValueError(f'Set {prefix}_CLIENT_ID and {prefix}_CLIENT_SECRET in the process environment')
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    if provider == 'canva':
        basic = base64.b64encode((client_id+':'+secret).encode()).decode()
        headers['Authorization'] = 'Basic '+basic
    else:
        values = dict(values, client_id=client_id, client_secret=secret)
    try:
        with urlopen(Request(CONFIG[provider]['token'], data=urlencode(values).encode(), headers=headers), timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f'{provider} token exchange failed: HTTP {error.code}. Reauthorize if consent was revoked.') from None


def save_tokens(provider, data):
    data['expires_at'] = time.time()+data.get('expires_in', 3600)-60
    path = token_path(provider)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    # Never print token content. Keep this folder in a user-controlled local workspace.
    with temporary.open('w', encoding='utf-8', opener=lambda p, flags: os.open(p, flags, 0o600)) as file:
        json.dump(data, file)
    temporary.replace(path)


def access_token(provider):
    direct = os.environ.get(provider.upper()+'_ACCESS_TOKEN')
    if direct:
        return direct
    path = token_path(provider)
    if not path.exists():
        raise ValueError(f'Run python oauth.py {provider} for first-time authorization, or set {provider.upper()}_ACCESS_TOKEN')
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('expires_at', 0) <= time.time():
        refreshed = exchange(provider, {'grant_type': 'refresh_token', 'refresh_token': data['refresh_token']})
        data.update(refreshed)  # Canva may rotate the refresh token; always persist the new value.
        save_tokens(provider, data)
    return data['access_token']


def authorize(provider):
    prefix = provider.upper()
    if not os.environ.get(prefix+'_CLIENT_ID') or not os.environ.get(prefix+'_CLIENT_SECRET'):
        raise ValueError(f'Set {prefix}_CLIENT_ID and {prefix}_CLIENT_SECRET first')
    redirect = 'http://127.0.0.1:8765/callback'
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    params = dict(client_id=os.environ[prefix+'_CLIENT_ID'], redirect_uri=redirect,
                  response_type='code', state=state, code_challenge=challenge,
                  code_challenge_method='s256' if provider == 'canva' else 'S256',
                  scope=CONFIG[provider]['scope'])
    if provider == 'google':
        params.update(access_type='offline', prompt='consent')
    received = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Callback URLs contain authorization codes.

        def do_GET(self):
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            if parsed.path != '/callback' or query.get('state') != [state]:
                self.send_error(400, 'Invalid callback')
                return
            received.update(query)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'Authorization response received. Return to the terminal.')

    with HTTPServer(('127.0.0.1', 8765), Callback) as server:
        server.timeout = 1
        print('Register this redirect URL in the developer console: '+redirect)
        print('Open this URL and review the requested permissions yourself:')
        print(CONFIG[provider]['authorize']+'?'+urlencode(params))
        deadline = time.monotonic()+600
        while not received and time.monotonic() < deadline:
            server.handle_request()
    if 'code' not in received:
        raise RuntimeError('Authorization declined or timed out; no token saved')
    tokens = exchange(provider, dict(grant_type='authorization_code', code=received['code'][0],
                                     code_verifier=verifier, redirect_uri=redirect))
    if not tokens.get('refresh_token'):
        raise ValueError('Provider did not return a refresh token; review offline access configuration')
    save_tokens(provider, tokens)
    print(f'Authorization saved locally for {provider}; token values were not printed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('provider', choices=CONFIG)
    authorize(parser.parse_args().provider)

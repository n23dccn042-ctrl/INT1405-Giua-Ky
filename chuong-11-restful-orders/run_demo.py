"""Exercise the service over real HTTP and capture an actual execution trace."""
import argparse
import contextlib
import io
import json
import logging
import secrets
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import yaml
from werkzeug.serving import make_server
from order_service import create_app, issue_token


def run_demo():
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    secret = secrets.token_urlsafe(32)
    server = make_server('127.0.0.1', 0, create_app(secret))
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    origin = f'http://127.0.0.1:{server.server_port}'
    token = issue_token(secret, 'student')

    def call(method, path, expected, data=None, authenticated=True):
        headers = {'Content-Type': 'application/json'}
        if authenticated:
            headers['Authorization'] = 'Bearer ' + token
        req = Request(origin + path, method=method, headers=headers,
                      data=None if data is None else json.dumps(data).encode())
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            body = json.load(response)
            assert response.status == expected, (method, path, response.status, body)
        print(f'[CLIENT] {method} {path} -> {expected}; state={body.get("status", "-")}')
        return body

    try:
        print('[SYSTEM] Real localhost HTTP; fresh random signing secret; no tokens logged.')
        base = '/api/v1/orders'
        call('GET', base, 401, authenticated=False)
        data = {'customer': 'Alice', 'items': [{'product': 'Book', 'quantity': 2, 'unit_price_cents': 1250}]}
        call('POST', base, 400, {})
        order = call('POST', base, 201, data)
        path = order['_links']['self']['href']
        call('GET', path, 200)
        a = call('PUT', path, 200, {**data, 'customer': 'Bob'})
        b = call('PUT', path, 200, {**data, 'customer': 'Bob'})
        assert a == b
        paid = call('POST', a['_links']['pay']['href'], 200)
        assert paid['status'] == 'PAID' and 'pay' not in paid['_links']
        call('DELETE', path, 409)
        shipped = call('POST', paid['_links']['ship']['href'], 200)
        assert shipped['status'] == 'SHIPPED' and 'cancel' not in shipped['_links']
        call('POST', path + '/cancel', 409)
        other = call('POST', base, 201, data)
        other_path = other['_links']['self']['href']
        cancelled = call('POST', other['_links']['cancel']['href'], 200)
        assert cancelled['status'] == 'CANCELLED'
        call('DELETE', other_path, 200)
        call('GET', other_path, 404)
        with urlopen(origin + '/openapi.yaml', timeout=5) as response:
            assert yaml.safe_load(response)['openapi'] == '3.0.3'
        print('PASS: CRUD, idempotent PUT, JWT rejection, links, transitions, conflicts and contract.')
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
        assert not thread.is_alive()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-trace', action='store_true')
    args = parser.parse_args()
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        run_demo()
    text = output.getvalue()
    print(text, end='')
    if not args.no_trace:
        Path(__file__).with_name('execution_trace.log').write_text(text, encoding='utf-8')

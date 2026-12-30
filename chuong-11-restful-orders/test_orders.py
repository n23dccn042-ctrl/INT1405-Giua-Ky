import base64
import hashlib
import hmac
import json
import time
import unittest
from pathlib import Path

import yaml

from order_service import build_openapi, create_app, issue_token


class OrdersTest(unittest.TestCase):
    def setUp(self):
        self.secret = 'test-secret-at-least-thirty-two-bytes'
        self.client = create_app(self.secret).test_client()
        self.headers = {'Authorization': 'Bearer ' + issue_token(self.secret, 'alice')}
        self.data = {'customer': 'Alice', 'items': [
            {'product': 'Book', 'quantity': 2, 'unit_price_cents': 1250}]}

    def call(self, method, path='/api/v1/orders', **kwargs):
        return self.client.open(path, method=method, headers=self.headers, **kwargs)

    def create(self):
        r = self.call('POST', json=self.data)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json['total_cents'], 2500)
        self.assertEqual(r.headers['Location'], r.json['_links']['self']['href'])
        return r.headers['Location']

    def test_crud_and_put_idempotency(self):
        path = self.create()
        self.assertEqual(len(self.call('GET').json['orders']), 1)
        updated = {**self.data, 'customer': 'Bob'}
        a = self.call('PUT', path, json=updated)
        b = self.call('PUT', path, json=updated)
        self.assertEqual(a.status_code, 200)
        self.assertEqual(a.json, b.json)
        self.assertEqual(self.call('GET', path).json['customer'], 'Bob')
        self.assertEqual(self.call('DELETE', path).status_code, 200)
        self.assertEqual(self.call('DELETE', path).status_code, 404)
        self.assertEqual(self.call('GET', path).status_code, 404)

    def test_transitions_and_hypermedia(self):
        path = self.create()
        links = self.call('GET', path).json['_links']
        self.assertIn('pay', links)
        self.assertIn('cancel', links)
        self.assertNotIn('ship', links)
        self.assertEqual(self.call('POST', path + '/ship').status_code, 409)
        paid = self.call('POST', links['pay']['href'])
        self.assertEqual(paid.json['status'], 'PAID')
        self.assertIn('ship', paid.json['_links'])
        self.assertNotIn('pay', paid.json['_links'])
        for method, suffix in [('DELETE', ''), ('PUT', ''), ('POST', '/pay')]:
            self.assertEqual(self.call(method, path + suffix, json=self.data).status_code, 409)
        shipped = self.call('POST', paid.json['_links']['ship']['href'])
        self.assertEqual(shipped.json['status'], 'SHIPPED')
        self.assertNotIn('cancel', shipped.json['_links'])
        self.assertEqual(self.call('POST', path + '/cancel').status_code, 409)

    def test_cancel_pending_and_paid(self):
        for pay in (False, True):
            path = self.create()
            if pay:
                self.call('POST', path + '/pay')
            self.assertEqual(self.call('POST', path + '/cancel').json['status'], 'CANCELLED')
            self.assertEqual(self.call('POST', path + '/cancel').status_code, 409)
            self.assertEqual(self.call('DELETE', path).status_code, 200)

    def test_head_is_safe_even_with_a_json_body(self):
        path = self.create()
        self.assertEqual(self.call('HEAD', json=self.data).status_code, 200)
        self.assertEqual(len(self.call('GET').json['orders']), 1)
        replacement = {**self.data, 'customer': 'Unexpected overwrite'}
        self.assertEqual(self.call('HEAD', path, json=replacement).status_code, 200)
        self.assertEqual(self.call('GET', path).json['customer'], 'Alice')
        self.call('POST', path + '/pay')
        self.assertEqual(self.call('HEAD', path).status_code, 200)

    def test_bad_input_is_400_without_creating_orders(self):
        for data in (None, [], {}, {**self.data, 'status': 'PAID'},
                     {**self.data, 'customer': ''}, {**self.data, 'items': []},
                     {'customer': 'A', 'items': [{'product': 'x', 'quantity': True, 'unit_price_cents': 1}]},
                     {'customer': 'A', 'items': [{'product': 'x', 'quantity': 1, 'unit_price_cents': -1}]}):
            with self.subTest(data=data):
                self.assertEqual(self.call('POST', json=data).status_code, 400)
        self.assertEqual(self.call('POST', data='{', content_type='application/json').status_code, 400)
        path = self.create()
        self.assertEqual(self.call('PUT', path, json={'customer': 'Partial'}).status_code, 400)
        self.assertEqual(self.call('GET', path).json['customer'], 'Alice')

    def test_auth_rejects_missing_tampered_expired_and_invalid_claims(self):
        self.assertEqual(self.client.get('/api/v1/orders').status_code, 401)
        tokens = ['broken', issue_token('wrong-secret', 'alice'),
                  issue_token(self.secret, 'alice', lifetime=-1)]
        def signed(header, claims):
            enc = lambda obj: base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b'=')
            msg = enc(header) + b'.' + enc(claims)
            sig = base64.urlsafe_b64encode(hmac.new(self.secret.encode(), msg, hashlib.sha256).digest()).rstrip(b'=')
            return (msg + b'.' + sig).decode()
        claims = {'sub': 'alice', 'iss': 'int1405', 'aud': 'orders', 'iat': int(time.time()), 'exp': int(time.time()) + 60}
        for change in ({'exp': 'tomorrow'}, {'exp': float('nan')}, {'exp': True},
                       {'sub': ''}, {'aud': 'other'}, {'iss': 'other'}, {'iat': int(time.time()) + 300}):
            tokens.append(signed({'alg': 'HS256', 'typ': 'JWT'}, {**claims, **change}))
        tokens.append(signed({'alg': 'none'}, claims))
        for token in tokens:
            with self.subTest(token=token[:20]):
                r = self.client.get('/api/v1/orders', headers={'Authorization': 'Bearer ' + token})
                self.assertEqual(r.status_code, 401)
                self.assertIn('WWW-Authenticate', r.headers)

    def test_contract_and_error_shapes(self):
        spec = build_openapi()
        self.assertEqual(spec['openapi'], '3.0.3')
        exported = Path(__file__).with_name('openapi.yaml').read_text(encoding='utf-8')
        self.assertEqual(yaml.safe_load(exported), spec)
        self.assertEqual(yaml.safe_load(self.client.get('/openapi.yaml').text), spec)
        self.assertEqual(spec['security'], [{'bearerAuth': []}])
        for path, methods in {
            '/api/v1/orders': ['get', 'post'],
            '/api/v1/orders/{order_id}': ['get', 'put', 'delete'],
            '/api/v1/orders/{order_id}/pay': ['post'],
            '/api/v1/orders/{order_id}/cancel': ['post'],
            '/api/v1/orders/{order_id}/ship': ['post'],
        }.items():
            for method in methods:
                self.assertIn(method, spec['paths'][path])
        self.assertEqual(self.call('PATCH').status_code, 405)
        self.assertIn('error', self.call('GET', '/api/v1/orders/999').json)


if __name__ == '__main__':
    unittest.main()

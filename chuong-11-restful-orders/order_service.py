"""Lecture 11: in-memory REST orders, explicit transitions and HS256 JWTs."""
import argparse
import base64
import binascii
import hashlib
import hmac
import json
import math
import os
import threading
import time
from pathlib import Path

import yaml
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

BASE = '/api/v1/orders'
TRANSITIONS = {'PENDING': {'pay': 'PAID', 'cancel': 'CANCELLED'},
               'PAID': {'ship': 'SHIPPED', 'cancel': 'CANCELLED'},
               'SHIPPED': {}, 'CANCELLED': {}}


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def issue_token(secret, subject, lifetime=3600):
    now = int(time.time())
    header = encode(b'{"alg":"HS256","typ":"JWT"}')
    payload = encode(json.dumps({'sub': subject, 'iss': 'int1405', 'aud': 'orders',
                                 'iat': now, 'exp': now + lifetime}).encode())
    message = header + '.' + payload
    return message + '.' + encode(hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest())


def verify_token(secret, token):
    try:
        if len(token) > 8192:
            return False
        header, payload, signature = token.split('.')
        def decode(part):
            return base64.b64decode(part + '=' * (-len(part) % 4), altchars=b'-_', validate=True)
        meta = json.loads(decode(header))
        claims = json.loads(decode(payload))
        if not isinstance(meta, dict) or meta.get('alg') != 'HS256' or meta.get('typ') != 'JWT':
            return False
        expected = hmac.new(secret.encode(), (header + '.' + payload).encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, decode(signature)) or not isinstance(claims, dict):
            return False
        for field in ('exp', 'iat'):
            value = claims.get(field)
            if type(value) not in (int, float) or not math.isfinite(value):
                return False
        now = time.time()
        return (isinstance(claims.get('sub'), str) and bool(claims['sub'].strip())
                and claims.get('iss') == 'int1405' and claims.get('aud') == 'orders'
                and claims['iat'] <= now < claims['exp'] and claims['iat'] < claims['exp'])
    except (ValueError, TypeError, UnicodeError, binascii.Error, OverflowError):
        return False


def validate_order(data):
    if not isinstance(data, dict) or set(data) != {'customer', 'items'}:
        raise ValueError('Supply exactly customer and items; status and totals are server-owned.')
    if not isinstance(data['customer'], str) or not data['customer'].strip():
        raise ValueError('customer must be a nonempty string')
    if not isinstance(data['items'], list) or not data['items']:
        raise ValueError('items must be a nonempty list')
    for item in data['items']:
        if not isinstance(item, dict) or set(item) != {'product', 'quantity', 'unit_price_cents'}:
            raise ValueError('Each item needs product, quantity and unit_price_cents')
        if not isinstance(item['product'], str) or not item['product'].strip():
            raise ValueError('product must be nonempty')
        if type(item['quantity']) is not int or item['quantity'] <= 0:
            raise ValueError('quantity must be a positive integer')
        if type(item['unit_price_cents']) is not int or item['unit_price_cents'] < 0:
            raise ValueError('unit_price_cents must be a nonnegative integer')
    return {**data, 'total_cents': sum(i['quantity'] * i['unit_price_cents'] for i in data['items'])}


def representation(order):
    path = f"{BASE}/{order['id']}"
    links = {'self': {'href': path, 'method': 'GET'},
             'collection': {'href': BASE, 'method': 'GET'}}
    for action in TRANSITIONS[order['status']]:
        links[action] = {'href': path + '/' + action, 'method': 'POST'}
    if order['status'] in ('PENDING', 'CANCELLED'):
        links['delete'] = {'href': path, 'method': 'DELETE'}
    if order['status'] == 'PENDING':
        links['replace'] = {'href': path, 'method': 'PUT'}
    return {**order, '_links': links}


def create_app(secret):
    if not isinstance(secret, str) or not secret:
        raise ValueError('A signing secret is required')
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024
    orders, lock = {}, threading.RLock()
    next_id = 1

    @app.before_request
    def authenticate():
        if request.path.startswith('/api/'):
            parts = request.headers.get('Authorization', '').split()
            if len(parts) != 2 or parts[0].lower() != 'bearer' or not verify_token(secret, parts[1]):
                response = jsonify(error='Valid Bearer JWT required')
                response.status_code = 401
                response.headers['WWW-Authenticate'] = 'Bearer'
                return response

    @app.after_request
    def trace(response):
        response.headers['Cache-Control'] = 'no-store'
        print(f'[HTTP {request.method} {request.path}] -> {response.status}', flush=True)
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.data = json.dumps({'error': error.description})
        response.content_type = 'application/json'
        return response

    def payload():
        if not request.is_json:
            raise ValueError('Content-Type must be application/json')
        return validate_order(request.get_json(silent=True))

    @app.route(BASE, methods=['GET', 'POST'])
    def collection():
        nonlocal next_id
        with lock:
            if request.method in ('GET', 'HEAD'):
                return jsonify(orders=[representation(o) for o in orders.values()],
                               _links={'self': {'href': BASE, 'method': 'GET'}})
            try:
                data = payload()
            except ValueError as error:
                return jsonify(error=str(error)), 400
            order = {**data, 'id': next_id, 'status': 'PENDING'}
            orders[next_id] = order
            next_id += 1
            return jsonify(representation(order)), 201, {'Location': f"{BASE}/{order['id']}"}

    @app.route(BASE + '/<int:order_id>', methods=['GET', 'PUT', 'DELETE'])
    def resource(order_id):
        with lock:
            order = orders.get(order_id)
            if order is None:
                return jsonify(error='Order not found'), 404
            if request.method in ('GET', 'HEAD'):
                return jsonify(representation(order))
            if request.method == 'DELETE':
                if order['status'] not in ('PENDING', 'CANCELLED'):
                    return jsonify(error='Cannot delete paid or shipped order'), 409
                del orders[order_id]
                return jsonify(id=order_id, deleted=True)
            if order['status'] != 'PENDING':
                return jsonify(error='Only pending orders can be replaced'), 409
            try:
                data = payload()
            except ValueError as error:
                return jsonify(error=str(error)), 400
            orders[order_id] = {**data, 'id': order_id, 'status': 'PENDING'}
            return jsonify(representation(orders[order_id]))

    @app.post(BASE + '/<int:order_id>/<action>')
    def transition(order_id, action):
        with lock:
            order = orders.get(order_id)
            if order is None or action not in ('pay', 'cancel', 'ship'):
                return jsonify(error='Order or action not found'), 404
            target = TRANSITIONS[order['status']].get(action)
            if target is None:
                return jsonify(error=f"Cannot {action} an order in {order['status']} state"), 409
            order['status'] = target
            return jsonify(representation(order))

    @app.get('/openapi.yaml')
    def contract():
        return app.response_class(openapi_yaml(), mimetype='application/yaml')

    return app


def build_openapi():
    ref = lambda name: {'$ref': '#/components/schemas/' + name}
    string = {'type': 'string', 'minLength': 1, 'pattern': r'\S'}
    item = {'type': 'object', 'additionalProperties': False,
            'required': ['product', 'quantity', 'unit_price_cents'], 'properties': {
                'product': string, 'quantity': {'type': 'integer', 'minimum': 1},
                'unit_price_cents': {'type': 'integer', 'minimum': 0}}}
    fields = {'customer': string, 'items': {'type': 'array', 'minItems': 1, 'items': ref('Item')}}
    schemas = {
        'Item': item,
        'OrderInput': {'type': 'object', 'additionalProperties': False,
                       'required': ['customer', 'items'], 'properties': fields},
        'Link': {'type': 'object', 'required': ['href', 'method'], 'properties': {
            'href': {'type': 'string'}, 'method': {'type': 'string', 'enum': ['GET', 'POST', 'PUT', 'DELETE']}}},
        'Links': {'type': 'object', 'additionalProperties': ref('Link')},
        'Order': {'type': 'object', 'required': ['id', 'customer', 'items', 'status', 'total_cents', '_links'],
                  'properties': {**fields, 'id': {'type': 'integer', 'minimum': 1},
                    'total_cents': {'type': 'integer', 'minimum': 0},
                    'status': {'type': 'string', 'enum': list(TRANSITIONS)}, '_links': ref('Links')}},
        'OrderList': {'type': 'object', 'required': ['orders', '_links'], 'properties': {
            'orders': {'type': 'array', 'items': ref('Order')}, '_links': ref('Links')}},
        'Deleted': {'type': 'object', 'required': ['id', 'deleted'], 'properties': {
            'id': {'type': 'integer'}, 'deleted': {'type': 'boolean'}}},
        'Error': {'type': 'object', 'required': ['error'], 'properties': {'error': {'type': 'string'}}},
    }
    paths = {}
    operations = [('', 'get', 'OrderList', 200, False), ('', 'post', 'Order', 201, True),
                  ('/{order_id}', 'get', 'Order', 200, False),
                  ('/{order_id}', 'put', 'Order', 200, True),
                  ('/{order_id}', 'delete', 'Deleted', 200, False)]
    operations += [('/{order_id}/' + a, 'post', 'Order', 200, False) for a in ('pay', 'cancel', 'ship')]
    for suffix, method, schema, status, body in operations:
        responses = {str(status): {'description': 'Created' if status == 201 else 'Success',
                    'content': {'application/json': {'schema': ref(schema)}}}}
        for code, description in ((400, 'Malformed input'), (401, 'Invalid or missing JWT'),
                                  (404, 'Not found'), (409, 'Invalid state transition'),
                                  (413, 'Request too large')):
            responses[str(code)] = {'description': description,
                'content': {'application/json': {'schema': ref('Error')}}}
        if status == 201:
            responses['201']['headers'] = {'Location': {'description': 'Created order URI', 'schema': {'type': 'string'}}}
        operation = {'summary': method.upper() + ' ' + BASE + suffix, 'responses': responses}
        if suffix:
            operation['parameters'] = [{'name': 'order_id', 'in': 'path', 'required': True,
                                        'schema': {'type': 'integer', 'minimum': 1}}]
        if body:
            operation['requestBody'] = {'required': True, 'content': {'application/json': {
                'schema': ref('OrderInput'), 'example': {'customer': 'Alice', 'items': [
                    {'product': 'Book', 'quantity': 2, 'unit_price_cents': 1250}]}}}}
        paths.setdefault(BASE + suffix, {})[method] = operation
    return {'openapi': '3.0.3', 'info': {'title': 'INT1405 Order Management', 'version': '1.0.0',
            'description': 'In-memory teaching service. All authenticated subjects share orders. Integer cents.'},
            'servers': [{'url': 'http://127.0.0.1:5000'}], 'security': [{'bearerAuth': []}],
            'paths': paths, 'components': {'schemas': schemas, 'securitySchemes': {
                'bearerAuth': {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'}}}}


def openapi_yaml():
    # Round trip through JSON so repeated fragments do not become YAML aliases.
    return yaml.safe_dump(json.loads(json.dumps(build_openapi())), sort_keys=False, allow_unicode=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export-openapi', action='store_true')
    parser.add_argument('--token', metavar='SUBJECT')
    args = parser.parse_args()
    if args.export_openapi:
        Path(__file__).with_name('openapi.yaml').write_text(openapi_yaml(), encoding='utf-8')
    else:
        secret = os.environ.get('ORDER_JWT_SECRET', '')
        if len(secret.encode()) < 32:
            parser.error('Set ORDER_JWT_SECRET to at least 32 bytes')
        if args.token:
            print(issue_token(secret, args.token))
        else:
            create_app(secret).run(host='127.0.0.1', port=5000, debug=False)

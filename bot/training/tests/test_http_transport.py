import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from bot.training.http_transport import PersistentRest


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    calls = []

    def log_message(self, *args):
        pass

    def respond(self):
        self.calls.append((self.command, self.path, self.client_address))
        if self.command == 'POST':
            self.rfile.read(int(self.headers['Content-Length']))
        if self.path == '/drop':
            self.connection.shutdown(2)
            self.connection.close()
            return
        payload = json.dumps({'ok': True}).encode()
        self.send_response(400 if self.path == '/error' else 200)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = respond
    do_POST = respond


class TransportTests(unittest.TestCase):
    def test_reuse_errors_and_write_is_not_replayed(self):
        Handler.calls = []
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        client = PersistentRest(f'http://127.0.0.1:{server.server_port}')
        try:
            self.assertEqual(client.request('GET', '/one', None, {})[0], 200)
            self.assertEqual(client.request('GET', '/error', None, {})[0], 400)
            self.assertEqual(client.request('POST', '/two', {'x': 1}, {})[0], 200)
            self.assertEqual(len({call[2] for call in Handler.calls}), 1)
            with self.assertRaises(Exception):
                client.request('POST', '/drop', {}, {})
            self.assertEqual(sum(call[:2] == ('POST', '/drop') for call in Handler.calls), 1)
            self.assertEqual(client.request('GET', '/reconnected', None, {})[0], 200)
        finally:
            client.close()
            server.shutdown()
            server.server_close()

"""One persistent REST connection per client, independent of the SSE stream."""
import http.client
import json
import ssl
import threading
import urllib.parse


class PersistentRest:
    def __init__(self, base_url):
        self.url = urllib.parse.urlsplit(base_url)
        if self.url.scheme not in ('http', 'https') or not self.url.hostname or self.url.username:
            raise ValueError('Expected an HTTP(S) server URL without credentials')
        self.connection = None
        self.context = ssl.create_default_context()
        self.lock = threading.Lock()

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def request(self, method, path, body, headers):
        payload = json.dumps(body).encode() if body is not None else None
        target = self.url.path.rstrip('/') + '/' + path.lstrip('/')
        # Retry an interrupted GET once. A failed write can already have reached
        # the server, so its outcome must be reconciled by the game client.
        attempts = 2 if method == 'GET' else 1
        with self.lock:
            for attempt in range(attempts):
                try:
                    if self.connection is None:
                        if self.url.scheme == 'https':
                            self.connection = http.client.HTTPSConnection(
                                self.url.hostname, self.url.port or 443, timeout=10, context=self.context)
                        else:
                            self.connection = http.client.HTTPConnection(
                                self.url.hostname, self.url.port or 80, timeout=10)
                    self.connection.request(method, target, payload, headers)
                    response = self.connection.getresponse()
                    raw = response.read()
                    status = response.status
                    if response.will_close:
                        self.close()
                    try:
                        result = json.loads(raw) if raw else None
                    except ValueError:
                        if status < 400:
                            raise
                        result = raw.decode(errors='replace')
                    return status, result
                except (OSError, http.client.HTTPException):
                    self.close()
                    if attempt + 1 == attempts:
                        raise

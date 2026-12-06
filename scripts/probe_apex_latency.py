"""Read-only HTTPS latency probe with interleaved fresh and persistent connections."""
import argparse
import http.client
import json
import math
import os
import ssl
import statistics
import time
import urllib.parse
from pathlib import Path


def describe(values):
    ordered = sorted(values)
    if not ordered:
        return {'n': 0}
    return {'n': len(values), 'p50_ms': statistics.median(values),
            'p95_ms': ordered[math.ceil(.95 * len(values)) - 1], 'max_ms': max(values)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', required=True)
    parser.add_argument('--samples', type=int, default=12)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not os.environ.get('SPICERUSH_API_KEY'):
        parser.error('SPICERUSH_API_KEY is required for authenticated game endpoints')
    endpoint = urllib.parse.urlsplit(args.server)
    if endpoint.scheme != 'https' or not endpoint.hostname or endpoint.username or endpoint.query:
        parser.error('server must be an HTTPS origin without credentials or query')
    if not 1 <= args.samples <= 60:
        parser.error('samples must be between 1 and 60')
    context = ssl.create_default_context()
    connection = http.client.HTTPSConnection(endpoint.hostname, endpoint.port or 443, timeout=5, context=context)
    rows = []
    try:
        for index in range(args.samples):
            modes = ('fresh', 'reuse') if index % 2 == 0 else ('reuse', 'fresh')
            for mode in modes:
                client = connection if mode == 'reuse' else http.client.HTTPSConnection(
                    endpoint.hostname, endpoint.port or 443, timeout=5, context=context)
                start = time.perf_counter()
                try:
                    client.request('GET', endpoint.path.rstrip('/') + '/game/state', headers={
                        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) spicerush-bot/1.0', 'Accept': 'application/json', **({'X-Api-Key': os.environ['SPICERUSH_API_KEY']} if os.environ.get('SPICERUSH_API_KEY') else {})})
                    reply = client.getresponse()
                    reply.read()
                    rows.append({'mode': mode, 'sample': index, 'status': reply.status,
                                 'ms': 1000 * (time.perf_counter() - start),
                                 'persistent_socket': client.sock is not None})
                    if reply.status in (401, 403, 429):
                        raise StopIteration
                except (OSError, http.client.HTTPException) as error:
                    rows.append({'mode': mode, 'sample': index, 'error': type(error).__name__})
                    client.close()
                finally:
                    if mode == 'fresh':
                        client.close()
                time.sleep(.25)
    except StopIteration:
        pass
    finally:
        connection.close()
    summary = {mode: describe([r['ms'] for r in rows if r['mode'] == mode and r.get('status') == 200])
               for mode in ('fresh', 'reuse')}
    report = {'server': args.server, 'endpoint': '/game/state', 'authenticated': bool(os.environ.get('SPICERUSH_API_KEY')),
              'summary': summary, 'rows': rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()

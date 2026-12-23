#!/usr/bin/env python3
# agata-monitor HTTP server — serves viewer + metrics endpoint
# Uso: python3 server.py [--port PORT] [--metrics-path PATH]

import argparse
import http.server
import json
import os
from pathlib import Path
from http import HTTPStatus

BASE_DIR = Path(__file__).parent.resolve()

def make_handler(metrics_path):
    class MetricsHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(BASE_DIR), **kwargs)

        def do_GET(self):
            path = self.path.split('?')[0]
            if path == '/metrics.jsonl':
                self.serve_metrics()
            else:
                super().do_GET()

        def serve_metrics(self):
            try:
                lines = []
                if metrics_path.exists():
                    with open(metrics_path, 'r') as f:
                        lines = f.readlines()
                last_lines = lines[-100:] if len(lines) > 100 else lines
                data = [json.loads(line.strip()) for line in last_lines if line.strip()]
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())
            except Exception as e:
                self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR, str(e))

        def log_message(self, format, *args):
            pass

    return MetricsHandler

def main():
    parser = argparse.ArgumentParser(description='Agata Monitor HTTP Server')
    parser.add_argument('--port', type=int, default=20147, help='Port to listen on (default: 20147)')
    parser.add_argument('--bind', default='127.0.0.1', help='Bind address (default: 127.0.0.1)')
    parser.add_argument('--metrics-path', help='Path to metrics.jsonl')
    args = parser.parse_args()

    metrics_path = Path(args.metrics_path).expanduser() if args.metrics_path else Path.home() / '.cache' / 'agata' / 'monitor' / 'metrics.jsonl'

    handler = make_handler(metrics_path)

    with http.server.ThreadingHTTPServer((args.bind, args.port), handler) as httpd:
        print(f"Agata Monitor server running at http://{args.bind}:{args.port}")
        print(f"Metrics file: {metrics_path}")
        print(f"Viewer: http://{args.bind}:{args.port}/viewer.html")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")

if __name__ == '__main__':
    main()
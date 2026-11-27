"""Serve only the local static build on the loopback address."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Timer
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--port', type=int, default=8765)
parser.add_argument('--open', action='store_true')
args = parser.parse_args()
site = ROOT / 'dist'
if not (site / 'index.html').is_file():
    parser.exit(1, 'Missing dist/index.html. Build or extract the site first.\n')
try:
    server = ThreadingHTTPServer(
        ('127.0.0.1', args.port), partial(SimpleHTTPRequestHandler, directory=site)
    )
except OSError as error:
    parser.exit(1, f'Cannot start loopback server: {error}\n')
with server:
    address = f'http://127.0.0.1:{server.server_port}/'
    print(f'{address}  (Ctrl+C to stop)', flush=True)
    if args.open:
        browser = Timer(0.2, webbrowser.open, args=(address,))
        browser.daemon = True
        browser.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

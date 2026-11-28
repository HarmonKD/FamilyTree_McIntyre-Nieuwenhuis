#!/usr/bin/env python3
"""
Serve the family tree on a local web server (Python standard library only).

    python3 server.py                 # http://localhost:8000
    python3 server.py --port 8080
    python3 server.py --lan           # let other devices on your Wi-Fi open it
"""
import argparse
import functools
import http.server
import socket
import sys
import webbrowser
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent / "public"


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".json": "application/json",
        ".css": "text/css",
        ".svg": "image/svg+xml",
    }

    def do_GET(self):
        # the site's main page is "Family Tree Program.html" (there is no index.html)
        if self.path.split("?")[0] in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/Family%20Tree%20Program.html" + (self.path[1:] if self.path.startswith("/?") else ""))
            self.end_headers()
            return
        super().do_GET()

    def end_headers(self):
        # images never change once built; the app code and data may
        if self.path.startswith("/media/"):
            self.send_header("Cache-Control", "public, max-age=604800")
        else:
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt, *args):
        if "--quiet" not in sys.argv:
            super().log_message(fmt, *args)


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description="Serve the interactive family tree.")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--lan", action="store_true", help="listen on all network interfaces (other devices on your network can connect)")
    ap.add_argument("--open", action="store_true", help="open the tree in your web browser")
    ap.add_argument("--quiet", action="store_true", help="do not log every request")
    args = ap.parse_args()

    if not (PUBLIC / "data" / "family.json").exists():
        sys.exit("public/data/family.json is missing — run the build step first (see README.md).")

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    handler = functools.partial(Handler, directory=str(PUBLIC))
    with http.server.ThreadingHTTPServer((host, args.port), handler) as httpd:
        url = f"http://localhost:{args.port}/"
        print(f"Family tree is running at {url}")
        if args.lan:
            print(f"Other devices on your network can use http://{lan_ip()}:{args.port}/")
        print("Press Ctrl+C to stop.")
        if args.open:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()

"""ViloxAPI server: OpenAI-compatible gateway, standard library only.

Endpoints:
  GET  /healthz              -> {"status": "ok", "service": "viloxapi"}
  GET  /v1/models            -> model list (Bearer auth)
  POST /v1/chat/completions  -> proxied to upstream, streaming passthrough

Auth: every /v1/* request must carry `Authorization: Bearer <VILOXAPI_KEY>`.
Fails closed: if VILOXAPI_KEY is empty, /v1/* always returns 401.
The upstream key never leaves this process; it is never logged or returned.
"""
import json
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .config import Config


def make_handler(config: Config):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"ViloxAPI/{__version__}"

        def log_message(self, fmt, *args):  # keep logs free of headers/secrets
            pass

        # -- helpers -----------------------------------------------------
        def _send_json(self, status: int, payload: dict):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self) -> bool:
            if not config.api_key:
                return False
            header = self.headers.get("Authorization", "")
            return header == f"Bearer {config.api_key}"

        def _require_auth(self) -> bool:
            if self._authorized():
                return True
            self._send_json(401, {"error": {"message": "Invalid API key",
                                             "type": "invalid_request_error"}})
            return False

        # -- routes ------------------------------------------------------
        def do_GET(self):
            if self.path == "/healthz":
                self._send_json(200, {"status": "ok", "service": "viloxapi",
                                      "version": __version__})
            elif self.path == "/v1/models":
                if not self._require_auth():
                    return
                self._send_json(200, {"object": "list", "data": [
                    {"id": config.model_name, "object": "model",
                     "owned_by": "vilox"}]})
            else:
                self._send_json(404, {"error": {"message": "Not found"}})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self._send_json(404, {"error": {"message": "Not found"}})
                return
            if not self._require_auth():
                return
            if not config.upstream_base_url:
                self._send_json(503, {"error": {
                    "message": "Upstream not configured",
                    "type": "server_error"}})
                return
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                self._send_json(400, {"error": {"message": "Invalid JSON"}})
                return
            payload["model"] = config.model_name
            self._proxy(payload)

        def _proxy(self, payload: dict):
            url = config.upstream_base_url + "/chat/completions"
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {config.upstream_api_key}"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=600) as resp:
                    self.send_response(resp.status)
                    self.send_header("Content-Type",
                                     resp.headers.get("Content-Type",
                                                      "application/json"))
                    self.end_headers()
                    while True:
                        chunk = resp.read(8192)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        self.wfile.flush()
            except urllib.error.HTTPError as exc:
                body = exc.read()
                self.send_response(exc.code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                self._send_json(502, {"error": {
                    "message": "Upstream unreachable", "type": "server_error"}})

    return Handler


def serve(config: Config) -> None:
    server = ThreadingHTTPServer((config.host, config.port),
                                 make_handler(config))
    print(f"ViloxAPI {__version__} listening on {config.host}:{config.port}")
    server.serve_forever()

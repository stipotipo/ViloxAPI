import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.config import Config
from app.server import make_handler


def start(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


class FakeUpstream(BaseHTTPRequestHandler):
    seen_auth = None
    seen_model = None

    def log_message(self, *args):
        pass

    def do_POST(self):
        FakeUpstream.seen_auth = self.headers.get("Authorization")
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeUpstream.seen_model = payload.get("model")
        body = json.dumps({"choices": [{"message": {"content": "halo"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def make_config(upstream_url):
    return Config(api_key="test-key", upstream_base_url=upstream_url,
                  upstream_api_key="upstream-secret", host="127.0.0.1",
                  port=0, model_name="vilox-spark")


def request(url, key=None, payload=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_health_and_auth_and_proxy():
    upstream, upstream_url = start(FakeUpstream)
    server, base = start(make_handler(make_config(upstream_url + "/v1")))
    try:
        status, body = request(base + "/healthz")
        assert status == 200 and body["service"] == "viloxapi"

        status, _ = request(base + "/v1/models")
        assert status == 401
        status, _ = request(base + "/v1/models", key="wrong")
        assert status == 401
        status, body = request(base + "/v1/models", key="test-key")
        assert status == 200 and body["data"][0]["id"] == "vilox-spark"

        status, body = request(base + "/v1/chat/completions", key="test-key",
                               payload={"messages": [{"role": "user",
                                                      "content": "hi"}]})
        assert status == 200
        assert body["choices"][0]["message"]["content"] == "halo"
        assert FakeUpstream.seen_auth == "Bearer upstream-secret"
        assert FakeUpstream.seen_model == "vilox-spark"
    finally:
        server.shutdown()
        upstream.shutdown()


def test_fail_closed_without_key():
    config = Config(api_key="", upstream_base_url="", upstream_api_key="",
                    host="127.0.0.1", port=0, model_name="vilox-spark")
    server, base = start(make_handler(config))
    try:
        status, _ = request(base + "/v1/models", key="anything")
        assert status == 401
    finally:
        server.shutdown()

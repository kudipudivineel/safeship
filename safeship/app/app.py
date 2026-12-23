"""SafeShip: a small URL shortener with a switch that makes a release fail."""
import os
import random
import secrets
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, redirect, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

app = Flask(__name__)

REQUESTS = Counter("http_requests_total", "Requests served", ["status"])


class MemoryStore:
    """Used for local runs and tests."""

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value):
        self.data[key] = value


class RedisStore:
    """Used in Kubernetes, so every pod sees the same links."""

    def __init__(self, url):
        import redis

        self.client = redis.from_url(url, decode_responses=True)

    def get(self, key):
        return self.client.get(key)

    def set(self, key, value):
        self.client.set(key, value, ex=3600)


redis_url = os.getenv("REDIS_URL")
store = RedisStore(redis_url) if redis_url else MemoryStore()

UNTRACKED = {"/healthz", "/metrics"}


@app.before_request
def inject_failure():
    """FAIL_RATE=0.5 makes about half of all user requests return 500."""
    if request.path in UNTRACKED:
        return None
    if random.random() < float(os.getenv("FAIL_RATE", "0")):
        return jsonify(error="injected failure"), 500
    return None


@app.after_request
def count(response):
    if request.path not in UNTRACKED:
        REQUESTS.labels(status=str(response.status_code)).inc()
    return response


@app.post("/api/shorten")
def shorten():
    body = request.get_json(silent=True)
    url = body.get("url") if isinstance(body, dict) else None
    if not isinstance(url, str):
        return jsonify(error="send JSON like {\"url\": \"https://example.com\"}"), 400
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return jsonify(error="url must start with http:// or https://"), 400
    code = secrets.token_urlsafe(6)
    store.set(code, url)
    return jsonify(code=code), 201


@app.get("/<code>")
def follow(code):
    url = store.get(code)
    if url is None:
        return jsonify(error="not found"), 404
    return redirect(url, code=302)


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)

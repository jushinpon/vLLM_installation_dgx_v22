#!/usr/bin/env python3
"""Admission gate for the MEL lab vLLM gateway (S11).

Sits between nginx (:8008 candidate) and Bifrost (127.0.0.1:8081) on master.
Python 3.6 stdlib only (master runs CentOS 8 python3.6).

Responsibilities
  * bounded global concurrency (max_concurrent) + per-student concurrency cap
  * bounded waiting queue (max_queue) with per-student queue cap (fairness)
  * token-aware reservation against a KV/token budget
  * overload -> HTTP 429 JSON (compatible OpenAI error shape) + Retry-After
  * wait timeout -> HTTP 503 JSON
  * streaming pass-through; client disconnect closes the upstream request
  * releases reservations on completion / error / disconnect
  * /v1/models, /healthz, /metrics pass through without admission

The student identity comes from the X-Student-ID header written by nginx from
its token map (clients cannot set it: nginx overwrites via proxy_set_header).
"""
import argparse
import json
import os
import sys
import threading
import time
import http.client
import socket
from collections import deque, Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

ADMITTED_PATHS = ("/v1/chat/completions", "/v1/completions", "/v1/responses", "/v1/embeddings")
HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
              "te", "trailers", "transfer-encoding", "upgrade"}


class Overload(Exception):
    def __init__(self, code, message, status, retry_after):
        Exception.__init__(self, message)
        self.code = code
        self.message = message
        self.status = status
        self.retry_after = retry_after


class Gate(object):
    def __init__(self, cfg):
        self.cfg = cfg
        self.lock = threading.Condition()
        self.running = 0
        self.tokens_reserved = 0
        self.student_running = Counter()
        self.student_waiting = Counter()
        self.queue = deque()

    def _can_run(self, student, tokens):
        return (self.running < self.cfg.max_concurrent
                and self.student_running[student] < self.cfg.per_student_concurrent
                and self.tokens_reserved + tokens <= self.cfg.token_budget)

    def acquire(self, student, tokens):
        with self.lock:
            if tokens > self.cfg.token_budget:
                raise Overload("overload_token_budget", "request exceeds gateway token budget", 429,
                               self.cfg.retry_after_s)
            if not self.queue and self._can_run(student, tokens):
                self.running += 1
                self.student_running[student] += 1
                self.tokens_reserved += tokens
                return 0.0
            if len(self.queue) >= self.cfg.max_queue:
                raise Overload("overload_queue_full", "gateway overloaded: queue full", 429,
                               self.cfg.retry_after_s)
            if self.student_waiting[student] >= self.cfg.per_student_queue:
                raise Overload("overload_student_queue", "gateway overloaded: too many queued requests for this token",
                               429, self.cfg.retry_after_s)
            entry = [student, tokens, time.monotonic()]
            self.queue.append(entry)
            self.student_waiting[student] += 1
            t0 = time.monotonic()
            try:
                while True:
                    if self.queue and self.queue[0] is entry and self._can_run(student, tokens):
                        self.queue.popleft()
                        self.student_waiting[student] -= 1
                        self.running += 1
                        self.student_running[student] += 1
                        self.tokens_reserved += tokens
                        self.lock.notify_all()
                        return time.monotonic() - t0
                    remaining = t0 + self.cfg.max_wait_s - time.monotonic()
                    if remaining <= 0:
                        raise Overload("overload_queue_timeout",
                                       "gateway busy: request waited too long in the queue",
                                       503, self.cfg.retry_after_s)
                    self.lock.wait(min(remaining, 1.0))
            except BaseException:
                if entry in self.queue:
                    self.queue.remove(entry)
                    self.student_waiting[student] -= 1
                    self.lock.notify_all()
                raise

    def release(self, student, tokens):
        with self.lock:
            self.running = max(0, self.running - 1)
            self.student_running[student] = max(0, self.student_running[student] - 1)
            self.tokens_reserved = max(0, self.tokens_reserved - tokens)
            self.lock.notify_all()

    def snapshot(self):
        with self.lock:
            return {
                "running": self.running,
                "queued": len(self.queue),
                "tokens_reserved": self.tokens_reserved,
                "student_running": dict(self.student_running),
                "student_waiting": dict(self.student_waiting),
            }


def estimate_tokens(body):
    try:
        d = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        return 0
    prompt = d.get("prompt")
    messages = d.get("messages")
    chars = 0
    if isinstance(prompt, str):
        chars += len(prompt)
    elif isinstance(prompt, list):
        chars += sum(len(str(x)) for x in prompt)
    if isinstance(messages, list):
        for m in messages:
            if isinstance(m, dict):
                c = m.get("content")
                if isinstance(c, str):
                    chars += len(c)
                elif isinstance(c, list):
                    chars += sum(len(json.dumps(x)) for x in c)
                if m.get("tool_calls"):
                    chars += len(json.dumps(m["tool_calls"]))
            chars += 8
    for t in (d.get("tools") or []):
        chars += len(json.dumps(t))
    max_tokens = d.get("max_completion_tokens") or d.get("max_tokens") or 1024
    try:
        max_tokens = int(max_tokens)
    except Exception:
        max_tokens = 1024
    return int(chars / 3.2) + 64 + max(0, min(max_tokens, 65536))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    gate = None  # set in main()
    cfg = None

    def log_message(self, fmt, *args):
        sys.stderr.write("[admission] %s - %s\n" % (self.address_string(), fmt % args))

    def _send_json(self, status, payload, extra_headers=None):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def _read_body(self):
        length = self.headers.get("Content-Length")
        if length is not None:
            try:
                n = int(length)
            except ValueError:
                n = 0
            return self.rfile.read(min(n, self.cfg.max_body_bytes))
        if (self.headers.get("Transfer-Encoding") or "").lower() == "chunked":
            return self._read_chunked()
        return b""

    def _read_chunked(self):
        out = bytearray()
        while True:
            line = self.rfile.readline(65536).strip()
            if not line:
                break
            try:
                size = int(line.split(b";")[0], 16)
            except ValueError:
                break
            if size == 0:
                self.rfile.readline(65536)
                break
            if len(out) + size > self.cfg.max_body_bytes:
                break
            out += self.rfile.read(size)
            self.rfile.readline(65536)
        return bytes(out)

    def _proxy(self, method, body, admit):
        student = (self.headers.get("X-Student-ID") or "anonymous").strip() or "anonymous"
        tokens = 0
        if admit:
            tokens = estimate_tokens(body)
            try:
                waited = self.gate.acquire(student, tokens)
            except Overload as e:
                self._send_json(e.status, {"error": {"message": e.message, "type": e.code, "code": e.code}},
                                {"Retry-After": str(e.retry_after)})
                return
            if waited > 0.05:
                sys.stderr.write("[admission] student=%s waited=%.1fs tokens=%d\n" % (student, waited, tokens))
        upstream = None
        try:
            headers = {}
            for k, v in self.headers.items():
                if k.lower() in HOP_BY_HOP:
                    continue
                headers[k] = v
            headers["Host"] = "%s:%d" % (self.cfg.backend_host, self.cfg.backend_port)
            headers["Connection"] = "close"
            if body:
                headers["Content-Length"] = str(len(body))
            upstream = http.client.HTTPConnection(self.cfg.backend_host, self.cfg.backend_port, timeout=900)
            upstream.request(method, self.path, body=body if body else None, headers=headers)
            resp = upstream.getresponse()
            # client-disconnect monitor: if the client socket reaches EOF, drop the
            # upstream connection so vLLM cancels the generation and we release the slot.
            stop_mon = threading.Event()
            conn = self.connection

            def _monitor():
                while not stop_mon.is_set():
                    try:
                        r, _, _ = select.select([conn], [], [], 0.5)
                    except Exception:
                        return
                    if r:
                        try:
                            peek = conn.recv(1, socket.MSG_PEEK)
                        except Exception:
                            peek = b""
                        if peek == b"":
                            sys.stderr.write("[admission] monitor_eof -> closing upstream\n")
                            sys.stderr.flush()
                            try:
                                upstream.close()
                            except Exception:
                                pass
                            return

            threading.Thread(target=_monitor, daemon=True).start()
            self.send_response(resp.status, resp.reason)
            for k, v in resp.getheaders():
                if k.lower() in HOP_BY_HOP or k.lower() == "content-length":
                    continue
                self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = resp.read(4096)
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, socket.error):
                    # client went away -> drop upstream connection so vLLM cancels
                    sys.stderr.write("[admission] client_disconnect student=%s\n" % student)
                    try:
                        upstream.close()
                    except Exception:
                        pass
                    return
            self.close_connection = True
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self._send_json(502, {"error": {"message": "admission gate upstream error: %s" % e,
                                                "type": "bad_gateway", "code": "bad_gateway"}})
            except Exception:
                pass
        finally:
            try:
                stop_mon.set()
            except Exception:
                pass
            if upstream is not None:
                try:
                    upstream.close()
                except Exception:
                    pass
            if admit:
                self.gate.release(student, tokens)

    def _handle(self, method):
        if self.path.startswith("/_admission/state"):
            self._send_json(200, self.gate.snapshot())
            return
        admit = method in ("POST", "PUT") and any(self.path.split("?")[0] == p for p in ADMITTED_PATHS)
        body = self._read_body() if method in ("POST", "PUT", "PATCH") else b""
        self._proxy(method, body, admit)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")

    def do_OPTIONS(self):
        self._handle("OPTIONS")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen-host", default="127.0.0.1")
    ap.add_argument("--listen-port", type=int, default=8009)
    ap.add_argument("--backend-host", default="127.0.0.1")
    ap.add_argument("--backend-port", type=int, default=8081)
    ap.add_argument("--max-concurrent", type=int, default=10)
    ap.add_argument("--per-student-concurrent", type=int, default=4)
    ap.add_argument("--max-queue", type=int, default=20)
    ap.add_argument("--per-student-queue", type=int, default=2)
    ap.add_argument("--token-budget", type=int, default=1500000)
    ap.add_argument("--max-wait-s", type=float, default=120.0)
    ap.add_argument("--retry-after-s", type=int, default=5)
    ap.add_argument("--max-body-bytes", type=int, default=100 * 1024 * 1024)
    cfg = ap.parse_args()

    Handler.gate = Gate(cfg)
    Handler.cfg = cfg
    srv = ThreadingHTTPServer((cfg.listen_host, cfg.listen_port), Handler)
    sys.stderr.write("[admission] listening on %s:%d -> %s:%d (max_concurrent=%d queue=%d token_budget=%d)\n" % (
        cfg.listen_host, cfg.listen_port, cfg.backend_host, cfg.backend_port,
        cfg.max_concurrent, cfg.max_queue, cfg.token_budget))
    sys.stderr.flush()
    srv.serve_forever()


if __name__ == "__main__":
    main()

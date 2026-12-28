#!/usr/bin/env python3
"""mel_reasoning_normalizer.py - compatibility shim between the nginx gateway and vLLM.

Why: vLLM's Qwen4 chat renderer accepts reasoning_effort only in
{none, low, high, xhigh} (plus 'off' as an internal alias of none) and rejects
mutually contradictory thinking controls with HTTP 400
("conflict thinking settings: enable_thinking=... reasoning_effort=..."). Normal
OpenAI-style clients send other values (minimal, medium, max, off) and often both
fields at once (e.g. a provider config pins chat_template_kwargs.enable_thinking
while the agent sends reasoning_effort). This stdlib-only HTTP proxy sits between
nginx and vLLM and rewrites only the request body of chat/completions calls:

  * reasoning_effort synonyms: minimal->low, medium->high, max->xhigh, off->none
  * unknown / non-string reasoning_effort is dropped (server default applies)
  * if chat_template_kwargs.enable_thinking is present it wins:
      enable_thinking=false  -> reasoning_effort="none"
      enable_thinking=true   -> reasoning_effort="high" when effort is none
  * everything else (streaming SSE, tools, images, headers, errors) passes
    through byte-for-byte; no prompt text or tokens are logged.

One short INFO line per rewritten request goes to stderr (systemd journal).
"""
import argparse
import json
import socket
import socketserver
import sys
import time
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer

HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-length", "host",
}

EFFORT_MAP = {"minimal": "low", "medium": "high", "max": "xhigh", "off": "none"}
VALID_EFFORTS = {"none", "low", "high", "xhigh"}


def _as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        s = value.strip().lower()
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off"):
            return False
    return None


def normalize_body(raw):
    """Return (body_bytes, changes_list). Rewrites only when needed."""
    try:
        obj = json.loads(raw)
    except Exception:
        return raw, []
    if not isinstance(obj, dict):
        return raw, []

    changes = []
    ctk = obj.get("chat_template_kwargs")
    has_et = False
    et = None
    if isinstance(ctk, dict) and "enable_thinking" in ctk:
        parsed = _as_bool(ctk["enable_thinking"])
        if parsed is not None:
            has_et = True
            et = parsed
            if not isinstance(ctk["enable_thinking"], bool):
                ctk["enable_thinking"] = parsed
                changes.append("enable_thinking coerced to %s" % parsed)

    has_eff = "reasoning_effort" in obj and obj.get("reasoning_effort") is not None
    effort = obj.get("reasoning_effort")
    new_eff = None
    drop_eff = False
    if has_eff:
        if not isinstance(effort, str):
            drop_eff = True
            changes.append("reasoning_effort non-string dropped")
        else:
            k = effort.strip().lower()
            k = EFFORT_MAP.get(k, k)
            if k in VALID_EFFORTS:
                new_eff = k
                if new_eff != effort:
                    changes.append("reasoning_effort %s->%s" % (effort, new_eff))
            else:
                drop_eff = True
                changes.append("reasoning_effort %r dropped" % (effort,))

    if has_et and not drop_eff and has_eff:
        if et is False and new_eff != "none":
            changes.append("enable_thinking=false forces effort none")
            new_eff = "none"
        elif et is True and new_eff == "none":
            changes.append("enable_thinking=true forces effort high")
            new_eff = "high"

    if has_eff:
        if drop_eff:
            obj.pop("reasoning_effort", None)
        elif obj.get("reasoning_effort") != new_eff:
            obj["reasoning_effort"] = new_eff

    if not changes:
        return raw, []
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), changes


class NormalizerHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "mel-normalizer/1.0"

    def log_message(self, fmt, *args):  # silence default access log
        return

    def _read_body(self):
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            chunks = []
            while True:
                line = self.rfile.readline()
                if not line:
                    break
                size_part = line.strip().split(b";")[0]
                if not size_part:
                    continue
                try:
                    size = int(size_part, 16)
                except ValueError:
                    break
                if size == 0:
                    while True:
                        trailer = self.rfile.readline()
                        if trailer in (b"\r\n", b"\n", b""):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        cl = self.headers.get("Content-Length")
        if cl is not None:
            try:
                n = int(cl)
            except ValueError:
                return b""
            return self.rfile.read(n) if n > 0 else b""
        return b""

    def _fail(self, status, message):
        body = json.dumps({"error": {"message": message, "type": "BadGateway", "code": status}}).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
        except Exception:
            pass
        self.close_connection = True

    def _handle(self, method):
        path = self.path
        body = self._read_body() if method in ("POST", "PUT", "PATCH") else b""

        headers = {}
        for k, v in self.headers.items():
            lk = k.lower()
            if lk in HOP_HEADERS:
                continue
            headers[k] = v

        pure_path = path.split("?", 1)[0].rstrip("/")
        if method == "POST" and body and pure_path.endswith(("/chat/completions", "/completions")):
            ctype = (self.headers.get("Content-Type") or "").lower()
            if "json" in ctype or body.lstrip()[:1] == b"{":
                new_body, changes = normalize_body(body)
                if changes:
                    sys.stderr.write("%s normalized path=%s changes=%s\n" % (
                        time.strftime("%Y-%m-%dT%H:%M:%S"), pure_path, "; ".join(changes)))
                    sys.stderr.flush()
                    body = new_body

        up_host = self.server.upstream
        up_port = self.server.upstream_port
        conn = http.client.HTTPConnection(up_host, up_port, timeout=60)
        try:
            conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            conn.putheader("Host", "%s:%d" % (up_host, up_port))
            for k, v in headers.items():
                conn.putheader(k, v)
            if body or method in ("POST", "PUT", "PATCH"):
                conn.putheader("Content-Length", str(len(body)))
            conn.putheader("Connection", "close")
            conn.endheaders()
            if body:
                conn.send(body)
            if conn.sock is not None:
                conn.sock.settimeout(1200.0)
            resp = conn.getresponse()
        except Exception as exc:
            try:
                conn.close()
            except Exception:
                pass
            self._fail(502, "normalizer upstream error: %s" % exc)
            return

        try:
            self.send_response_only(resp.status, resp.reason)
            for k, v in resp.getheaders():
                if k.lower() in HOP_HEADERS:
                    continue
                self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            return

        try:
            while True:
                if hasattr(resp, "read1"):
                    chunk = resp.read1(65536)
                else:
                    chunk = resp.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, OSError):
            pass  # client disconnected -> closing conn cancels generation upstream
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def do_GET(self):
        self._handle("GET")

    def do_HEAD(self):
        self._handle("HEAD")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_PATCH(self):
        self._handle("PATCH")

    def do_DELETE(self):
        self._handle("DELETE")

    def do_OPTIONS(self):
        self._handle("OPTIONS")


class NormalizerServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    ap = argparse.ArgumentParser(description="mel_llm reasoning_effort normalizer proxy")
    ap.add_argument("--listen", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8010)
    ap.add_argument("--upstream", default="node13")
    ap.add_argument("--upstream-port", type=int, default=8000)
    args = ap.parse_args()
    srv = NormalizerServer((args.listen, args.port), NormalizerHandler)
    srv.upstream = args.upstream
    srv.upstream_port = args.upstream_port
    sys.stderr.write("%s listening %s:%d -> %s:%d\n" % (
        time.strftime("%Y-%m-%dT%H:%M:%S"), args.listen, args.port, args.upstream, args.upstream_port))
    sys.stderr.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

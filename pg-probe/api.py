# -*- coding: utf-8 -*-
"""Small client for a local Fineract test server. Records when each call starts and ends, so that the
errors in the database's own log can be matched to the call that caused them."""
import base64
import http.client
import json
import ssl
import time
import urllib.parse

HOST, PORT, PREFIX = "localhost", 8443, "/fineract-provider/api/v1"
AUTH = "Basic " + base64.b64encode(b"mifos:password").decode()
CONTEXT = ssl._create_unverified_context()  # the test server has a self-signed certificate


class Api:
    def __init__(self, log_path):
        self.conn = None
        self.calls = []
        self.log = open(log_path, "a", encoding="utf-8")

    def raw(self, method, path, body=None, timeout=120):
        headers = {"Authorization": AUTH, "Fineract-Platform-TenantId": "default", "Accept": "*/*"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        for attempt in (1, 2):
            try:
                if self.conn is None:
                    self.conn = http.client.HTTPSConnection(HOST, PORT, context=CONTEXT, timeout=timeout)
                self.conn.request(method, path, body=data, headers=headers)
                answer = self.conn.getresponse()
                return answer.status, answer.read()
            except (http.client.HTTPException, OSError) as e:
                self.conn = None
                if attempt == 2:
                    return 0, repr(e).encode()

    def call(self, method, path, query=None, body=None, tag="", timeout=120):
        """Returns (status, parsed JSON or text) and writes one line to the call log."""
        url = PREFIX[:-3] + path[3:] if path.startswith("/../") else PREFIX + path  # "/../v2/..." means the v2 API
        if query:
            url += "?" + urllib.parse.urlencode(query)
        start = time.time()
        status, raw = self.raw(method, url, body, timeout)
        end = time.time()
        text = raw.decode("utf-8", "replace")
        try:
            parsed = json.loads(text) if text else None
        except ValueError:
            parsed = text
        entry = {"n": len(self.calls) + 1, "tag": tag, "method": method, "path": path, "query": query or {},
                 "status": status, "start": start, "end": end, "bytes": len(raw)}
        if status >= 400 or status == 0:
            entry["error"] = text[:1500]
        if body is not None:
            entry["body"] = body
        self.calls.append(entry)
        self.log.write(json.dumps(entry) + "\n")
        self.log.flush()
        time.sleep(0.003)
        return status, parsed

    def get(self, path, query=None, tag=""):
        return self.call("GET", path, query, tag=tag)

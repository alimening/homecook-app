"""Admin API: add/remove people and dishes."""

import json
import os
import time
from http.server import BaseHTTPRequestHandler
import urllib.request

APP_TOKEN = "LaOqbiQmfaRu0esqkC0cZ8GZnce"
TABLE_ID = "tbl92xAQAqpLp2EO"
BASE = "https://open.feishu.cn"

FIELD_IDS = {
    "boss": "fldfGWeEUk",
    "dish": "fldhCgpWiz",
}

_token_cache = {"token": None, "expires": 0}


def get_tenant_token():
    now = time.time()
    if _token_cache["token"] and _token_cache["expires"] > now:
        return _token_cache["token"]
    data = json.dumps(
        {
            "app_id": os.environ["FEISHU_APP_ID"].strip(),
            "app_secret": os.environ["FEISHU_APP_SECRET"].strip(),
        }
    ).encode()
    req = urllib.request.Request(
        f"{BASE}/open-apis/auth/v3/tenant_access_token/internal",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
    _token_cache["token"] = resp["tenant_access_token"]
    _token_cache["expires"] = now + resp.get("expire", 7200) - 300
    return _token_cache["token"]


def get_all_fields(token):
    """Get all fields and return a dict of field_name -> {options, field_id}."""
    req = urllib.request.Request(
        f"{BASE}/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{TABLE_ID}/fields",
        headers={"Authorization": f"Bearer {token}"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
    result = {}
    for item in resp.get("data", {}).get("items", []):
        result[item["field_name"]] = {
            "field_id": item["field_id"],
            "type": item["type"],
            "options": [
                o["name"] for o in (item.get("property") or {}).get("options", [])
            ],
        }
    return result


def update_field_options(token, field_id, field_name, field_type, options):
    data = json.dumps(
        {
            "field_name": field_name,
            "type": field_type,
            "property": {"options": [{"name": n} for n in options]},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{TABLE_ID}/fields/{field_id}",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
        method="PUT",
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
    return resp.get("code") == 0


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length))
            action = body.get("action")
            token = get_tenant_token()
            fields = get_all_fields(token)

            if action == "add_person":
                name = body["name"].strip()
                f = fields.get("\u8001\u677f", {})
                opts = f.get("options", [])
                if name in opts:
                    self._json(200, {"ok": True, "msg": "already exists"})
                    return
                opts.append(name)
                ok = update_field_options(
                    token, f["field_id"], "\u8001\u677f", f["type"], opts
                )
                self._json(200, {"ok": ok})

            elif action == "add_dish":
                name = body["name"].strip()
                f = fields.get("\u83dc\u5355", {})
                opts = f.get("options", [])
                if name in opts:
                    self._json(200, {"ok": True, "msg": "already exists"})
                    return
                opts.append(name)
                ok = update_field_options(
                    token, f["field_id"], "\u83dc\u5355", f["type"], opts
                )
                self._json(200, {"ok": ok})

            elif action == "remove_dish":
                name = body["name"].strip()
                f = fields.get("\u83dc\u5355", {})
                opts = [o for o in f.get("options", []) if o != name]
                ok = update_field_options(
                    token, f["field_id"], "\u83dc\u5355", f["type"], opts
                )
                self._json(200, {"ok": ok})

            else:
                self._json(400, {"ok": False, "error": "unknown action"})

        except Exception as e:
            self._json(500, {"ok": False, "error": str(e)})

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

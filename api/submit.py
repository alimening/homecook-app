"""Submit a food order to Feishu bitable."""

import json
import os
import time
from http.server import BaseHTTPRequestHandler
import urllib.request

APP_TOKEN = "LaOqbiQmfaRu0esqkC0cZ8GZnce"
TABLE_ID = "tbl92xAQAqpLp2EO"
BASE = "https://open.feishu.cn"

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


def create_record(token, order):
    # Parse date string "2026/03/12" to timestamp (milliseconds)
    date_str = order.get("date", time.strftime("%Y/%m/%d"))
    try:
        ts = int(time.mktime(time.strptime(date_str, "%Y/%m/%d"))) * 1000
    except ValueError:
        ts = int(time.time()) * 1000

    fields = {
        "\u65e5\u671f": ts,
        "\u8001\u677f": order["name"],
        "\u83dc\u5355": order["dish"],
    }
    if order.get("allergy"):
        fields["\u5fcc\u53e3"] = order["allergy"]
    if order.get("suggestion"):
        fields["\u6539\u826f\u5efa\u8bae"] = order["suggestion"]

    data = json.dumps({"fields": fields}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{TABLE_ID}/records",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
    return resp.get("code") == 0


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length))
            token = get_tenant_token()
            ok = create_record(token, body)
            result = json.dumps({"ok": ok})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(result.encode())
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

"""Get menu options and today's records from Feishu bitable."""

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


def get_fields(token):
    req = urllib.request.Request(
        f"{BASE}/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{TABLE_ID}/fields",
        headers={"Authorization": f"Bearer {token}"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
    dishes = []
    people = []
    for item in resp.get("data", {}).get("items", []):
        if item.get("field_name") == "\u83dc\u5355":
            for opt in (item.get("property") or {}).get("options", []):
                dishes.append(opt["name"])
        elif item.get("field_name") == "\u8001\u677f":
            for opt in (item.get("property") or {}).get("options", []):
                people.append(opt["name"])
    return dishes, people


def get_tomorrow_records(token):
    import datetime

    tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).strftime("%Y/%m/%d")
    data = json.dumps(
        {
            "field_names": ["\u65e5\u671f", "\u8001\u677f", "\u83dc\u5355"],
            "filter": {
                "conjunction": "and",
                "conditions": [
                    {
                        "field_name": "\u65e5\u671f",
                        "operator": "is",
                        "value": [tomorrow],
                    }
                ],
            },
        }
    ).encode()
    req = urllib.request.Request(
        f"{BASE}/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{TABLE_ID}/records/search",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
    except Exception:
        return []
    records = []
    for item in resp.get("data", {}).get("items", []):
        fields = item.get("fields", {})
        name = fields.get("\u8001\u677f", "")
        dish = fields.get("\u83dc\u5355", "")
        if name and dish:
            records.append({"name": name, "dish": dish})
    return records


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            token = get_tenant_token()
            dishes, people = get_fields(token)
            today_records = get_tomorrow_records(token)
            body = json.dumps(
                {"dishes": dishes, "people": people, "today_records": today_records},
                ensure_ascii=False,
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body.encode())
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())

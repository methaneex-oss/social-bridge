"""Shared helpers for Social Bridge (stdlib only, no installs).

Secrets live in secrets/ next to this file and NEVER leave this device
except as OAuth tokens sent to Google/Meta/TikTok/X over HTTPS.
"""

import json
import os
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SECRETS = HERE / "secrets"
META_GRAPH = "https://graph.facebook.com/v21.0"


def load_json(name):
    p = SECRETS / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def save_json(name, data):
    SECRETS.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(SECRETS, 0o700)
    except OSError:
        pass
    p = SECRETS / name
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def http(method, url, data=None, headers=None, form=False, params=None):
    """curl-backed HTTP (stdlib urllib hangs on some devices).

    Returns (status, headers, body). Raises RuntimeError on HTTP >= 400 except 308.
    """
    import subprocess, tempfile

    h = dict(headers or {})
    body = None

    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            h.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif isinstance(data, (str, bytes)):
            body = data.encode() if isinstance(data, str) else data
        else:
            body = json.dumps(data).encode()
            h.setdefault("Content-Type", "application/json")

    with tempfile.TemporaryDirectory() as td:
        bf = os.path.join(td, "body")
        hf = os.path.join(td, "hdrs")
        cmd = ["curl", "-s", "--max-time", "180", "-X", method, "-D", hf, "-o", bf, "-w", "%{http_code}"]
        for k, v in h.items():
            cmd += ["-H", f"{k}: {v}"]
        if body is not None:
            df = os.path.join(td, "data")
            open(df, "wb").write(body)
            cmd += ["--data-binary", f"@{df}"]
        cmd.append(url)
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            raise RuntimeError(f"curl failed {out.returncode}: {out.stderr[:400]}")
        status = int(out.stdout.strip()[-3:])
        hdrs = {}
        if os.path.exists(hf):
            for line in open(hf, errors="ignore").read().splitlines():
                if ": " in line:
                    k, v = line.split(": ", 1)
                    hdrs[k] = v.strip()
        raw = open(bf, "rb").read() if os.path.exists(bf) else b""
        if status >= 400 and status != 308:
            raise RuntimeError(f"HTTP {status} {method} {url.split('?')[0]}: {raw.decode('utf-8', 'replace')[:800]}")
        return status, hdrs, raw


def google_client():
    raw = load_json("google_credentials.json")
    if not raw:
        raise RuntimeError("YouTube not set up: missing secrets/google_credentials.json")
    c = raw.get("installed") or raw.get("web") or raw
    return c["client_id"], c["client_secret"]


def google_access_token():
    tok = load_json("google_token.json")
    if not tok:
        raise RuntimeError("YouTube not connected: run auth flow")
    if tok.get("expires_at", 0) - time.time() > 120 and tok.get("access_token"):
        return tok["access_token"]
    cid, secret = google_client()
    _, _, body = http("POST", "https://oauth2.googleapis.com/token", {
        "grant_type": "refresh_token",
        "refresh_token": tok["refresh_token"],
        "client_id": cid,
        "client_secret": secret,
    }, form=True)
    fresh = json.loads(body)
    tok["access_token"] = fresh["access_token"]
    tok["expires_at"] = time.time() + int(fresh.get("expires_in", 3600))
    save_json("google_token.json", tok)
    return tok["access_token"]


def meta_info():
    m = load_json("meta_token.json")
    if not m:
        raise RuntimeError("Instagram/Meta not connected: run auth flow")
    return m


def meta_app():
    raw = load_json("meta_app.json")
    if not raw:
        raise RuntimeError("Missing secrets/meta_app.json {app_id, app_secret}")
    return str(raw["app_id"]), str(raw["app_secret"])
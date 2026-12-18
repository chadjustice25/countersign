"""Read the harness's own OpenRouter key's figures from GET /api/v1/key (D68, D69).

The figures are the key's, never the account's prepaid balance: its cap (`limit`), what is
left of it (`limit_remaining`) and when that resets (`limit_reset`), its use (`usage`,
`usage_daily`), its expiry (`expires_at`) and whether it is a management key.

The key itself is read from the macOS Keychain (`security find-generic-password -w`, the entry
named in the registry's providers.<name>.key.keychain), held in memory for one request, and
never written, printed, logged, put in an exception message or in any child's argv. The
request goes straight to the registry's https URL: no proxy, and no redirect is followed (a
redirect would carry the Authorization header to wherever it points). Certificates are always
verified; when Python has no CA bundle of its own (a python.org install whose Install
Certificates step was never run), macOS's /etc/ssl/cert.pem is used instead. Every failure is
reduced to its kind or status code; the response body is never shown.

Test seams, used by selftest so that no control reads the real Keychain or the network:
HARNESS_KEYCHAIN_CMD (a program standing in for /usr/bin/security) and HARNESS_KEY_URL (the
URL to call instead; refused unless it is a loopback address).
"""
from __future__ import annotations

import json
import os
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, Optional

SECURITY = "/usr/bin/security"
NOT_FOUND = 44  # security(1): the specified item could not be found in the keychain
MAX_BODY = 64 * 1024
LOOPBACK = ("127.0.0.1", "localhost", "::1")
SYSTEM_CA = "/etc/ssl/cert.pem"  # macOS's bundle of its trusted roots


class Unavailable(Exception):
    """The key's figures could not be read; the message never holds the key or the body."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None  # urllib then raises HTTPError with the 3xx code


def tls_context() -> ssl.SSLContext:
    """Python's default verifying context, given macOS's roots when Python has none of its own."""
    ctx = ssl.create_default_context()
    paths = ssl.get_default_verify_paths()
    if not (paths.cafile or paths.capath) and os.path.isfile(SYSTEM_CA):
        ctx.load_verify_locations(cafile=SYSTEM_CA)
    return ctx


def keychain_key(service: str, account: str) -> str:
    cmd = os.environ.get("HARNESS_KEYCHAIN_CMD") or SECURITY
    try:
        p = subprocess.run([cmd, "find-generic-password", "-s", service, "-a", account, "-w"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"could not run {cmd} to read the Keychain ({type(exc).__name__})")
    entry = f"Keychain entry service {service}, account {account}"
    if p.returncode == NOT_FOUND:
        raise Unavailable(f"no {entry}; the person adds it with `security add-generic-password -s {service} "
                          f"-a {account} -w` and types the key at the prompt (D68 (3))")
    if p.returncode != 0:
        raise Unavailable(f"reading the {entry} failed: security exited {p.returncode}")
    key = p.stdout.decode("utf-8", "replace").strip()
    if not key or any(c.isspace() or not c.isprintable() for c in key):
        raise Unavailable(f"the {entry} does not hold a single-line key")
    return key


def target(url: str) -> str:
    """The registry's URL, or HARNESS_KEY_URL when it is a loopback address (tests only)."""
    seam = os.environ.get("HARNESS_KEY_URL")
    if not seam:
        return url
    parts = urllib.parse.urlsplit(seam)
    if parts.scheme not in ("http", "https") or parts.hostname not in LOOPBACK:
        raise Unavailable("HARNESS_KEY_URL is a test seam and must be a loopback address; the key is sent "
                          "only to the registry's URL")
    return seam


def fetch(provider: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """One `keys` item for a usage_reading record (source api_response)."""
    url = target(cfg["url"])
    chain = cfg["keychain"]
    key = keychain_key(chain["service"], chain["account"])
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                                               "User-Agent": "harness"})
    del key
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                         urllib.request.HTTPSHandler(context=tls_context()))
    where = f"GET {urllib.parse.urlsplit(url).path or '/'}"
    try:
        with opener.open(req, timeout=cfg["timeout_s"]) as resp:
            raw = resp.read(MAX_BODY + 1)
    except urllib.error.HTTPError as exc:
        exc.close()
        hint = {401: ": the key is wrong, revoked or expired; make a new one (D68)",
                402: ": the account is out of credit", 429: ": rate limited; try later"}.get(exc.code, "")
        raise Unavailable(f"{provider} answered {exc.code} to {where}{hint}")
    except urllib.error.URLError as exc:
        raise Unavailable(f"could not reach {provider} ({type(exc.reason).__name__})")
    except (OSError, ValueError) as exc:
        raise Unavailable(f"could not reach {provider} ({type(exc).__name__})")
    finally:
        req.remove_header("Authorization")
    if len(raw) > MAX_BODY:
        raise Unavailable(f"{provider}'s answer to {where} is over {MAX_BODY // 1024} KB; not read")
    try:
        body = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise Unavailable(f"{provider}'s answer to {where} is not JSON")
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        raise Unavailable(f"{provider}'s answer to {where} has no 'data' object, as documented")
    return item(provider, data, where)


def item(provider: str, data: Dict[str, Any], where: str) -> Dict[str, Any]:
    def number(name: str) -> Optional[float]:
        val = data.get(name)
        if val is None or (isinstance(val, (int, float)) and not isinstance(val, bool)):
            return val
        raise Unavailable(f"{provider}'s answer to {where}: {name} is not a number or null")

    if not isinstance(data.get("is_management_key"), bool):
        raise Unavailable(f"{provider}'s answer to {where} has no is_management_key flag; a key of unknown "
                          "kind is not read (D68 (2))")
    reset = data.get("limit_reset")
    if reset is not None and not isinstance(reset, str):
        raise Unavailable(f"{provider}'s answer to {where}: limit_reset is not text or null")
    return {"provider": provider, "source": "api_response", "limit_usd": number("limit"),
            "limit_remaining_usd": number("limit_remaining"), "limit_reset": reset or None,
            "usage_usd": number("usage"), "usage_daily_usd": number("usage_daily"),
            "expires_at": expiry(data.get("expires_at"), provider, where),
            "is_management_key": data["is_management_key"]}


def expiry(val: Any, provider: str, where: str) -> Optional[str]:
    if val is None:
        return None
    try:
        t = datetime.fromisoformat(val) if isinstance(val, str) else None
    except ValueError:
        t = None
    if t is None or t.tzinfo is None:
        raise Unavailable(f"{provider}'s answer to {where}: expires_at is not an ISO time with a zone")
    return t.isoformat(timespec="seconds")

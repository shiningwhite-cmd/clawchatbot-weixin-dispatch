#!/usr/bin/env python3
"""ClawBot Weixin dispatcher (Hermes-free, environment-driven).

Supports:
- QR login to obtain token/account_id
- verify token/account/target reachability
- send text message to target user
- save/load local state files (optional)

No Hermes runtime import is required.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import struct
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

import requests


DEFAULT_BASE_URL = "https://ilinkai.weixin.qq.com"
DEFAULT_SEND_PATH = "/ilink/bot/sendmessage"
DEFAULT_SEND_FALLBACK_PATH = "/v2/ilink/bot/sendmessage"
DEFAULT_GETCONFIG_PATH = "/ilink/bot/getconfig"
DEFAULT_QR_PATH = "/ilink/bot/get_bot_qrcode"
DEFAULT_QR_STATUS_PATH = "/ilink/bot/get_qrcode_status"


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name, "")
    if not raw:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = _env(name, "")
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _state_dir() -> Path:
    default_path = str(Path.home() / ".clawchatbot-weixin")
    return Path(_env("CLAWBOT_WEIXIN_STATE_DIR", default_path)).expanduser().resolve()


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, payload: Any) -> None:
    _ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _random_wechat_uin() -> str:
    value = struct.unpack(">I", secrets.token_bytes(4))[0]
    return base64.b64encode(str(value).encode("utf-8")).decode("ascii")


def _now_utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _base_info() -> Dict[str, Any]:
    channel_version = _env("CLAWBOT_WEIXIN_CHANNEL_VERSION", "2.2.0")
    return {"channel_version": channel_version}


def _headers(token: Optional[str], body_text: str) -> Dict[str, str]:
    app_id = _env("CLAWBOT_WEIXIN_APP_ID", "bot")
    app_client_version = _env("CLAWBOT_WEIXIN_APP_CLIENT_VERSION", str((2 << 16) | (2 << 8) | 0))
    auth_type = _env("CLAWBOT_WEIXIN_AUTHORIZATION_TYPE", "ilink_bot_token")
    out = {
        "Content-Type": "application/json",
        "AuthorizationType": auth_type,
        "Content-Length": str(len(body_text.encode("utf-8"))),
        "X-WECHAT-UIN": _random_wechat_uin(),
        "iLink-App-Id": app_id,
        "iLink-App-ClientVersion": app_client_version,
    }
    if token:
        out["Authorization"] = f"Bearer {token}"
    return out


def _normalize_base_url(url: str) -> str:
    return (url or DEFAULT_BASE_URL).strip().rstrip("/")


def _normalize_path(path: str, default: str) -> str:
    v = (path or default).strip()
    if not v.startswith("/"):
        v = "/" + v
    return v


def _build_url(base_url: str, path: str) -> str:
    return _normalize_base_url(base_url) + _normalize_path(path, "/")


def _http_post_json(base_url: str, path: str, token: Optional[str], payload: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    body = {**payload, "base_info": _base_info()}
    body_text = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    headers = _headers(token, body_text)
    url = _build_url(base_url, path)
    try:
        resp = requests.post(url, headers=headers, data=body_text.encode("utf-8"), timeout=timeout)
        raw_text = resp.text
        try:
            data = resp.json()
        except Exception:
            data = {"raw": raw_text}
        return {"url": url, "status_code": resp.status_code, "response": data}
    except requests.RequestException as exc:
        return {
            "url": url,
            "status_code": 0,
            "response": {
                "error": "request_exception",
                "exception_type": exc.__class__.__name__,
                "message": str(exc),
            },
        }


def _http_get_json(base_url: str, path_with_query: str, timeout: int) -> Dict[str, Any]:
    url = _build_url(base_url, path_with_query)
    headers = {
        "iLink-App-Id": _env("CLAWBOT_WEIXIN_APP_ID", "bot"),
        "iLink-App-ClientVersion": _env("CLAWBOT_WEIXIN_APP_CLIENT_VERSION", str((2 << 16) | (2 << 8) | 0)),
    }
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        raw_text = resp.text
        try:
            data = resp.json()
        except Exception:
            data = {"raw": raw_text}
        return {"url": url, "status_code": resp.status_code, "response": data}
    except requests.RequestException as exc:
        return {
            "url": url,
            "status_code": 0,
            "response": {
                "error": "request_exception",
                "exception_type": exc.__class__.__name__,
                "message": str(exc),
            },
        }


def _account_file(account_id: str) -> Path:
    return _state_dir() / "accounts" / f"{account_id}.json"


def _context_file(account_id: str) -> Path:
    return _state_dir() / "accounts" / f"{account_id}.context-tokens.json"


def _load_latest_account() -> Dict[str, Any]:
    accounts_dir = _state_dir() / "accounts"
    if not accounts_dir.exists():
        return {}
    candidates = sorted(
        [
            p for p in accounts_dir.glob("*.json")
            if not p.name.endswith(".context-tokens.json")
        ],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        return {}
    data = _read_json(candidates[0], {})
    if isinstance(data, dict):
        data["_file"] = str(candidates[0])
        return data
    return {}


def _resolve_runtime_credentials(args: argparse.Namespace) -> Dict[str, str]:
    disable_local_state_fallback = _env_bool("CLAWBOT_WEIXIN_DISABLE_LOCAL_STATE_FALLBACK", False)
    latest = {} if disable_local_state_fallback else _load_latest_account()

    token = (args.token or _env("CLAWBOT_WEIXIN_TOKEN") or _env("WEIXIN_TOKEN") or str(latest.get("token", ""))).strip()
    account_id = (
        args.account_id
        or _env("CLAWBOT_WEIXIN_ACCOUNT_ID")
        or _env("WEIXIN_ACCOUNT_ID")
        or (token.split(":", 1)[0].strip() if ":" in token else "")
        or str(latest.get("account_id", ""))
    ).strip()

    base_url = (
        args.base_url
        or _env("CLAWBOT_WEIXIN_BASE_URL")
        or _env("WEIXIN_BASE_URL")
        or str(latest.get("base_url", ""))
        or DEFAULT_BASE_URL
    ).strip()

    to_user_id = (
        args.to_user
        or _env("CLAWBOT_WEIXIN_TO_USER_ID")
        or _env("WEIXIN_TO_USER")
        or str(latest.get("user_id", ""))
    ).strip()

    context_token = (
        args.context_token
        if args.context_token is not None
        else _env("CLAWBOT_WEIXIN_CONTEXT_TOKEN")
    )
    if (
        context_token == ""
        and args.context_token is None
        and not disable_local_state_fallback
        and account_id
        and to_user_id
    ):
        ctx = _read_json(_context_file(account_id), {})
        if isinstance(ctx, dict):
            context_token = str(ctx.get(to_user_id, "")).strip()

    return {
        "token": token,
        "account_id": account_id,
        "base_url": _normalize_base_url(base_url),
        "to_user_id": to_user_id,
        "context_token": context_token or "",
        "latest_account_file": str(latest.get("_file", "")),
        "disable_local_state_fallback": str(disable_local_state_fallback).lower(),
    }


def _save_account(account_id: str, token: str, base_url: str, user_id: str) -> None:
    payload = {
        "account_id": account_id,
        "token": token,
        "base_url": _normalize_base_url(base_url),
        "user_id": user_id,
        "saved_at": _now_utc(),
    }
    _write_json(_account_file(account_id), payload)


def _upsert_context_token(account_id: str, user_id: str, context_token: str) -> None:
    if not account_id or not user_id or not context_token:
        return
    p = _context_file(account_id)
    data = _read_json(p, {})
    if not isinstance(data, dict):
        data = {}
    data[user_id] = context_token
    _write_json(p, data)


def cmd_preflight(args: argparse.Namespace) -> int:
    creds = _resolve_runtime_credentials(args)
    report = {
        "ready": bool(creds["token"] and creds["base_url"]),
        "hermes_dependency": False,
        "state_dir": str(_state_dir()),
        "base_url": creds["base_url"],
        "send_path": _normalize_path(args.send_path or _env("CLAWBOT_WEIXIN_SEND_PATH"), DEFAULT_SEND_PATH),
        "send_fallback_path": _normalize_path(args.send_fallback_path or _env("CLAWBOT_WEIXIN_SEND_FALLBACK_PATH"), DEFAULT_SEND_FALLBACK_PATH),
        "has_token": bool(creds["token"]),
        "account_id": creds["account_id"],
        "to_user_id": creds["to_user_id"],
        "has_context_token": bool(creds["context_token"]),
        "disable_local_state_fallback": creds["disable_local_state_fallback"] == "true",
        "discovered_account_file": creds["latest_account_file"],
        "notes": [
            "Hermes runtime is not required.",
            "A valid ClawBot/iLink token and reachable target user are required.",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready"] else 2


def _resolve_timeout(cli_timeout: int) -> int:
    if cli_timeout and cli_timeout > 0:
        return cli_timeout
    return _env_int("CLAWBOT_WEIXIN_REQUEST_TIMEOUT", 15)


def cmd_login(args: argparse.Namespace) -> int:
    base_url = _normalize_base_url(args.base_url or _env("CLAWBOT_WEIXIN_BASE_URL") or DEFAULT_BASE_URL)
    qr_path = _normalize_path(args.qr_path or _env("CLAWBOT_WEIXIN_QR_PATH"), DEFAULT_QR_PATH)
    qr_status_path = _normalize_path(args.qr_status_path or _env("CLAWBOT_WEIXIN_QR_STATUS_PATH"), DEFAULT_QR_STATUS_PATH)
    bot_type = str(args.bot_type or _env("CLAWBOT_WEIXIN_QR_BOT_TYPE", "3"))
    timeout_seconds = int(args.timeout_seconds or _env_int("CLAWBOT_WEIXIN_QR_TIMEOUT_SECONDS", 480))
    timeout = _resolve_timeout(args.timeout)

    qr_query = f"{qr_path}?bot_type={quote(bot_type, safe='')}"
    qr_resp = _http_get_json(base_url, qr_query, timeout=timeout)
    data = qr_resp.get("response", {})

    if qr_resp["status_code"] != 200 or not isinstance(data, dict):
        print(json.dumps({"ok": False, "stage": "get_qr", "request": qr_resp}, ensure_ascii=False, indent=2))
        return 2

    qrcode = str(data.get("qrcode") or "").strip()
    qrcode_url = str(data.get("qrcode_img_content") or "").strip()
    if not qrcode:
        print(json.dumps({"ok": False, "stage": "get_qr", "error": "missing qrcode", "request": qr_resp}, ensure_ascii=False, indent=2))
        return 2

    print(json.dumps({
        "ok": True,
        "stage": "scan",
        "qrcode": qrcode,
        "qrcode_url": qrcode_url,
        "expires_in_seconds": timeout_seconds,
        "hint": "请使用微信扫码并确认登录。",
    }, ensure_ascii=False, indent=2))

    deadline = time.time() + timeout_seconds
    current_base_url = base_url
    transient_errors = 0

    while time.time() < deadline:
        status_query = f"{qr_status_path}?qrcode={quote(qrcode, safe='')}"
        st = _http_get_json(current_base_url, status_query, timeout=timeout)
        sdata = st.get("response", {})
        if st.get("status_code", 0) == 0:
            transient_errors += 1
            if transient_errors == 1 or transient_errors % 10 == 0:
                print(json.dumps({
                    "ok": False,
                    "stage": "polling",
                    "transient_error_count": transient_errors,
                    "hint": "network timeout/temporary error during QR polling, retrying",
                    "last_error": sdata,
                }, ensure_ascii=False, indent=2))
            time.sleep(args.poll_interval)
            continue
        status = str(sdata.get("status") or "wait") if isinstance(sdata, dict) else "unknown"

        if status == "confirmed":
            account_id = str(sdata.get("ilink_bot_id") or "").strip()
            token = str(sdata.get("bot_token") or "").strip()
            new_base_url = _normalize_base_url(str(sdata.get("baseurl") or current_base_url))
            user_id = str(sdata.get("ilink_user_id") or "").strip()

            if not account_id or not token:
                print(json.dumps({"ok": False, "stage": "confirmed", "error": "missing account_id/token", "response": sdata}, ensure_ascii=False, indent=2))
                return 2

            if not args.no_save:
                _save_account(account_id, token, new_base_url, user_id)

            export_lines = [
                f"export CLAWBOT_WEIXIN_ACCOUNT_ID='{account_id}'",
                f"export CLAWBOT_WEIXIN_TOKEN='{token}'",
                f"export CLAWBOT_WEIXIN_BASE_URL='{new_base_url}'",
            ]
            if user_id:
                export_lines.append(f"export CLAWBOT_WEIXIN_TO_USER_ID='{user_id}'")

            print(json.dumps({
                "ok": True,
                "stage": "confirmed",
                "account_id": account_id,
                "user_id": user_id,
                "base_url": new_base_url,
                "saved": not args.no_save,
                "state_dir": str(_state_dir()),
                "export_env": export_lines,
            }, ensure_ascii=False, indent=2))
            return 0

        if status == "scaned_but_redirect":
            redirect_host = str(sdata.get("redirect_host") or "").strip()
            if redirect_host:
                current_base_url = f"https://{redirect_host}"

        if status == "expired":
            print(json.dumps({"ok": False, "stage": "expired", "response": sdata}, ensure_ascii=False, indent=2))
            return 2

        time.sleep(args.poll_interval)

    print(json.dumps({"ok": False, "stage": "timeout", "timeout_seconds": timeout_seconds}, ensure_ascii=False, indent=2))
    return 2


def cmd_verify(args: argparse.Namespace) -> int:
    creds = _resolve_runtime_credentials(args)
    if not creds["token"]:
        print(json.dumps({"ok": False, "error": "missing token"}, ensure_ascii=False, indent=2))
        return 2
    if not creds["to_user_id"]:
        print(json.dumps({"ok": False, "error": "missing to_user_id"}, ensure_ascii=False, indent=2))
        return 2

    path = _normalize_path(args.getconfig_path or _env("CLAWBOT_WEIXIN_GETCONFIG_PATH"), DEFAULT_GETCONFIG_PATH)
    payload = {"ilink_user_id": creds["to_user_id"]}
    if creds["context_token"]:
        payload["context_token"] = creds["context_token"]

    timeout = _resolve_timeout(args.timeout)
    result = _http_post_json(creds["base_url"], path, creds["token"], payload, timeout=timeout)
    data = result.get("response", {})
    ok = bool(result["status_code"] == 200 and isinstance(data, dict) and data.get("ret") == 0)

    if ok and isinstance(data, dict):
        # Persist context token if API returns refreshed token.
        maybe_ctx = str(data.get("context_token") or "").strip()
        if maybe_ctx:
            _upsert_context_token(creds["account_id"], creds["to_user_id"], maybe_ctx)

    out = {
        "ok": ok,
        "request": result,
        "account_id": creds["account_id"],
        "to_user_id": creds["to_user_id"],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if ok else 2


def _send_once(creds: Dict[str, str], path: str, message: str, client_id: str, timeout: int) -> Dict[str, Any]:
    from_user_id = _env("CLAWBOT_WEIXIN_FROM_USER_ID", "")
    message_type = _env_int("CLAWBOT_WEIXIN_MESSAGE_TYPE", 2)
    message_state = _env_int("CLAWBOT_WEIXIN_MESSAGE_STATE", 4)
    msg: Dict[str, Any] = {
        "from_user_id": from_user_id,
        "to_user_id": creds["to_user_id"],
        "client_id": client_id,
        "message_type": message_type,
        "message_state": message_state,
        "item_list": [{"type": 1, "text_item": {"text": message}}],
    }
    if creds["context_token"]:
        msg["context_token"] = creds["context_token"]

    payload = {"msg": msg}
    return _http_post_json(creds["base_url"], path, creds["token"], payload, timeout=timeout)


def cmd_send(args: argparse.Namespace) -> int:
    creds = _resolve_runtime_credentials(args)
    if not creds["token"]:
        print(json.dumps({"ok": False, "error": "missing token"}, ensure_ascii=False, indent=2))
        return 2
    if not creds["to_user_id"]:
        print(json.dumps({"ok": False, "error": "missing to_user_id"}, ensure_ascii=False, indent=2))
        return 2

    if args.message:
        message = args.message
    elif args.message_file:
        p = Path(args.message_file).expanduser().resolve()
        if not p.exists():
            print(json.dumps({"ok": False, "error": f"message file not found: {p}"}, ensure_ascii=False, indent=2))
            return 2
        message = p.read_text(encoding="utf-8").strip()
    else:
        print(json.dumps({"ok": False, "error": "missing message (--message or --message-file)"}, ensure_ascii=False, indent=2))
        return 2

    send_path = _normalize_path(args.send_path or _env("CLAWBOT_WEIXIN_SEND_PATH"), DEFAULT_SEND_PATH)
    fallback_path = _normalize_path(args.send_fallback_path or _env("CLAWBOT_WEIXIN_SEND_FALLBACK_PATH"), DEFAULT_SEND_FALLBACK_PATH)
    timeout = _resolve_timeout(args.timeout)

    attempts = []
    client_id_prefix = _env("CLAWBOT_WEIXIN_CLIENT_ID_PREFIX", "claw-direct")
    client_id = args.client_id or f"{client_id_prefix}-{uuid.uuid4().hex[:16]}"

    first = _send_once(creds, send_path, message, client_id, timeout=timeout)
    attempts.append(first)

    final = first
    if first["status_code"] == 404 and fallback_path and fallback_path != send_path:
        second = _send_once(creds, fallback_path, message, client_id, timeout=timeout)
        attempts.append(second)
        final = second

    data = final.get("response", {})
    ret = data.get("ret") if isinstance(data, dict) else None
    errcode = data.get("errcode") if isinstance(data, dict) else None

    ok = bool(final["status_code"] == 200 and ((ret == 0) or (errcode == 0)))
    out = {
        "ok": ok,
        "url": final["url"],
        "status_code": final["status_code"],
        "account_id": creds["account_id"],
        "to_user_id": creds["to_user_id"],
        "client_id": client_id,
        "response": data,
        "attempts": attempts,
    }

    if not ok and isinstance(data, dict):
        if errcode == -14 or ret == -14:
            out["hint"] = "session timeout: refresh session by QR login or receive a fresh inbound message first"
        elif errcode == -2 or ret == -2:
            out["hint"] = "iLink returned -2: token/session/account state may be invalid; refresh credentials via login"

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if ok else 2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ClawBot Weixin direct dispatcher (Hermes-free)")
    sub = parser.add_subparsers(dest="command", required=True)

    pre = sub.add_parser("preflight", help="Check environment readiness")
    pre.add_argument("--token")
    pre.add_argument("--account-id")
    pre.add_argument("--to-user")
    pre.add_argument("--context-token")
    pre.add_argument("--base-url")
    pre.add_argument("--send-path")
    pre.add_argument("--send-fallback-path")

    login = sub.add_parser("login", help="QR login and optional credential save")
    login.add_argument("--base-url")
    login.add_argument("--qr-path")
    login.add_argument("--qr-status-path")
    login.add_argument("--bot-type")
    login.add_argument("--timeout-seconds", type=int, default=0)
    login.add_argument("--poll-interval", type=float, default=1.0)
    login.add_argument("--timeout", type=int, default=0)
    login.add_argument("--no-save", action="store_true")

    verify = sub.add_parser("verify", help="Verify token/account/target by calling getconfig")
    verify.add_argument("--token")
    verify.add_argument("--account-id")
    verify.add_argument("--to-user")
    verify.add_argument("--context-token")
    verify.add_argument("--base-url")
    verify.add_argument("--getconfig-path")
    verify.add_argument("--timeout", type=int, default=0)

    send = sub.add_parser("send", help="Send text message")
    send.add_argument("--token")
    send.add_argument("--account-id")
    send.add_argument("--to-user")
    send.add_argument("--context-token")
    send.add_argument("--base-url")
    send.add_argument("--send-path")
    send.add_argument("--send-fallback-path")
    send.add_argument("--client-id")
    send.add_argument("--message")
    send.add_argument("--message-file")
    send.add_argument("--timeout", type=int, default=0)

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "preflight":
        return cmd_preflight(args)
    if args.command == "login":
        return cmd_login(args)
    if args.command == "verify":
        return cmd_verify(args)
    if args.command == "send":
        return cmd_send(args)
    print(json.dumps({"ok": False, "error": f"unsupported command: {args.command}"}, ensure_ascii=False, indent=2))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

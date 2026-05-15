# clawchatbot-weixin-dispatch

Hermes-free Weixin dispatch skill based on ClawBot/iLink HTTP API.

## What It Does

- QR login to obtain `account_id` and `token`
- Verify token + target user reachability
- Send prepared text content to a Weixin target user
- Run in new environments via environment variables (no Hermes runtime required)

## Repo Layout

- `scripts/claw_weixin_dispatch.py`: CLI script (`preflight`, `login`, `verify`, `send`)
- `references/env-template.sh`: env var template
- `SKILL.md`: skill usage guidance for Codex

## Requirements

- Python 3.9+
- `requests` package
- Network access to `https://ilinkai.weixin.qq.com`

Install dependency:

```bash
python3 -m pip install requests
```

## Quick Start

1. Preflight check:

```bash
python3 scripts/claw_weixin_dispatch.py preflight
```

2. QR login (for fresh token):

```bash
python3 scripts/claw_weixin_dispatch.py login
```

3. Export returned credentials:

```bash
export CLAWBOT_WEIXIN_ACCOUNT_ID='...'
export CLAWBOT_WEIXIN_TOKEN='...'
export CLAWBOT_WEIXIN_BASE_URL='https://ilinkai.weixin.qq.com'
export CLAWBOT_WEIXIN_TO_USER_ID='...'
```

4. Verify:

```bash
python3 scripts/claw_weixin_dispatch.py verify
```

5. Send:

```bash
python3 scripts/claw_weixin_dispatch.py send --message "测试消息"
```

## Required Environment Variables

- `CLAWBOT_WEIXIN_TOKEN`
- `CLAWBOT_WEIXIN_ACCOUNT_ID`
- `CLAWBOT_WEIXIN_TO_USER_ID`

## Recommended for New Environments

- `CLAWBOT_WEIXIN_DISABLE_LOCAL_STATE_FALLBACK=1`
- `CLAWBOT_WEIXIN_BASE_URL=https://ilinkai.weixin.qq.com`

## Optional Environment Variables

- `CLAWBOT_WEIXIN_CONTEXT_TOKEN`
- `CLAWBOT_WEIXIN_SEND_PATH` (default `/ilink/bot/sendmessage`)
- `CLAWBOT_WEIXIN_SEND_FALLBACK_PATH` (default `/v2/ilink/bot/sendmessage`)
- `CLAWBOT_WEIXIN_GETCONFIG_PATH` (default `/ilink/bot/getconfig`)
- `CLAWBOT_WEIXIN_QR_PATH` (default `/ilink/bot/get_bot_qrcode`)
- `CLAWBOT_WEIXIN_QR_STATUS_PATH` (default `/ilink/bot/get_qrcode_status`)
- `CLAWBOT_WEIXIN_CHANNEL_VERSION` (default `2.2.0`)
- `CLAWBOT_WEIXIN_APP_ID` (default `bot`)
- `CLAWBOT_WEIXIN_APP_CLIENT_VERSION` (default `131584`)
- `CLAWBOT_WEIXIN_AUTHORIZATION_TYPE` (default `ilink_bot_token`)
- `CLAWBOT_WEIXIN_QR_BOT_TYPE` (default `3`)
- `CLAWBOT_WEIXIN_QR_TIMEOUT_SECONDS` (default `480`)
- `CLAWBOT_WEIXIN_REQUEST_TIMEOUT` (default `15`)
- `CLAWBOT_WEIXIN_FROM_USER_ID` (default empty)
- `CLAWBOT_WEIXIN_MESSAGE_TYPE` (default `2`)
- `CLAWBOT_WEIXIN_MESSAGE_STATE` (default `4`)
- `CLAWBOT_WEIXIN_CLIENT_ID_PREFIX` (default `claw-direct`)
- `CLAWBOT_WEIXIN_STATE_DIR` (default `~/.clawchatbot-weixin`)

## Common Failures

- HTTP `404`: endpoint path mismatch, script will auto-try fallback path.
- `errcode=-14` / `ret=-14`: session timeout, re-run `login`.
- `errcode=-2` / `ret=-2`: token/session/account invalid, refresh credentials.

## Local Self-Test

```bash
python3 scripts/claw_weixin_dispatch.py --help
CLAWBOT_WEIXIN_DISABLE_LOCAL_STATE_FALLBACK=1 python3 scripts/claw_weixin_dispatch.py preflight
python3 scripts/claw_weixin_dispatch.py verify
python3 scripts/claw_weixin_dispatch.py send --message "test"
```

If `verify` or `send` reports missing token/target user, set required env vars first.

# API Notes (ClawBot / iLink)

Current implementation is Hermes-free and environment-variable driven.

- Base URL: `https://ilinkai.weixin.qq.com`
- Send Path: `/ilink/bot/sendmessage` (fallback `/v2/ilink/bot/sendmessage`)
- Verify Path: `/ilink/bot/getconfig`
- Login Paths:
  - `/ilink/bot/get_bot_qrcode`
  - `/ilink/bot/get_qrcode_status`
- Auth header: `Authorization: Bearer <token>`
- Body skeleton:

```json
{
  "msg": {
    "from_user_id": "",
    "to_user_id": "<target>",
    "client_id": "<unique-id>",
    "message_type": 2,
    "message_state": 4,
    "item_list": [
      {"type": 1, "text_item": {"text": "..."}}
    ],
    "context_token": "<optional>"
  }
}
```

If your ClawBot deployment uses different endpoint conventions, override:

- `CLAWBOT_WEIXIN_BASE_URL`
- `CLAWBOT_WEIXIN_SEND_PATH`
- `CLAWBOT_WEIXIN_SEND_FALLBACK_PATH`
- `CLAWBOT_WEIXIN_GETCONFIG_PATH`
- `CLAWBOT_WEIXIN_QR_PATH`
- `CLAWBOT_WEIXIN_QR_STATUS_PATH`

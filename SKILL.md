---
name: clawchatbot-weixin-dispatch
description: 基于 ClawBot/iLink 官方接口的无 Hermes 微信发送 skill。支持二维码登录、凭据验证、文本发送，完全环境变量驱动，适配新 agent/新环境部署。
---

# ClawBot Weixin Dispatch

该 skill 直接调用 Weixin ClawBot（iLink）HTTP 接口，不依赖 Hermes 运行时。适用于：

- 新环境没有安装 Hermes
- 需要标准化环境变量接入
- 需要二维码登录 + token 刷新 + 发送闭环

## 能力

1. `preflight`：检查当前环境变量/状态目录是否可发送
2. `login`：二维码登录，拿到 `account_id/token/base_url`
3. `verify`：调用 `getconfig` 验证 token + 目标用户是否可用
4. `send`：发送文本消息（含路径回退）

## 必要环境变量（生产推荐）

- `CLAWBOT_WEIXIN_TOKEN`：发送凭据（Bearer token）
- `CLAWBOT_WEIXIN_ACCOUNT_ID`：账号 ID（通常 token 前缀）
- `CLAWBOT_WEIXIN_TO_USER_ID`：目标用户 ID（微信会话标识）

## 可选环境变量（接口/兼容控制）

- `CLAWBOT_WEIXIN_BASE_URL`：默认 `https://ilinkai.weixin.qq.com`
- `CLAWBOT_WEIXIN_SEND_PATH`：默认 `/ilink/bot/sendmessage`
- `CLAWBOT_WEIXIN_SEND_FALLBACK_PATH`：默认 `/v2/ilink/bot/sendmessage`
- `CLAWBOT_WEIXIN_GETCONFIG_PATH`：默认 `/ilink/bot/getconfig`
- `CLAWBOT_WEIXIN_QR_PATH`：默认 `/ilink/bot/get_bot_qrcode`
- `CLAWBOT_WEIXIN_QR_STATUS_PATH`：默认 `/ilink/bot/get_qrcode_status`
- `CLAWBOT_WEIXIN_CONTEXT_TOKEN`：可选会话 token
- `CLAWBOT_WEIXIN_STATE_DIR`：本地状态目录（默认 `~/.clawchatbot-weixin`）
- `CLAWBOT_WEIXIN_CHANNEL_VERSION`：默认 `2.2.0`
- `CLAWBOT_WEIXIN_APP_ID`：默认 `bot`
- `CLAWBOT_WEIXIN_APP_CLIENT_VERSION`：默认 `131584`
- `CLAWBOT_WEIXIN_QR_BOT_TYPE`：默认 `3`
- `CLAWBOT_WEIXIN_QR_TIMEOUT_SECONDS`：默认 `480`
- `CLAWBOT_WEIXIN_AUTHORIZATION_TYPE`：默认 `ilink_bot_token`
- `CLAWBOT_WEIXIN_REQUEST_TIMEOUT`：默认 `15` 秒（HTTP 请求超时）
- `CLAWBOT_WEIXIN_DISABLE_LOCAL_STATE_FALLBACK`：`1` 时禁用读取本地状态回退（推荐新环境开启）
- `CLAWBOT_WEIXIN_FROM_USER_ID`：可选消息字段
- `CLAWBOT_WEIXIN_MESSAGE_TYPE`：默认 `2`
- `CLAWBOT_WEIXIN_MESSAGE_STATE`：默认 `4`
- `CLAWBOT_WEIXIN_CLIENT_ID_PREFIX`：默认 `claw-direct`

## 命令示例

### 1) 预检

```bash
python3 scripts/claw_weixin_dispatch.py preflight
```

### 2) 二维码登录（拿新 token）

```bash
python3 scripts/claw_weixin_dispatch.py login
```

### 3) 验证 token + 目标

```bash
python3 scripts/claw_weixin_dispatch.py verify
```

### 4) 发送（环境变量驱动）

```bash
python3 scripts/claw_weixin_dispatch.py send --message "测试消息"
```

### 5) 发送（显式参数）

```bash
python3 scripts/claw_weixin_dispatch.py send \
  --token "<TOKEN>" \
  --account-id "<ACCOUNT_ID>" \
  --to-user "<TO_USER_ID>" \
  --message "最终整理内容"
```

## 新环境接入建议

1. 先跑 `login`，获取并导出 `export_env`
2. 将关键变量写入目标环境 secret 管理器
3. 启动前跑 `preflight`
4. 定时跑 `verify` 做健康检查
5. 新环境建议设置 `CLAWBOT_WEIXIN_DISABLE_LOCAL_STATE_FALLBACK=1`，避免混入宿主机历史账号缓存

## 失败语义

- `errcode=-14` 或 `ret=-14`：会话超时，需刷新会话/token
- `errcode=-2` 或 `ret=-2`：token/会话/账号状态异常，建议重新 `login`
- HTTP 404：路径不匹配，脚本会自动回退 path

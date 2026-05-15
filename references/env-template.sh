# ClawBot Weixin Dispatch Environment Template

# Required (for send/verify without re-login)
export CLAWBOT_WEIXIN_TOKEN="<token>"
export CLAWBOT_WEIXIN_ACCOUNT_ID="<account_id>"
export CLAWBOT_WEIXIN_TO_USER_ID="<target_user_id>"

# Optional endpoint config
export CLAWBOT_WEIXIN_BASE_URL="https://ilinkai.weixin.qq.com"
export CLAWBOT_WEIXIN_SEND_PATH="/ilink/bot/sendmessage"
export CLAWBOT_WEIXIN_SEND_FALLBACK_PATH="/v2/ilink/bot/sendmessage"
export CLAWBOT_WEIXIN_GETCONFIG_PATH="/ilink/bot/getconfig"
export CLAWBOT_WEIXIN_QR_PATH="/ilink/bot/get_bot_qrcode"
export CLAWBOT_WEIXIN_QR_STATUS_PATH="/ilink/bot/get_qrcode_status"

# Optional protocol fields
export CLAWBOT_WEIXIN_CHANNEL_VERSION="2.2.0"
export CLAWBOT_WEIXIN_APP_ID="bot"
export CLAWBOT_WEIXIN_APP_CLIENT_VERSION="131584"
export CLAWBOT_WEIXIN_AUTHORIZATION_TYPE="ilink_bot_token"
export CLAWBOT_WEIXIN_QR_BOT_TYPE="3"
export CLAWBOT_WEIXIN_QR_TIMEOUT_SECONDS="480"
export CLAWBOT_WEIXIN_REQUEST_TIMEOUT="15"

# Optional local state directory
export CLAWBOT_WEIXIN_STATE_DIR="$HOME/.clawchatbot-weixin"
export CLAWBOT_WEIXIN_DISABLE_LOCAL_STATE_FALLBACK="1"

# Optional explicit context token
# export CLAWBOT_WEIXIN_CONTEXT_TOKEN="<context_token>"

# Optional message controls
export CLAWBOT_WEIXIN_FROM_USER_ID=""
export CLAWBOT_WEIXIN_MESSAGE_TYPE="2"
export CLAWBOT_WEIXIN_MESSAGE_STATE="4"
export CLAWBOT_WEIXIN_CLIENT_ID_PREFIX="claw-direct"

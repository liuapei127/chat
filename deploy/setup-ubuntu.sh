#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/chat"
INVITE_CODE="${1:-}"
PORT="${CHAT_PORT:-8766}"

cd "$APP_DIR"

if [ ! -f .env ]; then
  cp .env.example .env
fi

# 复用同机 sanguo 项目的百炼 Key（如尚未配置 CHAT_API_KEY）
if ! grep -qE '^CHAT_API_KEY=.+' .env && [ -f /opt/sanguo/.env ]; then
  SANGUO_KEY="$(grep -E '^DASHSCOPE_API_KEY=' /opt/sanguo/.env | head -n1 | cut -d= -f2- || true)"
  if [ -n "$SANGUO_KEY" ]; then
    sed -i "s|^CHAT_API_KEY=.*|CHAT_API_KEY=${SANGUO_KEY}|" .env
    echo "已从 /opt/sanguo/.env 自动写入 CHAT_API_KEY"
  fi
fi

if [ -n "$INVITE_CODE" ]; then
  sed -i "s|^CHAT_INVITE_CODE=.*|CHAT_INVITE_CODE=${INVITE_CODE}|" .env
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r backend/requirements.txt

cd frontend
npm ci --no-audit --no-fund
npm run build
cd ..

SERVICE_FILE="/etc/systemd/system/qingliao-chat.service"
sudo tee "$SERVICE_FILE" >/dev/null <<EOF
[Unit]
Description=Qingliao AI Companion Chat
After=network.target

[Service]
Type=simple
User=$(whoami)
WorkingDirectory=$APP_DIR
EnvironmentFile=$APP_DIR/.env
ExecStart=$APP_DIR/.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port $PORT
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable qingliao-chat
sudo systemctl restart qingliao-chat
echo "青聊已启动，请确保腾讯云防火墙已放行 TCP $PORT 端口。"

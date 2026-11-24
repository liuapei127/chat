#!/usr/bin/env bash
set -euo pipefail

cd /opt/chat
git pull --ff-only
.venv/bin/pip install -r backend/requirements.txt
cd frontend
npm ci --no-audit --no-fund
npm run build
cd ..
sudo systemctl restart qingliao-chat
echo "青聊已更新并重启。"

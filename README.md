# 青聊 · 有话，慢慢说

独立的微信风 AI 角色陪伴聊天应用。代码、账号、角色、聊天记录和记忆都放在 `D:\Project course\chat`，不依赖 `sanguo/companion-app`。

日常使用请看 [青聊使用说明](docs/青聊使用说明.md)，也可以用浏览器打开 [网页版使用说明](docs/青聊使用说明.html)。

## 本地启动

需要 Python 3.11+、Node.js 22+。在 PowerShell 中执行：

```powershell
cd 'D:\Project course\chat'
.\start.ps1
```

首次启动会创建 `.venv`、安装依赖并构建前端，随后打开 <http://127.0.0.1:8766>。修改前端或依赖后，用 `./start.ps1 -Install` 重新安装并构建。

也可以使用已经安装好依赖的 Python 手动启动：

```powershell
python -m pip install -r backend/requirements.txt
cd frontend
npm.cmd ci
npm.cmd run build
cd ..
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8766
```

注册账号后，打开「我的 → 模型与我的身份」填写个人 API Key、模型名称和可选的 API 地址。Key 加密保存在服务端，浏览器不会收到保存后的原文。自定义 API 地址必须使用个人 Key，服务器 Key 不会转发到自定义地址。

若希望大家共用你的模型，将 `.env.example` 复制为 `.env`，设置 `CHAT_API_KEY`、`CHAT_BASE_URL` 和 `CHAT_MODEL`，然后重启后端。不要把 `.env` 提交到 Git。未配置模型时，应用会明确提示，不会返回伪造的聊天回复。

## 已实现

- 用户名、密码登录；可选邀请码注册；不同用户的数据隔离。
- 多个角色：头像、背景、性格、语言风格、开场白、边界、专属用户身份。
- 流式聊天、停止回复、分段气泡、历史分页、备份导出和删除确认。
- 全局「我的身份」，角色专属身份与角色卡跨设备保留。
- 长期记忆查看、添加、编辑和删除；默认每 6 轮批量提炼用户明确说出的事实。
- UTF-8 TXT / Markdown 设定文档上传，按角色隔离、切块并检索。
- 默认本地文本检索；可选 Milvus 语义检索；向量服务不可用时明确提示回退。
- 上下文轮数与总字数限制、每日消息限额、实际 Token 用量分项统计。
- 百炼联网搜索开关；其他兼容模型暂不开放这个开关。
- 手机列表 / 聊天分屏、软键盘可用空间、安全区域、桌面布局、PWA 清单与图标。

记忆模型和向量化也可能收费。个人 Key 模式下，自动记忆使用所选聊天模型；共用服务器 Key 时使用 `CHAT_MEMORY_MODEL`。未提供 usage 的模型响应、部分中断请求可能无法完整统计 Token，金额以服务商账单为准。

## 华为 Pura 70 Pro / 手机使用

同一 Wi-Fi 下使用 `./start.ps1 -Lan`，在手机浏览器中打开电脑的局域网 IP 加 `:8766`。如防火墙拦截，可按系统提示自行允许专用网络访问。

跨省访问需要部署到可访问的服务器并启用 HTTPS。手机浏览器可以直接聊天；「添加到桌面」是否提供安装和独立窗口模式，取决于具体系统和浏览器。PWA 的 Service Worker 需要 HTTPS（本机 localhost 例外）。没有制作 APK，也没有声称完成华为真机测试；桌面浏览器中的移动尺寸验证不能替代真机验证。

## 上云部署

本轮提供部署文件，未操作你的云平台。服务器上复制 `.env.example` 为 `.env` 后，配置模型 Key 和一个不易猜测的 `CHAT_INVITE_CODE`，使用域名 HTTPS 时设置 `CHAT_SECURE_COOKIE=true`。

```sh
docker compose up -d --build
```

容器端口只绑定服务器的 `127.0.0.1:8766`。用 `deploy/Caddyfile` 中的示例配置你的域名，Caddy 转发到该端口并申请证书。DNS 需先指向服务器。HTTPS 下的安全 Cookie 开关必须与实际访问协议一致。

默认没有第三方登录、邮件找回密码、支付或推送。首版面向小范围邀请使用，建议先配置邀请码再开放公网。

## 可选 Milvus

依赖文件已包含 Milvus 客户端，按上面的首次启动步骤安装即可。已有环境缺少该包时可单独安装：

```sh
python -m pip install 'pymilvus>=2.5,<3'
```

在 `.env` 设置 `CHAT_MILVUS_URI`、可选 `CHAT_MILVUS_TOKEN`，以及与 Embedding 服务匹配的 `CHAT_EMBEDDING_MODEL` / `CHAT_EMBEDDING_DIM`。设置后重启。容器访问宿主机 Milvus 时，不能使用容器自身的 `127.0.0.1`，需要改成可达的地址。

首次检索会按需向量化该角色的记忆和设定文档。SQLite 始终是唯一有效数据源，Milvus 命中结果会再次按当前用户与角色的现存记录过滤，已删除内容不会进入聊天上下文。当前以缓存方式使用向量库，废弃向量没有后台自动清理任务。

原生 Windows 推荐连接 Milvus Standalone / Zilliz。Milvus Lite 可在其支持的 Linux 环境单独配置，不是 Windows 首次启动的必需依赖。不开启 Milvus 时，不会调用 Embedding API。

## 数据与测试

`.data/chat.sqlite3` 保存业务数据，`.data/encryption.key` 用于解密个人 Key。备份时请一起保留，并保护服务器文件访问权限。加密不替代服务器权限管理。不要在多个独立进程间共享同一个 SQLite 数据目录；当前运行方式是单个 Uvicorn worker。

```powershell
python -m unittest discover -s tests -v
cd frontend
npm.cmd run build
```

集成测试使用临时数据库和测试用模型传输，覆盖账号隔离、权限校验、API Key 边界、流式保存、记忆、文档与每日额度，不使用真实 Key、不产生模型费用。真实模型与 Milvus 连接需要配置后再验证。

接口实现参考：[OpenAI Python SDK](https://github.com/openai/openai-python)、[Milvus 过滤检索](https://milvus.io/docs/filtered-search.md)。

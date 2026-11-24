import asyncio
import hashlib
import hmac
import json
import logging
import re
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import APIConnectionError, APIStatusError, AuthenticationError, RateLimitError
from pydantic import BaseModel, Field

from . import ai, config, store
from .security import encrypt, hash_password, validate_provider, verify_password

log = logging.getLogger(__name__)
tasks = set()
memory_jobs = {}
auth_attempts = defaultdict(deque)
active = set()


@asynccontextmanager
async def lifespan(app):
    store.init()
    yield
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*list(tasks), return_exceptions=True)


app = FastAPI(title="青聊 · AI 陪伴", lifespan=lifespan)


@app.middleware("http")
async def protection(request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "请求来源不匹配，请从应用页面操作。"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def user_from(request: Request):
    token = request.cookies.get("qingliao_session", "")
    digest = hashlib.sha256(token.encode()).hexdigest()
    user = store.one("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?", (digest, store.now()))
    if not user:
        raise HTTPException(401, "请先登录")
    return user


def own_character(cid, user):
    row = store.one("SELECT * FROM characters WHERE id=? AND user_id=?", (cid, user["id"]))
    if not row:
        raise HTTPException(404, "角色不存在")
    return store.card(row)


def require_idle(cid):
    if cid in active:
        raise HTTPException(409, "请等待当前回复完成后操作")


def auth_limit(request):
    ip = request.client.host if request.client else "local"
    queue = auth_attempts[ip]
    while queue and queue[0] < time.monotonic() - 60:
        queue.popleft()
    if len(queue) >= 12:
        raise HTTPException(429, "操作太频繁，请一分钟后再试")
    queue.append(time.monotonic())
    # Keep memory bounded even on a publicly reachable instance.
    if len(auth_attempts) > 10000:
        for key in list(auth_attempts):
            if not auth_attempts[key] or auth_attempts[key][-1] < time.monotonic() - 60:
                auth_attempts.pop(key, None)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)
    nickname: str = Field(default="", max_length=30)
    invite: str = Field(default="", max_length=128)


def session_response(user):
    response = JSONResponse(store.public_user(user))
    response.set_cookie("qingliao_session", store.make_session(user["id"]), max_age=30 * 86400,
                        httponly=True, secure=config.SECURE_COOKIE, samesite="lax")
    return response


@app.get("/api/health")
def health():
    return {"ok": True, "name": "青聊"}


@app.get("/api/config")
def public_config():
    return {"invite_required": bool(config.INVITE), "server_configured": bool(config.API_KEY)}


@app.post("/api/auth/register")
def register(data: Credentials, request: Request):
    auth_limit(request)
    if config.INVITE and not hmac.compare_digest(data.invite, config.INVITE):
        raise HTTPException(403, "邀请码不正确")
    user_id = store.uid()
    try:
        store.execute("INSERT INTO users(id,username,password,nickname,created) VALUES(?,?,?,?,?)", (user_id, data.username.lower(), hash_password(data.password), data.nickname.strip() or data.username, store.now()))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "这个用户名已经被使用")
    store.create_character(user_id, store.STARTER)
    return session_response(store.one("SELECT * FROM users WHERE id=?", (user_id,)))


@app.post("/api/auth/login")
def login(data: Credentials, request: Request):
    auth_limit(request)
    user = store.one("SELECT * FROM users WHERE username=?", (data.username.lower(),))
    if not user or not verify_password(data.password, user["password"]):
        raise HTTPException(401, "用户名或密码不正确")
    return session_response(user)


@app.post("/api/auth/logout")
def logout(request: Request):
    digest = hashlib.sha256(request.cookies.get("qingliao_session", "").encode()).hexdigest()
    store.execute("DELETE FROM sessions WHERE token=?", (digest,))
    response = JSONResponse({"ok": True})
    response.delete_cookie("qingliao_session")
    return response


@app.get("/api/me")
def me(user=Depends(user_from)):
    return store.public_user(user)


class Profile(BaseModel):
    nickname: str = Field(min_length=1, max_length=30)
    persona: str = Field(default="", max_length=1500)
    api_key: str | None = Field(default=None, max_length=512)
    clear_api_key: bool = False
    base_url: str = Field(default="", max_length=300)
    model: str = Field(default="", max_length=100)


@app.put("/api/me")
async def update_me(data: Profile, user=Depends(user_from)):
    base = data.base_url.strip().rstrip("/")
    if base:
        try:
            base = await asyncio.to_thread(validate_provider, base)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    key = "" if data.clear_api_key else (encrypt(data.api_key.strip()) if data.api_key and data.api_key.strip() else user["api_key"])
    if base and not key:
        raise HTTPException(422, "自定义 API 地址需要同时配置自己的 API Key")
    store.execute("UPDATE users SET nickname=?,persona=?,api_key=?,base_url=?,model=? WHERE id=?", (data.nickname.strip() or user["username"], data.persona.strip(), key, base, data.model.strip(), user["id"]))
    return store.public_user(store.one("SELECT * FROM users WHERE id=?", (user["id"],)))


@app.get("/api/usage")
def usage(user=Depends(user_from)):
    today = store.one("SELECT COUNT(*) AS count FROM requests WHERE user_id=? AND status!='failed' AND date=?", (user["id"], store.day()))
    totals = store.all_rows("SELECT kind,SUM(prompt) AS prompt,SUM(completion) AS completion FROM usage WHERE user_id=? GROUP BY kind", (user["id"],))
    daily = store.one("SELECT COALESCE(SUM(prompt+completion),0) AS tokens FROM usage WHERE user_id=? AND date=?", (user["id"], store.day()))
    return {"today_messages": today["count"], "daily_limit": config.DAILY_LIMIT, "today_tokens": daily["tokens"], "breakdown": totals,
            "total_tokens": sum(r["prompt"] + r["completion"] for r in totals)}


class Character(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    remark: str = Field(default="", max_length=80)
    avatar: str = Field(default="leaf", pattern=r"^(leaf|sun|moon|sea|peach|ink)$")
    background: str = Field(default="", max_length=2500)
    personality: str = Field(default="", max_length=1200)
    style: str = Field(default="像朋友一样自然交谈，简短口语。", max_length=1200)
    greeting: str = Field(default="你好，很高兴认识你。", max_length=1000)
    boundaries: str = Field(default="尊重彼此，不编造现实经历，被询问身份时说明是 AI 角色。", max_length=1200)
    user_persona: str = Field(default="", max_length=1500)
    memory: bool = True
    split_bubbles: bool = True
    search: bool = False


@app.get("/api/characters")
def characters(user=Depends(user_from)):
    rows = store.all_rows("SELECT * FROM characters WHERE user_id=? ORDER BY updated DESC", (user["id"],))
    result = []
    for row in rows:
        item = store.card(row)
        last = store.one("SELECT content,created FROM messages WHERE character_id=? ORDER BY created DESC LIMIT 1", (item["id"],))
        item["last_message"] = last["content"] if last else item["remark"]
        item["last_at"] = last["created"] if last else item["created"]
        result.append(item)
    return result


@app.post("/api/characters", status_code=201)
def create_character(data: Character, user=Depends(user_from)):
    count = store.one("SELECT COUNT(*) n FROM characters WHERE user_id=?", (user["id"],))["n"]
    if count >= 30:
        raise HTTPException(409, "最多创建 30 个角色，请先整理已有角色")
    if not data.name.strip():
        raise HTTPException(422, "请填写角色名字")
    cid = store.create_character(user["id"], data.model_dump())
    return own_character(cid, user)


@app.put("/api/characters/{cid}")
def update_character(cid: str, data: Character, user=Depends(user_from)):
    own_character(cid, user)
    require_idle(cid)
    if not data.name.strip():
        raise HTTPException(422, "请填写角色名字")
    store.execute("UPDATE characters SET card=?,updated=? WHERE id=?", (json.dumps(data.model_dump(), ensure_ascii=False), store.now(), cid))
    return own_character(cid, user)


@app.delete("/api/characters/{cid}")
def delete_character(cid: str, user=Depends(user_from)):
    own_character(cid, user)
    require_idle(cid)
    store.execute("DELETE FROM characters WHERE id=?", (cid,))
    return {"ok": True}


@app.get("/api/characters/{cid}/messages")
def messages(cid: str, before: float | None = None, user=Depends(user_from)):
    own_character(cid, user)
    rows = store.all_rows("SELECT * FROM messages WHERE character_id=? AND created<? ORDER BY created DESC LIMIT 101", (cid, before if before is not None else store.now() + 1))
    return {"items": list(reversed(rows[:100])), "has_more": len(rows) > 100}


@app.delete("/api/characters/{cid}/messages")
def clear_messages(cid: str, user=Depends(user_from)):
    own_character(cid, user)
    require_idle(cid)
    with store.db() as c:
        c.execute("DELETE FROM messages WHERE character_id=?", (cid,))
        c.execute("UPDATE characters SET memory_cursor=?,memory_error='' WHERE id=?", (store.now(), cid))
    return {"ok": True}


@app.get("/api/characters/{cid}/export")
def export(cid: str, user=Depends(user_from)):
    character = own_character(cid, user)
    msgs = store.all_rows("SELECT role,content,status,created FROM messages WHERE character_id=? ORDER BY created", (cid,))
    memories = store.all_rows("SELECT content,category,source FROM memories WHERE character_id=?", (cid,))
    return {"app": "青聊", "version": 1, "character": character, "messages": msgs, "memories": memories}


class Memory(BaseModel):
    content: str = Field(min_length=1, max_length=500)


@app.get("/api/characters/{cid}/memories")
def memories(cid: str, user=Depends(user_from)):
    own_character(cid, user)
    return store.all_rows("SELECT * FROM memories WHERE character_id=? ORDER BY created DESC", (cid,))


@app.post("/api/characters/{cid}/memories")
def add_memory(cid: str, data: Memory, user=Depends(user_from)):
    own_character(cid, user)
    content = data.content.strip()
    if not content:
        raise HTTPException(422, "记忆内容不能为空")
    if store.one("SELECT COUNT(*) n FROM memories WHERE character_id=?", (cid,))["n"] >= 300:
        raise HTTPException(409, "最多保存 300 条记忆，请先整理")
    store.execute("INSERT OR IGNORE INTO memories VALUES(?,?,?,?,?,?)", (store.uid(), cid, content, "手动记录", "manual", store.now()))
    return memories(cid, user)


@app.put("/api/characters/{cid}/memories/{mid}")
def edit_memory(cid: str, mid: str, data: Memory, user=Depends(user_from)):
    own_character(cid, user)
    if not data.content.strip():
        raise HTTPException(422, "记忆内容不能为空")
    try:
        changed = store.execute("UPDATE memories SET content=?,source='manual',category='手动记录' WHERE id=? AND character_id=?", (data.content.strip(), mid, cid))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "已经有相同的记忆")
    if not changed:
        raise HTTPException(404, "记忆不存在")
    return {"ok": True}


@app.delete("/api/characters/{cid}/memories/{mid}")
def delete_memory(cid: str, mid: str, user=Depends(user_from)):
    own_character(cid, user)
    store.execute("DELETE FROM memories WHERE id=? AND character_id=?", (mid, cid))
    return {"ok": True}


@app.get("/api/characters/{cid}/documents")
def documents(cid: str, user=Depends(user_from)):
    own_character(cid, user)
    return store.all_rows("SELECT d.*,COUNT(k.id) AS chunks FROM documents d LEFT JOIN chunks k ON k.document_id=d.id WHERE d.character_id=? GROUP BY d.id ORDER BY d.created DESC", (cid,))


@app.post("/api/characters/{cid}/documents")
async def upload(cid: str, file: UploadFile = File(...), user=Depends(user_from)):
    own_character(cid, user)
    if Path(file.filename or "").suffix.lower() not in {".txt", ".md"}:
        raise HTTPException(422, "支持 UTF-8 编码的 .txt 和 .md 文件")
    raw = await file.read(1024 * 1024 + 1)
    await file.close()
    if len(raw) > 1024 * 1024:
        raise HTTPException(413, "单个文件不能超过 1 MB")
    try:
        text = raw.decode("utf-8-sig").strip()
    except UnicodeDecodeError:
        raise HTTPException(422, "文件不是 UTF-8 编码，请另存为 UTF-8 后上传")
    if not text:
        raise HTTPException(422, "文件没有可用的文字内容")
    if len(text) > 100000:
        raise HTTPException(413, "每个设定文档最多 10 万字")
    if store.one("SELECT COUNT(*) n FROM documents WHERE character_id=?", (cid,))["n"] >= 5:
        raise HTTPException(409, "每个角色最多上传 5 个设定文档")
    did = store.uid()
    chunks = [text[i:i + 600] for i in range(0, len(text), 520)]
    with store.db() as c:
        c.execute("INSERT INTO documents VALUES(?,?,?,?)", (did, cid, Path(file.filename).name[:100], store.now()))
        c.executemany("INSERT INTO chunks VALUES(?,?,?)", [(store.uid(), did, part) for part in chunks])
    return {"id": did, "chunks": len(chunks)}


@app.delete("/api/characters/{cid}/documents/{did}")
def delete_document(cid: str, did: str, user=Depends(user_from)):
    own_character(cid, user)
    store.execute("DELETE FROM documents WHERE id=? AND character_id=?", (did, cid))
    return {"ok": True}


class Send(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


def event(kind, **kwargs):
    return json.dumps({"type": kind, **kwargs}, ensure_ascii=False) + "\n"


def friendly_error(exc):
    if isinstance(exc, AuthenticationError):
        return "模型 API Key 未通过验证，请在「我的」中检查。"
    if isinstance(exc, RateLimitError):
        return "模型服务额度不足或请求过快，请稍后再试。"
    if isinstance(exc, APIConnectionError):
        return "暂时连接不到模型服务，请检查 API 地址与网络。"
    if isinstance(exc, APIStatusError):
        return "模型服务未能处理请求，请检查模型名称、联网选项和账户权限。"
    return "这次回复没有完成，请稍后重试；已收到的内容会保留。"


@app.post("/api/characters/{cid}/chat")
async def chat(cid: str, data: Send, request: Request, user=Depends(user_from)):
    character = own_character(cid, user)
    text = data.content.strip()
    if not text:
        raise HTTPException(422, "请输入消息")
    require_idle(cid)
    try:
        settings = await asyncio.to_thread(ai.provider, user)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if character["search"] and "dashscope.aliyuncs.com" != urlparse(settings[1]).hostname:
        raise HTTPException(422, "当前联网开关支持百炼 API；使用其他服务时请先在角色设置中关闭联网。")
    # Provider validation awaits DNS; check again before claiming the slot.
    require_idle(cid)
    active.add(cid)
    user_mid, assistant_mid = store.uid(), store.uid()
    try:
        with store.db() as c:
            c.execute("BEGIN IMMEDIATE")
            used = c.execute("SELECT COUNT(*) n FROM requests WHERE user_id=? AND status!='failed' AND date=?", (user["id"], store.day())).fetchone()["n"]
            if config.DAILY_LIMIT and used >= config.DAILY_LIMIT:
                raise HTTPException(429, "今天的消息额度已用完，明天再继续聊吧。")
            ts = store.now()
            c.execute("INSERT INTO requests VALUES(?,?,?,?,?,?)", (assistant_mid, user["id"], cid, "pending", store.day(), ts))
            c.execute("INSERT INTO messages(id,character_id,role,content,status,created,date) VALUES(?,?,?,?,?,?,?)", (user_mid, cid, "user", text, "pending", ts, store.day()))
            c.execute("INSERT INTO messages(id,character_id,role,content,status,created,date) VALUES(?,?,?,?,?,?,?)", (assistant_mid, cid, "assistant", "", "streaming", ts + .0001, store.day()))
    except BaseException:
        active.discard(cid)
        raise

    async def generate():
        output, status, tokens = "", "interrupted", None
        try:
            yield event("start", user_id=user_mid, assistant_id=assistant_mid)
            prompt, engine, warning = await ai.prompt(user, character, text, settings)
            yield event("context", engine=engine, warning=warning)
            async with ai.client(settings) as api:
                kwargs = {"model": settings[2], "messages": prompt, "stream": True,
                          "stream_options": {"include_usage": True}, "max_tokens": 1000}
                extra = ai.inexpensive_options(settings, settings[2])
                if character["search"]:
                    extra["enable_search"] = True
                if extra:
                    kwargs["extra_body"] = extra
                stream = await api.chat.completions.create(**kwargs)
                async with stream:
                    async for chunk in stream:
                        if await request.is_disconnected():
                            break
                        if chunk.usage:
                            tokens = {"prompt": chunk.usage.prompt_tokens, "completion": chunk.usage.completion_tokens}
                        if chunk.choices and chunk.choices[0].delta.content:
                            delta = chunk.choices[0].delta.content
                            output += delta
                            yield event("delta", content=delta)
                    else:
                        if output.strip():
                            status = "done"
                        else:
                            status = "failed"
                            yield event("error", message="模型没有返回可显示的文字，请检查模型设置。")
            if status == "done":
                if tokens:
                    store.add_usage(user["id"], "chat", tokens["prompt"], tokens["completion"])
                yield event("done", usage=tokens)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            status = "failed"
            log.exception("Chat generation failed")
            yield event("error", message=friendly_error(exc))
        finally:
            with store.db() as c:
                c.execute("UPDATE messages SET content=?,status=?,prompt_tokens=?,completion_tokens=? WHERE id=?", (output, status, tokens["prompt"] if tokens else None, tokens["completion"] if tokens else None, assistant_mid))
                c.execute("UPDATE messages SET status=? WHERE id=?", ("done" if status == "done" else status, user_mid))
                c.execute("UPDATE characters SET updated=? WHERE id=?", (store.now(), cid))
                c.execute("UPDATE requests SET status=? WHERE id=?", (status, assistant_mid))
            active.discard(cid)
            if status == "done" and character["memory"] and cid not in memory_jobs:
                task = asyncio.create_task(ai.extract_memory(user, character, settings))
                tasks.add(task)
                memory_jobs[cid] = task
                def settled(done):
                    tasks.discard(done)
                    memory_jobs.pop(cid, None)
                task.add_done_callback(settled)

    return StreamingResponse(generate(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"})


if config.FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND / "assets"), name="assets")


@app.get("/{path:path}")
def frontend(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "接口不存在")
    file = config.FRONTEND / path
    if file.is_file() and file.resolve().is_relative_to(config.FRONTEND.resolve()):
        return FileResponse(file, headers={"Cache-Control": "no-cache"} if path in {"sw.js", "manifest.webmanifest"} else {})
    index = config.FRONTEND / "index.html"
    if not index.exists():
        raise HTTPException(503, "前端尚未构建，请先运行 npm run build")
    return FileResponse(index, headers={"Cache-Control": "no-cache"})

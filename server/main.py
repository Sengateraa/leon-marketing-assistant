"""Leon server. Run:  uvicorn server.main:app --host 0.0.0.0 --port 8000"""
import hmac
import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, memory
from .config import (ALLOWED_ORIGINS, MAX_CONVERSATION_ID_CHARS, MAX_MESSAGE_CHARS,
                     MAX_UPLOAD_BYTES, ROOT, SITE_KEY, TOKEN, WORKSPACE)
from .tools import safe_path

app = FastAPI(title="Leon")
memory.init()
_site_hits = defaultdict(deque)
_site_hits_lock = threading.Lock()

# Only your own sites may call the website-widget endpoint from a browser.
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["POST", "OPTIONS"],
                   allow_headers=["*"])


def _same(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())


def auth(x_leon_token: str = Header(default="")):
    if not TOKEN:
        raise HTTPException(500, "Set LEON_TOKEN in .env")
    if not _same(x_leon_token, TOKEN):
        raise HTTPException(401, "Wrong token")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    conversation: str = Field(default="main", pattern=r"^[A-Za-z0-9_-]{1,80}$")


class SiteIn(BaseModel):
    key: str
    messages: list


@app.middleware("http")
async def request_size_limit(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_UPLOAD_BYTES + 1024 * 1024:
        return JSONResponse({"detail": "Request too large"}, status_code=413)
    return await call_next(request)


@app.post("/api/chat", dependencies=[Depends(auth)])
def chat(body: ChatIn):  # sync on purpose: FastAPI runs it in a worker thread
    return agent.chat(body.conversation, body.message)


@app.get("/api/history", dependencies=[Depends(auth)])
def history(conversation: str = "main"):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,%d}" % MAX_CONVERSATION_ID_CHARS, conversation):
        raise HTTPException(400, "Invalid conversation id")
    return memory.history(conversation, 60)


@app.post("/api/upload", dependencies=[Depends(auth)])
def upload(file: UploadFile):
    dest = safe_path(Path(file.filename or "upload").name)
    total = 0
    with dest.open("wb") as f:
        while chunk := file.file.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_UPLOAD_BYTES:
                f.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, "File exceeds 25 MB limit")
            f.write(chunk)
    file.file.close()
    return {"saved": dest.name}


@app.get("/api/files", dependencies=[Depends(auth)])
def files():
    items = sorted((p for p in WORKSPACE.iterdir() if p.is_file()), key=lambda p: -p.stat().st_mtime)
    return [{"name": p.name, "size": p.stat().st_size} for p in items]


@app.get("/api/files/{name}", dependencies=[Depends(auth)])
def download(name: str):
    try:
        p = safe_path(name)
    except (ValueError, OSError):
        raise HTTPException(400, "Invalid file path")
    if not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, filename=p.name)


@app.post("/api/site-chat")
def site_chat(body: SiteIn, request: Request):
    origin = request.headers.get("origin", "").rstrip("/")
    if not SITE_KEY or not ALLOWED_ORIGINS or origin not in ALLOWED_ORIGINS:
        raise HTTPException(403, "Website chat is not enabled for this origin")
    if not _same(body.key, SITE_KEY):
        raise HTTPException(401, "Bad site key")
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _site_hits_lock:
        if len(_site_hits) >= 10_000 and client_ip not in _site_hits:
            for ip in list(_site_hits):
                if not _site_hits[ip] or now - _site_hits[ip][-1] > 60:
                    del _site_hits[ip]
            if len(_site_hits) >= 10_000:
                raise HTTPException(429, "Website chat is temporarily busy")
        hits = _site_hits[client_ip]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= 20:
            raise HTTPException(429, "Website chat rate limit exceeded")
        hits.append(now)
    if len(body.messages) > 12 or any(not isinstance(m, dict) or m.get("role") not in ("user", "assistant")
                                      or not isinstance(m.get("content"), str)
                                      or len(m["content"]) > MAX_MESSAGE_CHARS for m in body.messages):
        raise HTTPException(400, "Invalid or oversized chat history")
    return agent.site_chat(body.messages)


@app.get("/api/ping")
def ping():
    return {"ok": True}


WEB = ROOT / "web"
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

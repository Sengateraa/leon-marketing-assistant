"""Leon's tools: files, documents, spreadsheets, presentations, images, web pages, memory."""
import base64
import ipaddress
import re
import socket
import time
from urllib.parse import urljoin, urlparse
from pathlib import Path

import httpx

from . import memory
from .config import OPENAI_API_KEY, WORKSPACE

# ---------- helpers ----------

def safe_path(rel: str) -> Path:
    """Resolve a path and refuse anything outside the workspace folder."""
    p = (WORKSPACE / rel).resolve()
    if p != WORKSPACE and WORKSPACE not in p.parents:
        raise ValueError("Path is outside Leon's workspace.")
    return p


def _out(filename: str, ext: str) -> Path:
    name = Path(filename).name
    if not name.lower().endswith(ext):
        name += ext
    p = safe_path(name)
    return p


# ---------- file tools ----------

def list_files(path: str = ".") -> str:
    p = safe_path(path)
    if not p.exists():
        return "Folder not found."
    items = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
    return "\n".join(f"{'[dir] ' if i.is_dir() else ''}{i.relative_to(WORKSPACE)}" for i in items) or "(empty)"


def read_file(path: str, max_chars: int = 30000) -> str:
    p = safe_path(path)
    if not p.is_file():
        return "File not found."
    ext = p.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        text = "\n\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages)
    elif ext == ".docx":
        import docx
        d = docx.Document(str(p))
        text = "\n".join(par.text for par in d.paragraphs)
        for t in d.tables:
            for row in t.rows:
                text += "\n" + " | ".join(c.text for c in row.cells)
    elif ext in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(str(p), data_only=True)
        parts = []
        for ws in wb.worksheets:
            parts.append(f"## Sheet: {ws.title}")
            for row in ws.iter_rows(values_only=True):
                parts.append(" | ".join("" if v is None else str(v) for v in row))
        text = "\n".join(parts)
    elif ext == ".pptx":
        from pptx import Presentation
        parts = []
        for i, s in enumerate(Presentation(str(p)).slides, 1):
            parts.append(f"## Slide {i}")
            for sh in s.shapes:
                if sh.has_text_frame:
                    parts.append(sh.text_frame.text)
        text = "\n".join(parts)
    else:
        text = p.read_text(encoding="utf-8", errors="replace")
    return text[:max_chars] + ("\n...[truncated]" if len(text) > max_chars else "")


def write_file(path: str, content: str) -> str:
    p = safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Saved {p.relative_to(WORKSPACE)}"


# ---------- creators ----------

def create_document(filename: str, title: str, sections: list) -> str:
    import docx
    d = docx.Document()
    d.add_heading(title, 0)
    for s in sections:
        if s.get("heading"):
            d.add_heading(s["heading"], 1)
        for para in str(s.get("body", "")).split("\n"):
            if para.strip():
                if para.lstrip().startswith(("- ", "* ")):
                    d.add_paragraph(para.lstrip()[2:], style="List Bullet")
                else:
                    d.add_paragraph(para)
    p = _out(filename, ".docx")
    d.save(str(p))
    return f"Created {p.name}"


def create_spreadsheet(filename: str, sheets: list) -> str:
    """sheets: [{name, rows: [[...], ...]}]. Strings starting with '=' become formulas."""
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sh in sheets:
        ws = wb.create_sheet(str(sh.get("name", "Sheet"))[:31])
        for r in sh.get("rows", []):
            ws.append(r)
        for c in ws[1]:
            c.font = Font(bold=True)
        for col in ws.columns:
            width = max((len(str(c.value)) for c in col if c.value is not None), default=8)
            ws.column_dimensions[col[0].column_letter].width = min(width + 2, 60)
    p = _out(filename, ".xlsx")
    wb.save(str(p))
    return f"Created {p.name}"


def create_presentation(filename: str, slides: list) -> str:
    """slides: [{title, bullets: [...], notes?}]"""
    from pptx import Presentation
    from pptx.util import Pt
    prs = Presentation()
    prs.slide_width, prs.slide_height = 12192000, 6858000  # 16:9
    for i, s in enumerate(slides):
        if i == 0 and not s.get("bullets"):
            sl = prs.slides.add_slide(prs.slide_layouts[0])
            sl.shapes.title.text = s.get("title", "")
            if len(sl.placeholders) > 1:
                sl.placeholders[1].text = s.get("subtitle", "")
        else:
            sl = prs.slides.add_slide(prs.slide_layouts[1])
            sl.shapes.title.text = s.get("title", "")
            tf = sl.placeholders[1].text_frame
            tf.clear()
            for j, b in enumerate(s.get("bullets", [])):
                para = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                para.text = str(b)
                para.font.size = Pt(24)
        if s.get("notes"):
            sl.notes_slide.notes_text_frame.text = s["notes"]
    p = _out(filename, ".pptx")
    prs.save(str(p))
    return f"Created {p.name}"


def generate_image(prompt: str, filename: str = "") -> str:
    if not OPENAI_API_KEY:
        return ("Image generation is not configured. Set OPENAI_API_KEY in .env "
                "(or swap this function for another image provider).")
    r = httpx.post(
        "https://api.openai.com/v1/images/generations",
        headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
        json={"model": "gpt-image-1", "prompt": prompt, "size": "1024x1024"},
        timeout=180,
    )
    if r.status_code != 200:
        return f"Image provider error {r.status_code}: {r.text[:300]}"
    data = r.json()["data"][0]
    raw = base64.b64decode(data["b64_json"])
    name = filename or f"image-{int(time.time())}.png"
    p = _out(name, ".png")
    p.write_bytes(raw)
    return f"Created {p.name}"


def generate_video(prompt: str) -> str:
    return ("Video generation is not connected yet. Plug a provider (Runway, Luma, Veo, etc.) "
            "into generate_video() in server/tools.py. Meanwhile I can write a script and "
            "storyboard images for you.")


# ---------- web ----------

def _public_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            return False
        host = parsed.hostname.rstrip(".").lower()
        if host in ("localhost",) or host.endswith((".localhost", ".local", ".internal")):
            return False
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))}
        return bool(addresses) and all(ipaddress.ip_address(addr).is_global for addr in addresses)
    except (ValueError, OSError):
        return False


def fetch_url(url: str, max_chars: int = 20000) -> str:
    # Validate every redirect target to prevent requests to local services and cloud metadata.
    current = url
    for _ in range(6):
        if not _public_http_url(current):
            return "URL rejected: only public HTTP/HTTPS pages can be read."
        with httpx.Client(timeout=20, follow_redirects=False, headers={"User-Agent": "Mozilla/5.0 (Leon assistant)"}) as client:
            with client.stream("GET", current) as r:
                if r.is_redirect:
                    location = r.headers.get("location")
                    if not location:
                        return "Page redirect was invalid."
                    current = urljoin(current, location)
                    continue
                if r.status_code >= 400:
                    return f"Page returned HTTP {r.status_code}."
                ctype = r.headers.get("content-type", "")
                if "text" not in ctype and "json" not in ctype:
                    return f"Unsupported content type: {ctype}"
                raw = bytearray()
                for chunk in r.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > 2_000_000:
                        break
                text = raw.decode(r.encoding or "utf-8", errors="replace")
                break
    else:
        return "Page redirected too many times."
    text = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max(0, min(int(max_chars), 50000))]


# ---------- memory ----------

def remember(fact: str) -> str:
    memory.remember(fact)
    return "Remembered."


def recall(query: str) -> str:
    hits = memory.search_facts(query)
    return "\n".join(f"- {h}" for h in hits) or "Nothing stored about that."


def forget(fragment: str) -> str:
    return f"Removed {memory.forget(fragment)} memory item(s)."


# ---------- schemas ----------

def _obj(props, required):
    return {"type": "object", "properties": props, "required": required}

S = {"type": "string"}

TOOLS = [
    {"name": "list_files", "description": "List files in Leon's workspace folder.",
     "input_schema": _obj({"path": S}, [])},
    {"name": "read_file", "description": "Read a file from the workspace (txt, md, csv, json, pdf, docx, xlsx, pptx).",
     "input_schema": _obj({"path": S}, ["path"])},
    {"name": "write_file", "description": "Write a text file (txt, md, csv, html, code) to the workspace.",
     "input_schema": _obj({"path": S, "content": S}, ["path", "content"])},
    {"name": "create_document", "description": "Create a Word document. Body text may use '- ' for bullets.",
     "input_schema": _obj({"filename": S, "title": S,
                           "sections": {"type": "array", "items": _obj({"heading": S, "body": S}, ["body"])}},
                          ["filename", "title", "sections"])},
    {"name": "create_spreadsheet", "description": "Create an Excel workbook. First row of each sheet is the header. Strings starting with '=' are formulas.",
     "input_schema": _obj({"filename": S,
                           "sheets": {"type": "array", "items": _obj(
                               {"name": S, "rows": {"type": "array", "items": {"type": "array", "items": {}}}},
                               ["name", "rows"])}}, ["filename", "sheets"])},
    {"name": "create_presentation", "description": "Create a PowerPoint deck. First slide with no bullets becomes a title slide.",
     "input_schema": _obj({"filename": S,
                           "slides": {"type": "array", "items": _obj(
                               {"title": S, "subtitle": S, "bullets": {"type": "array", "items": S}, "notes": S},
                               ["title"])}}, ["filename", "slides"])},
    {"name": "generate_image", "description": "Generate an image from a text prompt and save it to the workspace.",
     "input_schema": _obj({"prompt": S, "filename": S}, ["prompt"])},
    {"name": "generate_video", "description": "Generate a short video from a text prompt (needs a provider connected).",
     "input_schema": _obj({"prompt": S}, ["prompt"])},
    {"name": "fetch_url", "description": "Download a web page and return its readable text.",
     "input_schema": _obj({"url": S}, ["url"])},
    {"name": "remember", "description": "Save a durable fact about the user (preferences, courses, projects, deadlines, people).",
     "input_schema": _obj({"fact": S}, ["fact"])},
    {"name": "recall", "description": "Search saved facts about the user.",
     "input_schema": _obj({"query": S}, ["query"])},
    {"name": "forget", "description": "Delete saved facts containing this text. Only when the user asks.",
     "input_schema": _obj({"fragment": S}, ["fragment"])},
]

IMPL = {
    "list_files": list_files, "read_file": read_file, "write_file": write_file,
    "create_document": create_document, "create_spreadsheet": create_spreadsheet,
    "create_presentation": create_presentation, "generate_image": generate_image,
    "generate_video": generate_video, "fetch_url": fetch_url,
    "remember": remember, "recall": recall, "forget": forget,
}

# Anthropic-hosted web search runs on Anthropic's side; no code needed here.
WEB_SEARCH = {"type": "web_search_20250305", "name": "web_search", "max_uses": 6}


def run_tool(name: str, args: dict) -> str:
    fn = IMPL.get(name)
    if not fn:
        return f"Unknown tool {name}"
    try:
        return str(fn(**args))
    except Exception as e:  # report to the model so it can recover
        return f"Tool error: {type(e).__name__}: {e}"

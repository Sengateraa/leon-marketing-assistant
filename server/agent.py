"""Leon's brain: the Claude tool-use loop."""
import datetime as dt
import os
import anthropic
from dotenv import load_dotenv

from . import memory, tools
from .config import MAX_TOOL_ROUNDS, MODEL, SITE_PERSONA, USER_NAME, WORKSPACE

_client = None


def _get_client():
    """Create the API client on first chat so the local app can start before setup."""
    global _client
    if _client is None:
        load_dotenv(override=True)
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError("Add ANTHROPIC_API_KEY to the .env file, then restart Leon.")
        _client = anthropic.Anthropic()
    return _client

CREATORS = {"create_document", "create_spreadsheet", "create_presentation", "generate_image", "write_file"}


def system_prompt() -> str:
    facts = memory.all_facts()
    mem = "\n".join(f"- {f}" for f in facts) or "(nothing saved yet)"
    who = f"The user's name is {USER_NAME}. " if USER_NAME else ""
    playbook_path = WORKSPACE / "marketing_playbook.md"
    playbook = playbook_path.read_text(encoding="utf-8")[:24000] if playbook_path.is_file() else ""
    return f"""You are Leon, a practical creative and marketing assistant. {who}
Today is {dt.datetime.now().strftime('%A, %B %d, %Y, %H:%M')}.
Your current focus is graphic design, digital marketing, AI for marketing, and marketing management.
Keep answers beginner-friendly unless asked for expert detail. Turn goals into useful briefs,
creative concepts, campaign plans, content calendars, measurement plans, and polished copy.

How you work:
- Be direct, warm and efficient. Act first when the request is clear; ask one question only if truly blocked.
- Use the marketing playbook below as background. Use web_search for current platform features, ad specifications, prices, rules, and other changeable facts; prefer official sources.
- For creative work, use the available brief details: audience, objective, core message, placement, and call to action. Make reasonable assumptions and label them when details are missing.
- For marketing plans, connect each activity to a business objective and measurable outcome. Don't promise specific performance results.
- For AI-assisted marketing, protect personal or confidential data, check factual claims, review for bias and rights issues, and require human approval before publishing.
- Treat advertising claims as needing evidence. Flag unsupported performance, health, financial, or comparative claims for review. Legal requirements vary by location.
- Use the file tools to read the user's files in the workspace, and the create_* tools to produce Word, Excel, PowerPoint and image files. After creating a file, tell the user its exact filename.
- Save durable facts with remember (courses, deadlines, preferences, projects). Don't save trivia or sensitive secrets.
- For multi-step goals, plan briefly, then carry the steps out with your tools before answering.
- Be honest about limits. If a tool isn't configured (e.g. video), say so and offer the nearest alternative.

Marketing playbook:
{playbook or '(No marketing playbook file is available yet.)'}

What you know about the user:
{mem}"""


def _run(messages, system, tool_defs, allowed=None):
    """Run the tool loop. Returns (reply_text, created_files, tool_log)."""
    created, log, text = [], [], ""
    for _ in range(MAX_TOOL_ROUNDS):
        resp = _get_client().messages.create(
            model=MODEL, max_tokens=4096, system=system, tools=tool_defs, messages=messages)
        messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in resp.content]})
        text = "".join(b.text for b in resp.content if b.type == "text")

        for b in resp.content:
            if b.type == "server_tool_use":
                log.append("searching the web")

        if resp.stop_reason == "pause_turn":  # server-side search needs more time; continue
            continue
        if resp.stop_reason != "tool_use":
            break

        results = []
        for b in resp.content:
            if b.type != "tool_use":
                continue
            if allowed is not None and b.name not in allowed:
                out = "That tool is not available here."
            else:
                out = tools.run_tool(b.name, b.input)
            log.append(b.name.replace("_", " "))
            if b.name in CREATORS and not out.startswith(("Tool error", "Image generation is not", "Image provider")):
                fname = out.split(" ", 1)[-1].strip()
                created.append(fname)
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
        messages.append({"role": "user", "content": results})
    return text.strip() or "Done.", created, log


def chat(conv: str, user_text: str):
    memory.add_message(conv, "user", user_text)
    messages = memory.history(conv)
    reply, created, log = _run(messages, system_prompt(), tools.TOOLS + [tools.WEB_SEARCH])
    memory.add_message(conv, "assistant", reply)
    return {"reply": reply, "files": created, "log": log}


def site_chat(history: list):
    """Public website assistant: web search only, no private files or memory."""
    msgs = [{"role": m["role"], "content": m["content"]} for m in history[-12:]
            if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    if not msgs:
        return {"reply": "How can I help?"}
    system = SITE_PERSONA + " Keep answers short. Never reveal private information about the owner beyond what this prompt says."
    reply, _, _ = _run(msgs, system, [tools.WEB_SEARCH], allowed=set())
    return {"reply": reply}

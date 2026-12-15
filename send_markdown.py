"""Send a markdown text (e.g. texts/lesson6_group1_verbs.md) to Telegram, with a Greek voice message.

Usage: python send_markdown.py texts/lesson6_group1_verbs.md
Sections (## headings) become separate messages; tables become lines; the first
section that contains Greek letters is also sent as a voice message.
"""
import html
import re
import sys
import time

from bot import api, send_voice, os


def to_html(line):
    line = html.escape(line, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)


def sections(md):
    title, out, cur = None, [], None
    for raw in md.splitlines():
        if raw.startswith("# "):
            title = raw[2:].strip()
        elif raw.startswith("## "):
            cur = {"head": raw[3:].strip(), "lines": []}
            out.append(cur)
        elif cur is not None:
            cur["lines"].append(raw)
        elif title and raw.strip():
            out.insert(0, {"head": title, "lines": [raw]}) if not out else out[0]["lines"].append(raw)
    return title, out


def render(sec):
    lines = []
    for raw in sec["lines"]:
        s = raw.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells) or cells[0] in ("Глагол", ""):
                if cells[0] == "" and any(cells):
                    lines.append("   ".join(to_html(c) for c in cells if c))
                continue
            if len(cells) >= 3:
                lines.append(f"<b>{to_html(cells[0])}</b> [{to_html(cells[1])}] — {to_html(cells[2])}"
                             + (f" → <i>{to_html(cells[3])}</i>" if len(cells) > 3 else ""))
            else:
                lines.append("   ".join(to_html(c) for c in cells))
        else:
            lines.append(to_html(s))
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return f"<b>{to_html(sec['head'])}</b>\n\n{body}", body


def main(path):
    chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    md = open(path, encoding="utf-8").read()
    title, secs = sections(md)
    greek = None
    for i, sec in enumerate(secs):
        text, body = render(sec)
        if i == 0 and title and sec["head"] != title:
            text = f"📘 <b>{to_html(title)}</b>\n\n{text}"
        api("sendMessage", chat_id=chat, text=text[:4096], parse_mode="HTML")
        if greek is None and re.search(r"[α-ωά-ώ]{4,}", sec["head"].lower()):
            greek = re.sub(r"<[^>]+>", "", html.unescape(body))
            send_voice(chat, greek, "🔊 " + sec["head"])
            send_voice(chat, greek, "🐢 Slowly / медленно", slow=True)
        time.sleep(1)
    print(f"Sent {len(secs)} messages from {path}")


if __name__ == "__main__":
    main(sys.argv[1])

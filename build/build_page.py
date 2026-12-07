#!/usr/bin/env python3
"""Convert the research report markdown into a single searchable HTML page."""
import html, re, sys, json

src, out = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().splitlines()

def inline(t):
    t = t.replace("\\|", "\x01").replace("\\*", "\x02")
    t = html.escape(t, quote=False)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', t)
    t = re.sub(r"(?<![\"'>=])(https?://[^\s<|)]+[^\s<|).,;])", lambda m: f'<a href="{m.group(1)}">{m.group(1).split("://",1)[1].rstrip("/")}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t.replace("\x01", "|").replace("\x02", "*")

def cells(row):
    row = row.strip().replace("\\|", "\x03")
    return [c.strip().replace("\x03", "\\|") for c in row.strip("|").split("|")]

def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:40]

def status_class(s):
    s = s.lower()
    if s.startswith("defunct") or "404" in s: return "dead"
    if s.startswith("frozen"): return "frozen"
    if s.startswith("unverified"): return "unv"
    if s.startswith("live"): return "live"
    return "unv"

body, nav, stats = [], [], []
title = ""
cur = None  # current section stats dict
i = 0
para = []
def flush():
    global para
    if para:
        body.append(f"<p>{inline(' '.join(para))}</p>")
        para = []

while i < len(lines):
    ln = lines[i]
    if ln.startswith("# "):
        flush(); title = ln[2:].strip(); i += 1; continue
    m = re.match(r"(#{2,3}) (.+)", ln)
    if m:
        flush()
        lvl, text = len(m.group(1)), m.group(2).strip()
        sid = slug(text)
        body.append(f'<h{lvl} id="{sid}">{inline(text)}</h{lvl}>')
        if lvl == 3 or text.startswith("Cross-subject"):
            short = re.split(r" \(|,| and the trades", text)[0] if lvl == 3 else "Cross-subject hubs"
            short = {"Art":"Art and design","Anatomy":"Anatomy and medicine","Economics":"Economics and business","Geography":"Geography and civics","Philosophy":"Philosophy, law, architecture","Mathematics and statistics":"Math and statistics","Neuroscience and psychology":"Neuro and psychology","Languages and linguistics":"Languages"}.get(short, short)
            cur = {"id": sid, "name": short, "n": 0, "free": 0}
            stats.append(cur); nav.append((sid, short))
        elif lvl == 2:
            cur = None
        i += 1; continue
    if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[-| :]+\|$", lines[i + 1].strip()):
        flush()
        head = cells(ln); i += 2
        rows = []
        while i < len(lines) and lines[i].startswith("|"):
            rows.append(cells(lines[i])); i += 1
        ci = {h.lower(): k for k, h in enumerate(head)}
        out_rows = []
        for r in rows:
            r += [""] * (len(head) - len(r))
            cost = r[ci.get("cost", 0)] if "cost" in ci else ""
            st = r[ci.get("status", 0)] if "status" in ci else ""
            free = cost.lower().startswith("free")
            if cur is not None:
                cur["n"] += 1; cur["free"] += free
            tds = []
            for k, c in enumerate(r):
                h = head[k].lower()
                if h == "url" and c.startswith("http"):
                    disp = re.sub(r"^https?://(www\.)?", "", c).rstrip("/")
                    v = f'<a href="{html.escape(c)}">{html.escape(disp)}</a>'
                elif h == "status":
                    v = f'<span class="st {status_class(c)}">{inline(c)}</span>'
                else:
                    v = inline(c)
                cls = ' class="nm"' if k == 0 else (' class="u"' if h == "url" else "")
                tds.append(f"<td{cls}>{v}</td>")
            attrs = f' data-free="{int(free)}" data-st="{status_class(st)}"'
            out_rows.append(f"<tr{attrs}>{''.join(tds)}</tr>")
        ths = "".join(f"<th>{html.escape(h)}</th>" for h in head)
        body.append(f'<div class="tw"><table class="stack"><thead><tr>{ths}</tr></thead><tbody>{"".join(out_rows)}</tbody></table><p class="none" hidden>No tools here match.</p></div>')
        continue
    if re.match(r"^\s*[-*] ", ln):
        flush(); items = []
        while i < len(lines) and re.match(r"^\s*[-*] ", lines[i]):
            items.append(f"<li>{inline(re.sub(r'^\s*[-*] ', '', lines[i]))}</li>"); i += 1
        body.append(f"<ul>{''.join(items)}</ul>"); continue
    if re.match(r"^\d+\. ", ln):
        flush(); items = []
        while i < len(lines) and re.match(r"^\d+\. ", lines[i]):
            items.append(f"<li>{inline(re.sub(r'^\d+\. ', '', lines[i]))}</li>"); i += 1
        body.append(f"<ol>{''.join(items)}</ol>"); continue
    if not ln.strip():
        flush()
    else:
        para.append(ln.strip())
    i += 1
flush()

# First block: summary paragraph(s) before first h2 become the lede
first_h2 = next(k for k, b in enumerate(body) if b.startswith("<h2"))
lede, rest = body[:first_h2], body[first_h2:]

total = sum(s["n"] for s in stats)
free_total = sum(s["free"] for s in stats)
mx = max(s["n"] for s in stats)
bars = "".join(
    f'<a class="bar" href="#{s["id"]}"><span class="bl">{html.escape(s["name"])}</span>'
    f'<span class="bt"><span class="bf" style="width:{s["n"]/mx*100:.1f}%"><span class="bfree" style="width:{(s["free"]/s["n"]*100 if s["n"] else 0):.1f}%"></span></span></span>'
    f'<span class="bv">{s["n"]}</span></a>'
    for s in stats)
navhtml = "".join(f'<a href="#{sid}">{html.escape(n)}</a>' for sid, n in nav)

tpl = open(sys.argv[3], encoding="utf-8").read()
page = (tpl.replace("{{TITLE}}", html.escape(title))
           .replace("{{LEDE}}", "\n".join(lede))
           .replace("{{BARS}}", bars)
           .replace("{{NAV}}", navhtml)
           .replace("{{BODY}}", "\n".join(rest))
           .replace("{{TOTAL}}", str(total))
           .replace("{{FREE}}", str(free_total))
           .replace("{{SUBJ}}", str(len(stats))))
open(out, "w", encoding="utf-8").write(page)
print(total, free_total, len(stats), [ (s["name"], s["n"]) for s in stats])

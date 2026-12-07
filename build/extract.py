#!/usr/bin/env python3
"""Extract every tool row and each subject's 'where to start' text from report.md into JSON,
then inject it into build/app_template.html to produce index.html.

Usage: python3 build/extract.py report.md build/app_template.html index.html

The build stops with an error (and writes nothing) if a table is malformed, a table sits
outside a known subject, a subject ends up empty, or the template has no data marker.
"""
import html, json, re, sys
from collections import Counter

SUBJECTS = [  # (exact prefix of the report heading, id, short name, spine colour: >= 4.5:1 against white)
    ("Cross-subject hubs", "hubs", "Multi-subject hubs", "#3d4451"),
    ("Mathematics and statistics", "math", "Math & statistics", "#1f4fd8"),
    ("Computer science", "cs", "Computer science", "#6a3fcf"),
    ("Physics", "physics", "Physics", "#c43d28"),
    ("Chemistry", "chem", "Chemistry", "#9a5a00"),
    ("Astronomy and space", "astro", "Astronomy & space", "#25336e"),
    ("Earth science", "earth", "Earth science", "#1c7a8c"),
    ("Engineering and the trades", "eng", "Engineering & trades", "#8a5a2b"),
    ("Biology", "bio", "Biology", "#23762f"),
    ("Anatomy, medicine", "med", "Anatomy & medicine", "#c2365f"),
    ("Neuroscience and psychology", "psych", "Neuroscience & psychology", "#9a3fb0"),
    ("Economics, finance", "econ", "Economics & business", "#0f766e"),
    ("History", "hist", "History", "#7a4b2a"),
    ("Geography, political", "geo", "Geography & civics", "#2b6cb0"),
    ("Languages and linguistics", "lang", "Languages & linguistics", "#ad4612"),
    ("Music", "music", "Music", "#b83280"),
    ("Art, design", "art", "Art, design & film", "#806000"),
    ("Philosophy, logic", "phil", "Philosophy, law & architecture", "#4a5568"),
]

# Report sections that are prose only; a table there would be dropped, so it is an error.
NO_TABLE_SECTIONS = ("How It's Wired", "Most tools load", "Conclusion")

HUBS_PICKS = ("<strong>PhET</strong> is the best first stop for school science and math: free, "
              "research-based simulations you can run in a browser. <strong>Bartosz Ciechanowski</strong>'s "
              "essays explain engines, watches, GPS, cameras and more with dozens of 3D models you drag and turn. "
              "<strong>Nicky Case</strong>'s playable explainers cover game theory, voting and how groups behave, "
              "and <strong>Falstad</strong>'s simulators let you build circuits and watch waves. For data about "
              "the world, try <strong>Our World in Data</strong> and <strong>Gapminder</strong>.")

# A tool is marked "Start here" when its name begins with one of these.
FEATURED = ["PhET Interactive", "Bartosz Ciechanowski", "Nicky Case", "Falstad", "GeoGebra", "Desmos Studio",
            "Mathigon courses", "Immersive Linear", "MIT Mathlets", "Seeing Theory", "VisuAlgo", "Python Tutor",
            "NandGame", "TensorFlow Playground", "Transformer Explainer", "LLM Visualization",
            "Learn Git Branching", "MolView", "ChemTube3D", "Stellarium", "NASA's Eyes", "Universe Sandbox",
            "Ancient Earth", "Tectonic Explorer", "earth.nullschool", "Learn.Genetics", "HHMI BioInteractive",
            "OneZoom", "Neuronify", "Running Reality", "Pink Trombone", "Ableton Learning Synths",
            "Chrome Music Lab"]

# The report compares tools with "How It's Wired"; learners on this page don't know it, so reword.
REWORD = [
    (r"The closest How It's Wired analogues in (\w+) are", r"The best hands-on picks in \1 are"),
    (r"How It's Wired's signature", "the most hands-on format"),
    (r"the closest electrical match to How It's Wired itself", "the best hands-on pick for electricity"),
    (r"is the closest How It's Wired analogue (?:in|for) ([\w ]+?):", r"is the top hands-on pick for \1:"),
    (r"is the closest How It's Wired analogue (?:in|for) ([\w ]+?)\.", r"is the top hands-on pick for \1."),
    (r"is the free, closest match to How It's Wired", "is the best free hands-on pick"),
    (r"The most How It's Wired-like 3D experience", "The most hands-on 3D experience"),
    (r"are the purest How It's Wired equivalents for", "are the best hands-on explainers for"),
    (r"mirrors How It's Wired's own origin", "has appeared alongside them"),
    (r"the closest free browser analogue to How It's Wired for the body", "the best free browser 3D model of the body"),
    (r"is a How It's Wired for", "is a hands-on explainer for"),
    (r"How It's Wired", "hands-on 3D explainers"),
    (r"\(see Hubs\)", "(see Multi-subject hubs)"),
]

class BuildError(Exception):
    pass

def md_to_text(t):
    t = t.replace("\\|", "|").replace("\\*", "*")
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()

def md_to_html(t):
    for a, b in REWORD:
        t = re.sub(a, b, t)
    t = t.replace("\\|", "|").replace("\\*", "\x02")
    t = html.escape(t, quote=False)  # the text (and URLs in it) is escaped once here
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
               lambda m: f'<a href="{m.group(2).replace(chr(34), "&quot;")}" target="_blank" rel="noopener">{m.group(1)}</a>', t)
    t = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", t)  # non-http links: keep the text only
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return t.replace("\x02", "*")

def cells(row):
    row = row.strip().replace("\\|", "\x03")
    return [c.strip().replace("\x03", "\\|") for c in row.strip("|").split("|")]

def gb(n):
    return 0 if n <= 5 else 1 if n <= 8 else 2

def levels(s):
    """Map level text like 'HS–U', 'Gr 3–12', 'K-8+', 'U–research', 'Med', 'All' to buckets 0..4
    (0 elementary, 1 middle, 2 high school, 3 university, 4 graduate/professional)."""
    s = s.replace("—", "–")
    if re.search(r"\ball\b", s, re.I):
        return [0, 1, 2, 3, 4]
    pts = []
    for m in re.finditer(r"K-(\d+)|K-12|Gr\s*(\d+)\s*[–-]\s*(\d+)|Gr\s*(\d+)|\b(MS|HS|U|G|E|Med|K)\b|\b(\d+)\b", s):
        if m.group(1): pts += [0, gb(int(m.group(1)))]
        elif m.group(0) == "K-12": pts += [0, 2]
        elif m.group(2): pts += [gb(int(m.group(2))), gb(int(m.group(3)))]
        elif m.group(4): pts.append(gb(int(m.group(4))))
        elif m.group(5): pts.append({"E": 0, "K": 0, "MS": 1, "HS": 2, "U": 3, "G": 4, "Med": 4}[m.group(5)])
        elif m.group(6) and int(m.group(6)) <= 12 and re.search(r"Gr|–", s): pts.append(gb(int(m.group(6))))
    if re.search(r"adult|trades|diy|general|public", s, re.I): pts += [2, 3]
    if re.search(r"nursing", s, re.I): pts += [3, 4]
    if re.search(r"\b(pro|professional|research|corporate)\b", s, re.I): pts.append(4)
    if not pts:
        return []
    hi = max(pts) + (1 if s.rstrip().endswith("+") else 0)
    return list(range(min(pts), min(hi, 4) + 1))

def cost_bucket(c):
    l = c.lower()
    if not l or re.match(r"(unclear|unknown|varies)", l): return "unknown"
    mixed = re.search(r"paid|premium|\biap\b|in-app|\$|subscri|low cost|membership|pro plan", l)
    if l.startswith("free") or "freemium" in l or "free tier" in l or "free trial" in l or "limited free" in l:
        return "freemium" if (mixed or "freemium" in l or "free tier" in l or "free trial" in l or "limited free" in l) else "free"
    if re.search(r"paid|subscription|\$|licen|institution|quote|purchase|commercial", l):
        return "paid"
    return "unknown"

def platforms(p):
    l = p.lower()
    out = set()
    if "web" in l or "browser" in l: out.add("web")
    if re.search(r"\bios\b|ipad|iphone", l): out.add("ios")
    if "android" in l: out.add("android")
    if re.search(r"desktop|windows|\bmac|linux|steam|\bpc\b", l): out.add("desktop")
    if re.search(r"\bvr\b|quest", l): out.add("vr")
    if re.search(r"\bapps?\b|mobile|tablet|phone", l) and not out & {"ios", "android"}:
        out |= {"ios", "android"}
    return sorted(out)

def status_bucket(s):
    l = s.lower()
    if l.startswith("defunct"): return "dead"
    if l.startswith("frozen"): return "frozen"
    if l.startswith("live"): return "live"
    if l.startswith("unverified"):
        # "Unverified (not checked)" means nobody looked; anything else means the check failed
        return "unverified" if "not checked" in l or l.strip() == "unverified" else "failed"
    if "404" in l or "dead" in l: return "dead"
    if "live" in l: return "live"
    return "unverified"

def build(src, tpl_path, out):
    lines = open(src, encoding="utf-8").read().splitlines()
    tools, picks, seen, problems = [], {"hubs": HUBS_PICKS}, {}, []
    subj, section = None, ""
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"(#{2,3}) (.+)", ln)
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            hit = next((s for s in SUBJECTS if text.startswith(s[0])), None)
            if hit:
                subj = hit[1]
            elif level == 3:
                problems.append(f"report.md:{i+1}: sub-heading '{text}' matches no subject in SUBJECTS")
                subj = None
            else:
                subj = None
            if level == 2: section = text
            i += 1; continue
        if subj and ln.startswith("**Best picks.**"):
            picks[subj] = md_to_html(ln.replace("**Best picks.**", "").strip())
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[-| :]+\|$", lines[i + 1].strip()):
            head = [h.lower() for h in cells(ln)]
            if not subj:
                if not section.startswith(NO_TABLE_SECTIONS):
                    problems.append(f"report.md:{i+1}: table outside any known subject (section '{section}') would be dropped")
                i += 2
                while i < len(lines) and lines[i].startswith("|"): i += 1
                continue
            need = {"url", "level", "cost", "platform", "status"}
            if not need <= set(head) or not ({"topics", "subjects"} & set(head)):
                problems.append(f"report.md:{i+1}: table header {head} is missing one of {sorted(need)} + topics/subjects")
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                r = cells(lines[i])
                if len(r) != len(head):
                    problems.append(f"report.md:{i+1}: row has {len(r)} cells but the header has {len(head)}")
                    r = (r + [""] * len(head))[:len(head)]
                g = lambda k: r[head.index(k)] if k in head else ""
                name = md_to_text(r[0])
                um = re.search(r"https?://[^\s)\]]+", g("url"))
                url = um.group(0).rstrip(".,") if um else ""
                base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "tool"
                seen[base] = seen.get(base, 0) + 1
                tid = base if seen[base] == 1 else f"{base}--{seen[base]}"
                level_raw, cost_raw, plat_raw, st_raw = (md_to_text(g(k)) for k in ("level", "cost", "platform", "status"))
                tools.append({
                    "id": tid, "n": name, "u": url, "s": subj, "t": md_to_text(g("topics") or g("subjects")),
                    "lr": level_raw, "l": levels(level_raw),
                    "cr": cost_raw, "c": cost_bucket(cost_raw),
                    "pr": plat_raw, "p": platforms(plat_raw),
                    "sr": st_raw, "st": status_bucket(st_raw),
                    "f": int(any(name.startswith(k) for k in FEATURED)),
                })
                i += 1
            continue
        i += 1

    per = Counter(t["s"] for t in tools)
    for s in SUBJECTS:
        if not per[s[1]]:
            problems.append(f"subject '{s[1]}' ({s[0]}) has no tools: its heading or table is missing from report.md")
    tpl = open(tpl_path, encoding="utf-8").read()
    if tpl.count("/*DATA*/null") != 1:
        problems.append(f"{tpl_path} must contain the marker /*DATA*/null exactly once (found {tpl.count('/*DATA*/null')})")
    if problems:
        raise BuildError("\n".join(problems))

    subjects = [{"id": s[1], "name": s[2], "color": s[3], "picks": picks.get(s[1], "")} for s in SUBJECTS]
    data = json.dumps({"subjects": subjects, "tools": tools}, ensure_ascii=False, separators=(",", ":"))
    # Safe inside <script>: no "</script", "<!--" or "<script" can form.
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    open(out, "w", encoding="utf-8").write(tpl.replace("/*DATA*/null", data))
    print(f"{len(tools)} tools written to {out}")
    print("per subject:", dict(per))
    print("price:", dict(Counter(t["c"] for t in tools)), "links:", dict(Counter(t["st"] for t in tools)))
    print("start here:", sum(t["f"] for t in tools), "| no level:", sum(1 for t in tools if not t["l"]),
          "| no url:", sum(1 for t in tools if not t["u"]))

if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    try:
        build(*sys.argv[1:4])
    except BuildError as e:
        sys.exit(f"Build stopped, index.html was not written:\n{e}")

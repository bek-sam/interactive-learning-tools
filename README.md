# Hands-on Learning Library

A web page for learners and teachers that lists 514 interactive learning tools (simulators, 3D models, explorable explanations), organized by school subject and university major.

**Use it:** open `index.html` in a browser. The page is one file with all its data built in. It loads the Figtree font from Google Fonts when online and falls back to the system font offline.

- Pick a subject from the bookshelf, search, and filter by level (elementary to graduate), price (free, free + paid, paid), device, and working links.
- "Start here" marks the best tools to begin with, and each subject has a short "Where to start" guide.
- Star tools to build **My list**, then print it as a handout, copy it as text, or copy a share link (`#list=...`). The list is saved in your browser only. Share links work once the page is hosted on a website (for example GitHub Pages); from a local file they only work on your own computer.

**Data:** `report.md` is the full research report (links checked 7 Dec 2026). After editing it, rebuild the page:

```
python3 build/extract.py report.md build/app_template.html index.html
```

The build stops without writing anything if a table is malformed or a subject ends up empty. Tool ids come from tool names, so renaming a tool breaks share links that include it.

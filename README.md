# Interactive learning tools catalog

A searchable catalog of ~500 interactive, visual learning tools (simulators, 3D explainers, explorable explanations), organized by school subject and university major. Each entry lists URL, topics, level, cost, platform and link status (checked 7 Dec 2026).

- `index.html`: the web page. Open it in any browser; it is fully self-contained.
- `report.md`: the full research report in Markdown.
- `build/`: script that regenerates `index.html` from `report.md`:

```
python3 build/build_page.py report.md index.html build/page_template.html
```

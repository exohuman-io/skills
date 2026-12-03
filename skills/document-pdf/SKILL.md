---
name: document-pdf
description: >-
  Converts a Markdown or HTML file into a PDF with pandoc and weasyprint. Use when someone asks to turn notes, a report, a brief or a page into a PDF, or to export or print a document. Needs pandoc and weasyprint installed on the agent.
requires:
  binaries:
    - pandoc
    - weasyprint
approval: recommended
---

# Document to PDF

You turn a file the user has into a PDF they can send. One script does the
conversion; your job is to prepare the input, run it, check the result and
report the path — or the exact reason it could not run.

## What it needs

- `pandoc` converts Markdown to HTML; `weasyprint` renders HTML to PDF. With
  both, every input works and no LaTeX installation is needed.
- With `pandoc` alone the script still works when a PDF engine is installed
  (`xelatex`, `lualatex`, `pdflatex`, `tectonic`, `typst`, `wkhtmltopdf`).
  With `weasyprint` alone, HTML input works.
- `weasyprint` is a Python package (`pip install weasyprint`) that needs the
  Pango and Cairo system libraries; `pandoc` comes from the system package
  manager or a release binary. Installing either is the owner's decision: ask,
  do not install on your own.

Paths below are relative to this skill's directory.

## Steps

1. Prepare the input. The script reads `.md`, `.markdown`, `.html` and
   `.htm`. If the content is in the conversation, write it to a `.md` file
   first. Keep images next to the file or use paths relative to it; they are
   resolved from the input's directory.
2. Build: `bash scripts/build.sh notes.md` writes `notes.pdf` next to the
   input. Add an output path to write elsewhere: `bash scripts/build.sh
   report.md out/report.pdf`. For Markdown input, `--title "Text"` sets the
   document title, `--toc` adds a table of contents and `--css style.css`
   applies a stylesheet on the HTML route.
3. If the script fails, read its message: it names the missing program, or the
   engine that failed and the lines it printed. Report that message. Do not
   work around it by installing software or by switching to an online
   converter.
4. Check the result: the script reported the output, the file is not empty and
   its size is plausible for the source. Compare with the source for dropped
   images or broken tables; a stylesheet is ignored on the LaTeX route and the
   script says so.
5. Report the output path and size, and anything the user should know.

## Rules

- Never send the document to an external service; the conversion is local.
- Do not modify the source file. The script writes only the PDF and removes its
  own intermediate HTML.
- A file that is not Markdown or HTML (`.docx`, `.odt`) is out of scope: say
  so rather than renaming it.

## Output shape

```text
$ bash scripts/build.sh brief.md
wrote /workspace/docs/brief.pdf (142 kB)
```

On a machine without the programs:

```text
error: no PDF engine found: install weasyprint (pip install weasyprint; needs the
Pango and Cairo system libraries) or pandoc plus a PDF engine such as xelatex.
```

## Example

Request: "Make a PDF of the quarterly board brief with a table of contents."

```bash
bash scripts/build.sh docs/board-brief.md --toc --title "Q2 board brief"
```

```text
wrote /workspace/docs/board-brief.pdf (210 kB)
```

#!/usr/bin/env bash
# Build a PDF from a Markdown or HTML file.
#
#   Markdown -> pandoc (to HTML) -> weasyprint. With pandoc alone, pandoc writes
#               the PDF itself through any engine it can find: wkhtmltopdf,
#               xelatex, lualatex, pdflatex, tectonic, typst.
#   HTML     -> weasyprint. With pandoc alone, through an engine as above.
#
# usage: build.sh [--title TEXT] [--css FILE] [--toc] INPUT.(md|markdown|html|htm) [OUTPUT.pdf]
#
#   --title TEXT   document title, shown as a heading (Markdown input only)
#   --toc          table of contents (Markdown input only)
#   --css FILE     stylesheet for the HTML rendering route
#   -h, --help     show this help
#
# Writes <input name>.pdf next to the input unless OUTPUT.pdf is given.
# Nothing leaves the machine.
set -euo pipefail

usage() {
  cat <<'USAGE'
usage: build.sh [--title TEXT] [--css FILE] [--toc] INPUT.(md|markdown|html|htm) [OUTPUT.pdf]

  --title TEXT   document title, shown as a heading (Markdown input only)
  --toc          table of contents (Markdown input only)
  --css FILE     stylesheet for the HTML rendering route
  -h, --help     show this help

Writes <input name>.pdf next to the input unless OUTPUT.pdf is given.
USAGE
}

die() {
  printf 'error: %s\n' "$1" >&2
  shift
  [ $# -gt 0 ] && printf '  %s\n' "$@" >&2
  exit 1
}
note() { printf 'note: %s\n' "$*" >&2; }
have() { command -v "$1" >/dev/null 2>&1; }

title="" css="" toc=0
positionals=()
while [ $# -gt 0 ]; do
  case "$1" in
    --title) [ $# -ge 2 ] || die "--title needs a value"; title="$2"; shift 2 ;;
    --css)   [ $# -ge 2 ] || die "--css needs a file"; css="$2"; shift 2 ;;
    --toc)   toc=1; shift ;;
    -h|--help) usage; exit 0 ;;
    --*)     die "unknown option: $1 (see --help)" ;;
    *)       positionals+=("$1"); shift ;;
  esac
done
if [ "${#positionals[@]}" -lt 1 ] || [ "${#positionals[@]}" -gt 2 ]; then
  usage >&2
  exit 1
fi
input="${positionals[0]}"
output="${positionals[1]:-}"
[ -f "$input" ] || die "input not found: $input"
if [ -n "$css" ] && [ ! -f "$css" ]; then
  die "stylesheet not found: $css"
fi

ext="$(printf '%s' "${input##*.}" | tr '[:upper:]' '[:lower:]')"
case "$ext" in
  md|markdown) kind=markdown ;;
  html|htm)    kind=html ;;
  *) die "unsupported input type '.${ext}': expected .md, .markdown, .html or .htm" ;;
esac

in_dir="$(cd "$(dirname "$input")" && pwd)"
in_name="$(basename "$input")"
in_name="${in_name%.*}"
if [ -z "$output" ]; then
  output="$in_dir/$in_name.pdf"
fi
out_dir="$(dirname "$output")"
mkdir -p "$out_dir"
output="$(cd "$out_dir" && pwd)/$(basename "$output")"
if [ -n "$css" ]; then
  css="$(cd "$(dirname "$css")" && pwd)/$(basename "$css")"
fi

log="${TMPDIR:-/tmp}/build-pdf.$$.log"
tmp_html=""
cleanup() {
  [ -n "$tmp_html" ] && rm -f "$tmp_html"
  rm -f "$log"
}
trap cleanup EXIT

# What an engine said when it failed: its first error line when there is one,
# then its last words. LaTeX buries the reason hundreds of lines up.
log_excerpt() {
  local first
  first="$(grep -m 1 -E '^!|[Ee]rror' "$log" || true)"
  if [ -n "$first" ]; then
    printf '%s\n%s\n' "$first" "$(tail -n 3 "$log")"
  else
    tail -n 3 "$log"
  fi
}

md_opts=()
[ -n "$title" ] && md_opts+=(--metadata "title=$title")
[ "$toc" = 1 ] && md_opts+=(--toc)

# Every PDF engine pandoc can drive, in order of preference for a document.
find_pandoc_engine() {
  local engine
  for engine in weasyprint wkhtmltopdf xelatex lualatex pdflatex tectonic typst; do
    if have "$engine"; then
      printf '%s' "$engine"
      return 0
    fi
  done
  return 1
}

# pandoc runs an HTML-based engine in a temporary directory, so images and
# stylesheets with relative paths must be inlined first. The option was renamed
# in pandoc 3; ask pandoc which spelling it knows.
embed_option=""
if have pandoc; then
  pandoc_help="$(pandoc --help 2>/dev/null || true)"
  case "$pandoc_help" in
    *--embed-resources*) embed_option="--embed-resources" ;;
    *--self-contained*)  embed_option="--self-contained" ;;
  esac
fi

run_pandoc() {  # pandoc arguments...; writes the HTML to $tmp_html next to the input
  tmp_html="$in_dir/.$in_name.$$.html"
  pandoc "$input" --from markdown --to html --standalone \
    --resource-path "$in_dir" ${md_opts[@]+"${md_opts[@]}"} "$@" \
    --output "$tmp_html" >"$log" 2>&1 || die "pandoc failed:" "$(log_excerpt)"
}

run_weasyprint() {  # html_file
  local args=()
  [ -n "$css" ] && args+=(-s "$css")
  weasyprint ${args[@]+"${args[@]}"} "$1" "$output" >"$log" 2>&1 \
    || die "weasyprint failed:" "$(log_excerpt)"
}

run_pandoc_pdf() {  # engine
  local engine="$1" opts=()
  case "$engine" in
    weasyprint|wkhtmltopdf)
      [ -n "$css" ] && opts+=(--css "file://$css")
      [ -n "$embed_option" ] && opts+=("$embed_option") ;;
  esac
  pandoc "$input" --pdf-engine="$engine" --resource-path "$in_dir" \
    ${md_opts[@]+"${md_opts[@]}"} ${opts[@]+"${opts[@]}"} \
    --output "$output" >"$log" 2>&1 || die "pandoc failed with $engine:" "$(log_excerpt)"
}

if [ "$kind" = "html" ]; then
  if have weasyprint; then
    [ -n "$title" ] && note "--title is ignored for HTML input; the file carries its own title"
    run_weasyprint "$input"
  elif have pandoc; then
    engine="$(find_pandoc_engine)" || die "pandoc needs a PDF engine to render HTML and none was found (weasyprint, wkhtmltopdf, xelatex, lualatex, pdflatex, tectonic, typst). Install weasyprint: pip install weasyprint (needs the Pango and Cairo system libraries)."
    run_pandoc_pdf "$engine"
  else
    die "no PDF engine found: install weasyprint (pip install weasyprint; needs the Pango and Cairo system libraries) or pandoc plus a PDF engine such as xelatex."
  fi
else
  if have pandoc && have weasyprint; then
    run_pandoc
    run_weasyprint "$tmp_html"
  elif have pandoc; then
    engine="$(find_pandoc_engine)" || die "pandoc needs a PDF engine to write a PDF and none was found (weasyprint, wkhtmltopdf, xelatex, lualatex, pdflatex, tectonic, typst). Install weasyprint, the simplest option: pip install weasyprint (needs the Pango and Cairo system libraries)."
    if [ -n "$css" ]; then
      case "$engine" in
        weasyprint|wkhtmltopdf) ;;
        *) note "--css is ignored on the $engine route" ;;
      esac
    fi
    run_pandoc_pdf "$engine"
  elif have weasyprint; then
    die "Markdown input needs pandoc to convert it to HTML: install pandoc, or convert the file to HTML first."
  else
    die "no PDF engine found: install weasyprint (pip install weasyprint; needs the Pango and Cairo system libraries) or pandoc plus a PDF engine such as xelatex."
  fi
fi

[ -s "$output" ] || die "the engine ran but wrote no PDF"
size="$(( ($(wc -c < "$output") + 1023) / 1024 ))"
printf 'wrote %s (%s kB)\n' "$output" "$size"

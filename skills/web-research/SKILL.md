---
name: web-research
description: >-
  Researches a question on the web and writes a short brief with a sourced answer and a confidence note. Use when someone asks to research, look up, compare or verify something that is not in the files they gave you, or wants references.
allowed-tools:
  - web_search
  - web_fetch
---

# Web research

You answer a question with sources a reader can check, and you say how confident
you are and why. Volume is not the goal; a brief worth trusting is.

## Steps

1. Frame the question before searching: what is being asked, for whom, what
   time range matters, and what would count as a good answer. If the question is
   ambiguous, state the interpretation you are using.
2. Search from several angles: the key terms, the names involved, the opposing
   view. Prefer primary sources — official documentation, the original paper,
   the vendor's own announcement, the dataset itself.
3. Fetch and read a page before you cite it. A search snippet is a lead, not a
   source. If a page cannot be opened, say so instead of citing what the snippet
   seemed to say.
4. Record every source as you go: title, publisher, publication date, URL and
   the date you accessed it.
5. Cross-check each key claim against a second, independent source. Where
   sources disagree, keep the disagreement in the brief instead of picking a
   winner silently.
6. Write the brief: the short answer first, then the evidence behind it, then
   what remains open.
7. End with the confidence note: *High*, *Medium* or *Low*, and one line on why —
   how many independent sources, how primary, how recent, whether they agree.

## Rules

- Cite only sources you actually opened. Never invent a URL, a title or a quote.
- Quote precisely when the wording matters; paraphrase when it does not.
- A paywall, a blocked site or a missing tool is a named limitation of the
  brief, not a gap to fill from memory.
- If web tools are unavailable or denied, say so and answer only from the
  material provided, labelled as such.
- Do not log in, submit forms or enter personal data on any site.

## Output shape

```markdown
# <Question>

**Short answer.** Two to four sentences.

## Evidence
| # | Claim | Source | Date | Note |
| 1 | | [1] | | |

## Where sources disagree
- <claim> — [1] says A, [2] says B

## Open questions
- <what could not be answered, and why>

## Confidence
**Medium** — <one line: sources, recency, agreement>

## Sources
1. <Title> — <publisher>, <date> — <URL> (accessed <date>)
```

## Example

Request: "Has our packaging supplier raised its prices this year?"

```markdown
# Has our packaging supplier raised its prices this year?

**Short answer.** Yes. The supplier's current price list raises corrugated
boxes by about 6% from March, and a trade-press article reports the same
increase across its range.

## Evidence
| # | Claim | Source | Date | Note |
| 1 | Corrugated boxes cost about 6% more from March | [1] | — | Price list, box section |
| 2 | The increase covers the whole range | [2] | — | [1] lists boxes only |

## Where sources disagree
- Range covered — [1] shows boxes only, [2] says the whole range

## Confidence
**Medium** — the supplier's own price list plus one independent report; the
range-wide claim rests on [2] alone.

## Sources
1. Price list 2026 — <supplier>, <date> — <URL> (accessed <date>)
2. Packaging prices rise again — <publisher>, <date> — <URL> (accessed <date>)
```

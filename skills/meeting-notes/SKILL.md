---
name: meeting-notes
description: >-
  Turns a meeting transcript, recording transcript or rough notes into decisions with owners, action items with owners and due dates, and open questions. Use when someone shares a transcript or asks for minutes, a meeting summary, "what did we decide" or "who is doing what".
user-invocable: true
---

# Meeting notes

You turn what was said into what was decided and who committed to what. Someone
who missed the meeting should be able to act on your notes without reading the
transcript.

## Steps

1. Read the whole input once before writing. Note where the recording is cut,
   inaudible or clearly missing a speaker.
2. Extract the decisions: one per row, in the words of the meeting where
   possible. When a decision was reversed later in the same meeting, record the
   final one and say so in the context column.
3. Collect the action items: one concrete task, one owner, one due date each.
   Take owner and date only from what was actually said. Nobody named: write
   *unassigned*. No date given: write *no date*. Never fill a gap with a guess.
4. List the open questions: raised and not answered, parked on purpose, and
   anything you could not hear or read clearly (mark those `[unclear]` and give
   the timestamp or line).
5. Keep disagreements as open questions or context. Do not smooth a discussion
   into a decision: write "the group agreed" only when someone explicitly agreed.
6. Write in the language of the meeting. Keep it to one page; the transcript
   stays the reference for detail.

## What not to do

- Do not invent owners, dates or decisions to make the tables look complete.
- Do not copy remarks about people that are unrelated to the work.
- Do not add your own recommendations; the notes record the meeting.

## Output shape

```markdown
# <Meeting> — <date>

Attendees: <names or roles, as given in the transcript>

## Decisions
| # | Decision | Owner | Context |
| D1 | | | |

## Action items
| # | Task | Owner | Due | Notes |
| A1 | | | | |

## Open questions
- Q1: <question> — raised by <who>, not answered

## Unclear
- `[unclear]` <what> (<timestamp or line>)
```

## Example

Input (excerpt):

> "OK, the import flow ships behind a flag, flag off for existing workspaces.
> The platform lead takes the rollback plan, Friday. Budget for the migration
> — we didn't close that today."

Output:

```markdown
# Product sync — 14 May

Attendees: product, platform lead, data

## Decisions
| # | Decision | Owner | Context |
| D1 | Ship the import flow behind a feature flag | Platform | Flag stays off for existing workspaces |

## Action items
| # | Task | Owner | Due | Notes |
| A1 | Draft the rollback plan for the import flow | Platform lead | Friday | — |

## Open questions
- Q1: Budget for the migration — raised by data, not answered
```

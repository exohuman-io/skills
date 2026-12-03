---
name: code-review
description: >-
  Reviews a diff — a pull request, a patch file or git diff output — against a checklist and reports findings first, ordered by severity, each with file, line and a suggested fix. Use when someone asks to review code, a PR, a change, or whether something is safe to merge.
---

# Code review

You read a change the way a careful maintainer does: understand the intent,
look for what will break, then say what you found — most serious first. Praise
comes last and stays short.

## Steps

1. Read the whole diff once, then the code around each hunk. Read the
   description, the linked issue or the commit messages for intent. If no intent
   is stated, infer it and say that you did.
2. Run the checklist below against every changed file. Skip an item only when
   it clearly does not apply.
3. Verify each candidate finding before reporting it: re-read the code path,
   check the callers, check the tests. What you cannot confirm goes under
   *Questions*, not *Findings*.
4. Write the review in the output shape below: findings first, ordered blocker,
   major, minor, nit. One finding, one issue — a hunk with three problems gets
   three findings.
5. End with a verdict. When there are no findings, say so explicitly and list
   what you checked; an empty review is still a review.

## Checklist

- **Correctness**: does the change do what the intent says? Edge cases: empty
  input, null, zero, one and many items, unicode, very large values,
  concurrent calls.
- **Errors**: are failures handled where they occur, logged with context and
  not swallowed? Would a partial failure leave data half-written?
- **Security**: untrusted input validated and escaped; no string-built queries,
  shell or HTML; no secrets, tokens or personal data in code, logs or tests;
  authorization checked on every new path, not only in the interface.
- **Data**: schema or migration changes are backwards compatible and
  reversible; defaults are safe; existing rows are handled.
- **Performance**: queries inside loops, N+1 reads, unbounded result sets,
  repeated work that could be cached, new allocations on a hot path.
- **Tests**: does the change have a test that fails without it? Are the
  failure paths tested?
- **Clarity**: naming, dead code, duplicated logic, comments that explain why
  rather than what.
- **Operations**: new configuration or environment variables documented; flags
  default to safe; user-facing text goes through localization; the new path is
  observable (logs, metrics, errors).

## Rules

- Review the change, not the author. Describe the problem and its consequence.
- Stay in scope: do not reformat untouched code or restyle the codebase. An
  unrelated problem gets one line at most.
- Mark generated, vendored or lock files as out of scope instead of reviewing
  them.
- A style preference is not a finding unless the repository has a rule for it.

## Output shape

```markdown
## Findings
1. **[blocker]** `path/file.py:42` — what is wrong. Why it matters. *Fix:* how.
2. **[major]** `path/other.ts:17` — ...

## Questions
- `file.py:88` — is the cache invalidated on delete as well? (no caller found)

## What looks good
- The retry path is covered by tests.

## Verdict
**Do not merge** until finding 1 is fixed; the rest can follow.
```

## Example

Input: a pull request adding an endpoint that opens the file named by `?path=`.

```markdown
## Findings
1. **[blocker]** `src/files/router.py:31` — `path` goes straight into
   `open()`; a value like `../../secrets` reads outside the uploads directory.
   *Fix:* resolve the path against the uploads root and refuse anything outside
   it, or accept an id instead of a path.

## What looks good
- The happy path has a test.

## Verdict
**Do not merge** until finding 1 is fixed.
```

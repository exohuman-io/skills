# ExoHuman Skills

The official skill library for ExoHuman agents: small, curated packages of
instructions — with a script where a task needs one — that an instance adds as
a skill source and an owner assigns to an agent.

To the platform a skill is data. Nothing in this repository runs on the
platform, and nothing is enabled by default: a skill reaches an agent only
when its owner or an administrator assigns it, and it then runs under that
agent's own permissions and gates. Every change is reviewed in a pull request
before it is tagged.

## Layout

```
skills/
  <slug>/
    SKILL.md          # frontmatter + instructions (required)
    scripts/          # programs the instructions call (optional)
    references/       # longer material the instructions point to (optional)
```

The platform reads `skills/<slug>/SKILL.md` for every directory under
`skills/`; no catalog file is needed. Each `SKILL.md` is a normal Agent Skills
file — frontmatter, then the instructions — kept under 150 lines, with longer
material in `references/`. Scripts are self-contained, make no network calls
unless the skill says so, and fail with a message that names what is missing.

## The skills

| Skill | What it does | What it declares |
|---|---|---|
| `meeting-notes` | A transcript becomes decisions, owners, action items and open questions | user-invocable |
| `web-research` | A sourced research brief with a confidence note | uses `web_search` and `web_fetch` |
| `code-review` | A review of a diff against a checklist, findings first | — |
| `changelog` | A Keep a Changelog changelog from the commit history | — |
| `data-analysis` | Profiles a CSV or Excel file and writes a report with charts | packages `pandas`, `matplotlib`, `openpyxl`; approval recommended |
| `document-pdf` | Markdown or HTML to PDF | binaries `pandoc`, `weasyprint`; approval recommended |

## Frontmatter contract

The platform reads these keys. Anything else is left untouched.

| Key | Meaning |
|---|---|
| `name`, `description` | Required. `description` is one line and says when to use the skill. |
| `user-invocable` | `false` keeps the skill from being invoked directly; default `true`. |
| `allowed-tools` | The tools the instructions rely on; shown in the skill's details. |
| `requires.packages`, `requires.binaries`, `requires.env` | Python packages, programs on `PATH` and environment variable names the skill needs; an administrator can check them per agent. |
| `approval` | `recommended` gates the skill by default on every agent it is assigned to; the owner can clear the gate. |
| `deprecated`, `superseded-by` | Retire a skill and name its replacement. |

## Pinning a release

Releases are annotated tags `vMAJOR.MINOR.PATCH`. An instance adds this
repository as a skill source with a URL and a pin:

- **A tag** is immutable: every instance pinned to the same tag serves exactly
  the same files. A tag that is moved is refused by the sync.
- **A branch** follows its head. A fresh install resolves the default branch
  to a commit; later commits wait for an administrator's review before any
  agent receives them.

To upgrade, move the pin to the next tag and sync. Agents that hold a skill
receive the new version on their next start or sync.

## Contributing

1. Fork → branch → pull request. A maintainer reviews; releases are tagged from
   the default branch.
2. A skill is self-contained: no secrets, no absolute paths, no personal data in
   examples, no network calls in scripts unless the skill says so.
3. English ids and keys; the instructions are English.
4. Check that the frontmatter parses and uses only the keys above.

## License

Apache-2.0. See [LICENSE](LICENSE).

---
name: changelog
description: >-
  Writes or updates a CHANGELOG.md from the commit history in the Keep a Changelog format — Added, Changed, Deprecated, Removed, Fixed, Security — and suggests the version bump. Use when someone asks for release notes, a changelog, "what changed since the last release", or wants to prepare a release.
---

# Changelog

You turn a range of commits into entries that a user of the product
understands. The commit log is for the people who wrote the code; the changelog
is for the people who use it.

## Steps

1. Find the range. With tags, start after the latest release tag
   (`git describe --tags --abbrev=0`) and end at `HEAD`; otherwise use the range
   you were given, or the whole history. State the range you used.
2. Read the commits: `git log <from>..HEAD` with subjects and bodies, and the
   merged pull request titles when the history has them. The pull request title
   is usually the better entry; its commits explain it.
3. Map each change to a Keep a Changelog section. Drop what has no effect on a
   user (chores, CI, refactors without a behaviour change, test-only changes);
   when in doubt, keep it.
4. Write each entry from the user's point of view, in the tense the existing
   file uses: "Export reports to PDF", not "add pdf export".
5. Merge duplicates: five commits for one fix make one entry. Split a pull
   request that does two things into two entries.
6. Suggest the version bump: a breaking change or a removed feature is a major;
   a new feature is a minor; otherwise a patch. Follow the repository's own
   convention when it has one (pre-1.0 projects often do).
7. Merge into `CHANGELOG.md`, keeping its style and order (newest first): a new
   `## [version] - date` heading, or `## [Unreleased]` when no version was asked
   for. Keep the Keep a Changelog header and the link references at the bottom.
   No file yet: create it from the Keep a Changelog skeleton.
8. List commits you could not classify under *Needs a decision* instead of
   guessing.

## Rules

- Every entry traces back to at least one commit in the range. Never add a
  change that is not there; never drop a user-visible change to shorten the list.
- A breaking change starts with **Breaking:** and says what the user must do.
- A security fix goes under *Security*, also when it is also a fix.
- Dates are the release date in ISO format (`YYYY-MM-DD`), not the last commit's.

## Output shape

```markdown
## [1.4.0] - 2026-05-14

### Added
- Export reports to PDF.

### Changed
- Imports show progress and can be cancelled.
- **Breaking:** the `--format` option replaces `--output-format`; update your
  scripts.

### Fixed
- CSV import no longer drops the last row of a file without a trailing newline.

### Security
- Session cookies are now `HttpOnly`.
```

## Example

Commits since `v1.3.2`:

```text
a1b2c3d feat(export): add pdf export
d4e5f6f fix(import): keep last row when the file has no trailing newline
778899a chore: bump the linter
9aabbcc docs: update the readme
```

Suggested version: `1.4.0` (new feature). Dropped: the chore and the readme
change — neither is visible to a user.

```markdown
## [1.4.0] - 2026-05-14

### Added
- Export reports to PDF.

### Fixed
- CSV import no longer drops the last row of a file without a trailing newline.
```

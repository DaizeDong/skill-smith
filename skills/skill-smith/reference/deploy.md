# Deployment and publication

Deploy the source as the live skill and publish the repository only within the caller's existing
authorization. Substitute the correct paths and account names. Run the helper commands below
from `skills/skill-smith` in the source checkout.

## Local Deployment

Keep the source in your skills-source directory and link it into `~/.claude/skills/<name>` so the
live skill and the source are the same files (edits flow both ways).

PowerShell (Windows):

```powershell
New-Item -ItemType Junction `
  -Path   "$HOME\.claude\skills\<name>" `
  -Target "<your-skills-source>\<repo>\skills\<name>"   # plugin-style: <repo>/skills/<name>
# root-skill style (SKILL.md at the repo root): target the repo root instead.
```

macOS / Linux:

```bash
ln -s <your-skills-source>/<repo>/skills/<name> ~/.claude/skills/<name>
```

- **Pitfall (Windows):** do NOT create the junction via git-bash `cmd //c mklink /J`, MSYS mangles
  `//c` into an interactive cmd that hangs. Use PowerShell `New-Item -ItemType Junction`.
- Before linking, list the repo's `skills/` to confirm the real skill name(s), don't trust memory.
- If you keep a daily skill-sync script, add the repo to its list so it stays current.

## GitHub Publish

```bash
gh repo create <gh-user>/<repo> --public
git remote add origin git@github.com:<gh-user>/<repo>.git   # or your own SSH host alias
git push -u origin main
```

If you maintain more than one GitHub identity, switch to the publishing account first
(`gh auth switch -u <account>`) and switch back afterward. Commit under the matching name/email.

### Required Remote Metadata

Git push does not configure GitHub topics, description or homepage. After publication, set the
required metadata and verify it:

```bash
# (1) set remote topics (base-9 + domain) + description + homepage, from the repo's own plugin.json
python scripts/set_repo_metadata.py <path-to-repo>
#     --dry-run first to preview; idempotent (PUT replaces the whole topic set); re-runnable.

# (2) verify it actually landed on the remote
python scripts/check_remote_conformance.py <path-to-repo>     # must PASS
```

`set_repo_metadata.py` derives owner/repo from `plugin.json` homepage, the **base-9** topics
(`claude-code claude-plugin claude-skill claude ai ai-agent agent llm skill`) plus domain topics from
`plugin.json` keywords (dropping the trailing `skill` and any base-9 dups), the one-line description
from `plugin.json` description, and homepage = `github.com/<owner>/<repo>`.
Override with `--owner/--repo/--description/--topics/--homepage` if needed.

## Post-Deploy Verification

- `python scripts/check_conformance.py <path-to-repo>` passes locally, and
  `python scripts/check_remote_conformance.py <path-to-repo>` passes against GitHub. Missing `gh`,
  authentication or connectivity is an explicit SKIP; rerun before reporting deployment complete.
- Reload Claude (or `/mcp`) so a new skill or MCP server is picked up, and confirm the junction
  resolves to the source files.
- Run the skill once through the installed alias, not the worktree.

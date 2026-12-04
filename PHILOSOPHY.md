# skill-smith Design Philosophy

skill-smith optimizes for skill repositories that stay true after the session that created them.
A file earns its place by doing work for a named reader and by having a process that fixes it when
it goes wrong. Variety is cheap to offer and expensive to keep, so skill-smith offers a broad
catalog and puts its discipline on each selection.

## What It Will Not Trade Away

- Real data never enters a public repository, and no account is linked to another in public.
- No placeholder is written: every file states true content about the implemented skill.
- A skill is accepted only after one real use produces its intended result.

## Boundaries

skill-smith creates new skills, alone or in batches, and owns the repository layout they follow
([repo-layout.md](skills/skill-smith/reference/repo-layout.md)). Repairs and improvements of existing
skills go to self-evolve; the search for ready-made skills goes to market-intel. It is not an
evaluation harness, a marketplace or a repair loop.

## Principles

### Research Before Drafting

A generated draft looks complete while repeating failures others already found, and an outline is
easy to mistake for knowledge. Research into alternatives, methods and failure modes comes first,
even when a generator could draft immediately. Rejected alternative: generator-first drafting with
research added afterwards, which anchors the skill on the draft instead of the problem.

### One Real Use Is the Acceptance

Structural checks pass on skills that do not work, and elaborate evaluation suites cost more than
they proved: their verdicts rarely went beyond what one real run already showed. Acceptance is one
real use that produces the intended result, plus a clean conformance check. Rejected alternatives:
a structural pass alone, and multi-stage measured-lift gates with independent reviewers.

### Selection, Not Reduction

A fixed minimal file set deleted documents readers needed (the rationale, the roadmap, setup and
data guides); a fixed full template creates files nobody keeps current. The artifact catalog stays
broad, each repository selects what its facts and readers call for, and the selection is recorded
in one place so it can be revisited. Rejected alternatives: a single minimal layout for every skill,
and a single maximal template.

### Every Artifact Has a Consumer, an Owner Process and One Home

A document without a reader is waste, and one without a named step that fixes it rots into
something worse than nothing. Each artifact names who reads it, the event that makes it wrong with
the step that fixes it, and the single place its fact lives; a second copy is generated or linked.
Rejected alternative: registers, freshness scores or age thresholds, which measure touching a file
rather than its truth.

### Facts Before Files

A contract or guide written before its fact exists in code is a placeholder that later passes for
truth. Each fact-driven artifact is written in the change that makes its fact true; until then the
gap is recorded as pending with the missing input named. Rejected alternative: scaffolding headings
and empty contracts to be filled later.

### Removal Needs Evidence

Absence from a profile or a thin selection is not proof that a document is useless; deleting on
that basis is how needed documents were lost. An artifact goes only when its retire condition is
observed. Rejected alternative: pruning whatever the current selection does not list.

### Releases Run Through One Tool

Hand-kept ledgers drift: an Unreleased section collects claims nobody reconciles, and version sites
disagree. `bump_version.py` writes the version sites, the CHANGELOG section from the author's notes
and the ROADMAP removals, then commits and tags. Rejected alternative: editing release files by hand.

### One Job per Skill Within a Shared Budget

Skill descriptions share the host's limited listing, and overlapping descriptions route requests to
the wrong skill. A skill has one job and at most three modules, and its description states only
trigger conditions measured against the whole library. Rejected alternative: broad multi-purpose
skills whose descriptions crowd out others.

### Private Data Has a Private Home

Real runtime output is a person's history; a public repository leaks it even when no scanner can see
a name in it. DATA lives only in a private companion resolved from outside the repository, writers
fail when it is missing, and public examples are generated synthetic records. Rejected alternative:
an in-repository fallback for convenience, which is exactly how real data leaked before.

### Configuration Is Defined Before It Is Filled

Documenting configuration as the owner's files happened to look made every other user copy one
person's complex, inconsistent layout, and let a skill quietly write back into its own settings. Each
skill declares the configuration it accepts in one JSON schema derived from its capabilities, with
defaults only where the product can safely choose; CONFIG.md and the loader are generated from that
schema, real configs move to it through versioned migrations, and only the owner writes config while
anything the skill learns is DATA. Rejected alternative: describing the files that exist, which turns
an accident of one installation into the contract.

### Storage Is a Tree Designed From the Skill

A companion layout traced from the files one owner happened to have grows a path pattern for every
special case and has no top. Each skill instead declares one `layout.json` tree derived from the
operations it promises: config, secrets and data in the companion, orphan branches for what must
never roll back, and a local root for what may be lost, with a description on every node and an
address that code asks for. Existing companions are rewritten into the tree by migrations, never the
reverse. Rejected alternative: a flat list of patterns fitted to an existing companion, which keeps
every accident and explains none.

### English Base, Creator Language Beside It

A short Chinese card next to an English README let the creator's own language quietly fall away,
and readers in that language got a stub. English stays the base every tool and contributor can
read, and when the creator writes another language the README (plus the few pairable documents a
repository chooses) has a full, natural copy in it, with a switcher on both. The generated blocks
render in both languages and a printout notes a commit that edits one language only, so the pair
costs one edit, not a second maintenance job. Rejected alternative: machine-literal translations or
an English-only fleet, which either read badly or drop the creator's readers.

### Printouts, Not New Gates

Each added gate slowed every change while its failures were mostly noise; the privacy hooks are the
one gate that pays for itself. Staleness appears only as printouts for the author and in the
existing daily digest, and nothing new blocks. Rejected alternative: freshness checks and test
suites added to keep documents current.

### Provenance Only Where It Belongs

The skill-smith mark links a repository to its maker's account, so it appears only in repositories
on that account that the owner's attribution list names, and an unreadable list removes it rather
than guessing; repositories on other accounts never mention skill-smith. Rejected alternative:
marking every repository built with it.

### Delegate Existing Engines

Research, model calls and iteration already have maintained implementations (market-intel,
llmcall, self-evolve). skill-smith owns the handoffs, the layout and acceptance, not copies of
those engines. Rejected alternative: reimplementing them inside skill-smith, which doubles upkeep.

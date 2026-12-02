# Step 4: Write SKILL.md and Tune the Description

## The Body

- SKILL.md holds the invariants, the step table and the load condition of each reference
  ([repo-layout.md](repo-layout.md) section 5.2). Short procedures stay in it.
- `check_conformance.py` warns above 12,000 characters and fails above 16,000. Material moves to
  `reference/<step>.md` only when it has its own load condition, never for length alone.
- Every relative path SKILL.md names resolves against the skill directory or the repository root.
- State the rule in the present tense. History belongs only in released CHANGELOG sections.
- One job and at most three modules; broader work becomes a batch ([batch.md](batch.md)).

## The Description

The `description` decides activation. It states only trigger conditions, in at most 180 characters.

**Six-lens review.** Rewrite it through each lens:

1. *Gist*: would a stranger know what it does from this line alone?
2. *Name and description*: do they reinforce rather than repeat each other?
3. *False positives and negatives*: list three queries it must fire on and three it must not; does
   the wording separate them?
4. *Focus*: too narrow (misses real variants) or too broad (fires on everything)?
5. *Scan*: readable at a glance, no jargon wall.
6. *Every word earns its place*: cut anything that does not change when it fires.

**Measured check.** Run the positive and negative queries through the installed `llmcall` interface
with its current policy and confirm the skill fires on the first set and not on the second. Keep a
few queries aside that you did not tune on, and test the final description on them once. Queries
and results are private; keep them only if someone will rerun them.

# Step 0: Research First

Research comes before design. Comparing a new skill with existing work needs current references,
their documented limits and a concrete way to tell whether the new skill helps.

## Scope

Delegate research to `market-intel` at **deep** scale, or **exhaustive** for a flagship skill. Cover
reference implementations, relevant methods, competing tools, known failure modes and how the field
judges usefulness:

- `ready-skills`: existing skills and plugins to compare against.
- `mcp-ecosystem` in Discovery, plus GitHub: related tools and repositories.
- `frontier-research`: papers and methods that can inform the design.
- `x-twitter` and `reddit-community` (HN/Reddit): practitioner reports and failures.

If `market-intel` is unavailable, use the available `deep-research` harness and say so. An
unavailable capability stays a stated gap; a generated outline is not research.

## Brief

Write a one-page brief for the rest of the workflow:

1. **Alternatives:** the strongest 1 to 3, what they do well and the weakness the new skill addresses.
2. **Methods:** the designs or methods to reuse, with sources.
3. **Failure modes:** documented risks (non-triggering, description truncation, activation without
   task improvement, overlapping scope, prompt injection) and the design requirement each implies.
   Cite each observation; an uncited rate is context, not a measurement.
4. **Real use:** the concrete task that will prove the skill works (Step 5).
5. **Scope:** one job. Two or more jobs become a batch under [batch.md](batch.md).

The brief is a private record: keep it in the skill's PRIVATE companion under a dated path when
someone will read it again, otherwise discard it after the skill ships. Nothing from it is copied
into the public repository; current rationale goes into SKILL.md as invariants.

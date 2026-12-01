# Batch Creation and the Library Budget

Read this when the brief names two or more jobs or the request is a series of skills.

A batch shares the host's description budget with the installed library. Descriptions the host
drops from its listing cannot trigger, so admitting a batch needs a current measurement of the whole
library and an explicit decision for every candidate that does not fit. Use the current captured
listing, not a historical capacity figure.

## Procedure

1. Run Steps 2 to 5 for each candidate independently; candidates can run in parallel.
2. Measure the whole library once with all accepted candidates: `python scripts/budget_check.py`.
3. Rank candidates by how much their real use helped; admit in that order while the budget fits.
4. For the remainder, merge related skills, tighten descriptions, or defer them with a stated reason.
   A required removal of an existing skill is a decision for the owner, reported as BLOCKED with its
   projected saving, never as a passed budget.
5. Run `python scripts/dedup_check.py` across the admitted set and the existing library.

## Output

The admitted set with install state, the ranking, and the deferred list with reasons (over budget,
low value, merged).

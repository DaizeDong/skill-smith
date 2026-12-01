# Step 2: Draft Through a Generator

Pick an available generator for the input the brief identified, or author the skill by hand when it
is small.

| Input | Generator | Notes |
|---|---|---|
| A repeated task or fuzzy intent | Official `skill-creator` (anthropics/skills) interview | Single skill, human in the loop; bundled with Claude Code |
| A docs site, GitHub repository or PDF corpus | Skill_Seekers (`pip install skill-seekers`) | Generates from knowledge sources, not from a task spec; needs an LLM key |
| Your own git history or session patterns | affaan-m/ECC `/skill-create`, `/learn`, `/evolve` | Verify its claims independently before relying on it |
| A strong SKILL.md structure to copy | lexler/skill-factory (six-lens method) | Use the documented method without running it |

Whatever the generator, move its output into the minimal scaffold (Step 3), keep only what a step
uses, and rewrite the description in Step 4. Do not use `Romanescu11/hermes-skill-factory`: its
platform is outside this workflow and its implementation is unverified. Generator output is a draft;
research (Step 0) and the real use (Step 5) still apply.

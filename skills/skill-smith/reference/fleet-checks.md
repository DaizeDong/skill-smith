# Fleet Checks

Read this when running `scripts/fleet_check.py`, reading its report, or changing the daily task.

`scripts/fleet_check.py` checks skill junctions, local conformance (`check_conformance.py` on every
repository with `.claude-plugin/plugin.json`), the whole-library description budget and every remote
default-branch workflow. It is read-only and repairs nothing. Scaffold metadata validation requires
PyYAML.

The report is DATA. It is written through the shared companion resolver, inside a versioned
companion and outside the tool repository; the companion's `.githooks` shims enforce PRIVATE
publication at commit time. `--no-status` prints to the console only. `--offline` reports remote rows
as unobserved, never as passed. Quote the full verdict with its coverage fraction.

The daily run is the `SkillSmithFleetCheck` task declared in `automation/tasks.json`.
`scripts/fleet-verdict.ps1` is the PowerShell reader of the report (`Get-FleetVerdict`,
`Format-FleetVerdictBlock`) that digests such as the background-task-core health monitor dot-source;
it finds `fleet_check.py` beside itself.

Remote identity checks support GitHub URLs and static SSH aliases proven by the local SSH config;
other hosts stay unknown. Git inspection failures stay visible in inventory coverage. The workflow
check reads every workflow on each remote default branch and distinguishes recorded execution from
a zero-step or no-runner failure.

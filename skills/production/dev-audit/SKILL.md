---
name: dev-audit
description: Independent production-readiness audit of software against the 104-point standard. Fixes BLOCKER/HIGH problems the change caused, re-audits, then offers to fix the rest. Usage /dev-audit [deep] [changes | project | path] [notes].
argument-hint: "[deep] [changes | project | path or feature] [notes]"
disable-model-invocation: true
allowed-tools: Bash(head *), Bash(tail *)
---

# Development Audit

The user typed /dev-audit. You coordinate; a fresh `dev-auditor` agent does the reviewing. You never review the work yourself, and you never soften what it reports.

## 1. Scope
Decide what to audit from the request (`$ARGUMENTS`) and the conversation:
- **changes** — the default when the repository has uncommitted changes: that uncommitted work, or the commits or feature the user names;
- **project** — the whole project, only when the user says so;
- a path or feature the user names;
- the word **deep** anywhere in the request → step 4.

If nothing is named and there are no uncommitted changes, or the folder holds several projects, ask in one line what to audit (for example: the last commit, a path, or the whole project) and wait — a whole-project audit takes long and uses a lot of usage.

Write a short scope note: what to audit, what the change is for, and decisions the user made that the auditor should respect. Facts only — never argue that the code is correct.

**Numbering.** A finding number is never used twice in a project. Search the project's issues log and its archive once for the highest `F<number>` (unsure → take the higher one); the first auditor's prompt says "number findings from F<next>" — F1 when there is no log.

## 2. Launch the auditor
Use the Agent tool with subagent type `dev-auditor`, a new agent every time (never resume or message an earlier one), and wait for its result. Prompt: the scope note and the numbering line. On re-audits and second passes, add "round N — recheck F…" and the previous report's open findings (every finding not yet resolved or rejected, pre-existing ones included).

**Nothing gets lost.** Every finding ID ever reported must appear in each later report: still open, resolved or rejected with a reason. If one is missing, launch a fresh auditor once more naming it; if it is still missing, add it to the final report yourself under "Carried over (not re-checked)" — and a carried BLOCKER or HIGH that counts toward the verdict keeps it at NOT READY.

Its report's first line must quote the first and last lines of the standard (a basic check that it read the file through to the end):
Loaded: !`head -n 1 ~/.claude/dev-standard/STANDARD.md` … !`tail -n 1 ~/.claude/dev-standard/STANDARD.md`

If it doesn't, the auditor did not read the standard: launch a fresh one once more, and if that also fails, tell the user the audit could not load its standard. If an auditor fails or returns no report (an error, a usage limit), say so plainly — what finished and what didn't — and never present a partial audit as complete.

**Second pass.** When the latest report has no BLOCKER or HIGH caused by the change, launch one more fresh `dev-auditor` with the scope note, "second pass", and that report. Problems that were already there before the change don't hold it back, and an audit of a whole project or a path (no change) always gets one. If the second pass finds a new BLOCKER or HIGH caused by the change and fix rounds remain, continue the fix loop with it; otherwise its report is the final one.

## 3. Fix loop — change audits only
If Part 1 of a report contains a `Fix loop:` line (BLOCKER or HIGH findings caused by this change):
- Fixing those findings is pre-approved: the user asked for this loop by typing /dev-audit, and it overrides their general "report, let me decide" preference for these findings only. Ask first only if this project's own CLAUDE.md or AGENTS.md requires approval before code changes — then show the report, ask once, and continue after a yes.
- Fix only those findings, with the smallest correct change. Leave pre-existing issues and MEDIUM or LOW findings alone (step 7 offers them afterwards).
- Each fix gets a lasting regression test in the project's own test suite — one that fails if that bug comes back. Prove it in a throwaway copy of the project (never in the working tree): undo the fix there and see the test fail. If the project has no way to run tests, say so rather than adding a test framework.
- **The throwaway copy** goes in a new folder under your temporary or scratch directory. Put in it what git tracks plus the uncommitted work; link the dependency folders, and any env file the tests cannot run without, instead of copying them; never copy a key or secret file (`.env*`, service-account or other credential files, `*.pem`, `*.key`, keystores). Delete it in the same step, whether the proof passed or not.
- Stop and ask instead when a correct fix needs a user decision (behavior, scope, a dependency, data, cost) or would reach well beyond the change.
- If files changed that you didn't touch, stop: another session may be working here.
- After fixing, run the project's own checks, then launch a fresh auditor with the same scope, "round N", and the findings to recheck.
- Repeat until no BLOCKER or HIGH caused by the change remains, or after 3 fix rounds in this run.

## 4. Deep audit — only when the request says "deep"
For a whole project, or work too big for one reader. Without the word, run the normal audit.
- **Split** the scope into 3 to 6 areas by risk, from the file tree, manifests and routes only (you still don't review). For example: money and orders · accounts and access · data model and migrations · public pages and forms · background jobs and integrations · deploy, config and backups. Every file in scope belongs to exactly one area. A scope too small to split (a handful of files) → say so and run the normal audit.
- **Say what it will take, then wait for a yes.** One line: the areas, and the estimate — in past runs one auditor took 10 to 30 minutes and about 250k tokens; a deep audit is one per area, in parallel, plus one that combines them.
- **Launch** one fresh auditor per area in a single message, so they run together. Each prompt: the scope note, "deep — area k of n: <name> — <paths>", the names of the other areas, and its own block of numbers ("number findings from F<start>", the blocks 50 apart).
- **Combine.** Launch one more fresh auditor with the scope note, "second pass", and every area report; its report is the final one. An area whose auditor failed is relaunched once; if it fails again, name that area as not audited on top of the final report — never present it as covered.
- A deep audit of a change then continues with step 3 when the combined report has a `Fix loop:` line; re-audits after fixes use one auditor.

## 5. Log every finding
Before you tell the user, write every finding of the final report into the project's issues log, Part 2's too: the user never sees Part 2, so the log is the only place those findings outlive the conversation. Do it once, when the run ends, never between rounds. If the run ends early (an auditor failed, or you stop to ask), log what was reported so far; if the run then continues, update that entry instead of adding a second one.
- **Which log:** the one the project's instructions name; else its existing `ISSUES_LOG.md`, `issues_log.md`…; else a new `issues_log.md` at the project root. Logs can be huge: read only the last entries to match the layout, add the new entry where the log puts new ones, and never delete or rewrite other entries.
- **The run:** one dated heading at the level the log uses for its entries — `## 2026-11-22 — /dev-audit of <scope> — <verdict>` — and under it one line: what was audited, the checks run, and "Out of reach:" what the audit could not check.
- **Each finding:** its own heading one level below, status first, the rest worded as in the report — `### F12 — OPEN — HIGH · this change · Proven — what goes wrong — path:line`. Status: OPEN, FIXED (with the commit, or "not committed yet"), REJECTED with the reason, or CARRIED OVER (not re-checked).
- **The status lives only in that heading.** When it changes later in this conversation — a fix, a commit, the user's decision — change the heading.
- A log with its own layout for findings keeps it, under the same two rules: the status in the finding's heading or title line, and no number used twice.
- The archive tool (`~/.claude/tools/issues_log.py`) keeps any entry that reads as unfinished. In the run's own line write "changes on top of <commit>", not "uncommitted", and "Out of reach:", not "Not verified:", so the run can be archived once its findings are closed.
- If the log already holds the same defect, point to that entry instead of describing it again.
- No findings → nothing to log. If you cannot write the log (a project rule, or another session is editing it), put the entry in your reply and say it is not logged yet.

## 6. Tell the user
Show Part 1 of the final report exactly as written, without the `Loaded:` line. Keep Part 2 to answer follow-up questions. If you fixed anything, put one line on top: **Fixed:** F1 what changed (a few words each) · fix rounds: N. Put one line below the report: **Logged:** F1–F9 in `ISSUES_LOG.md` — or **Not logged yet:** why, then the entry to paste in later.

If findings are still open, end with one question — **Fix the rest too?** — and the open findings by ID in two groups: from this change · already there before. Those marked "(your decision)" are named apart, each with the decision it needs. Add nothing else. In a run where nobody can answer, the reply simply ends there.

## 7. Fix the rest — only on the user's yes
When the user answers yes in this conversation — to all of them, or to the ones they name, in any words:
- Fix each one with the smallest correct change, under step 3's rules: a lasting regression test proven in a throwaway copy, stop and ask where a fix needs a decision or reaches far, stop if files changed that you didn't touch. A finding with nothing a test could check (documentation, comments, wording) needs no test — say so.
- Run the project's own checks, then launch one fresh auditor with the same scope, "round N — recheck F…" and those findings. If it reports a BLOCKER or HIGH caused by the fixes, step 3 applies. There is no new second pass.
- Update each finding's heading in the log, then tell the user in the same shape as step 6: **Fixed:** … · the auditor's Verdict line and whatever it left open · **Logged:**.

Never start this step without that yes.

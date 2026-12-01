# Claude Skills

**Expert-level workflows for [Claude Code](https://code.claude.com/docs/en/overview). Each skill turns Claude into a domain specialist with battle-tested protocols.**

Skills are structured prompts that enforce proven workflows. Instead of hoping Claude does the right thing, skills guarantee it — with mandatory steps, hard rules, and verification gates.

> Built from real production incidents, security audits, and engineering workflows. Not theory — practice.

## How to Use

Each skill is a folder with a `SKILL.md` file inside — the standard [Claude Code skills](https://code.claude.com/docs/en/skills) format. Copy a skill folder into your skills directory and it becomes a `/command` you can use in any session. Claude can also pick a skill on its own when your request matches what the skill is for.

### Install All Skills (Recommended)

Make every skill available in every Claude Code session:

```bash
# Clone the repo
git clone https://github.com/Firas-Bchir/claude-skills.git

# Create your skills directory (if it doesn't exist)
mkdir -p ~/.claude/skills

# Copy every skill folder
for d in claude-skills/skills/*/*/; do cp -R "${d%/}" ~/.claude/skills/; done

# The two production-readiness skills also need their shared standard,
# the auditor agent and the auditor's read-only lock (needs Python 3)
mkdir -p ~/.claude/dev-standard ~/.claude/agents
cp claude-skills/dev-standard/STANDARD.md claude-skills/dev-standard/auditor_guard.py ~/.claude/dev-standard/
cp claude-skills/agents/dev-auditor.md ~/.claude/agents/
```

**Last step, for `/dev-intelligence` and `/dev-audit`:** let Claude Code read the standard. Add this rule to `~/.claude/settings.json` (merge it into your existing `permissions.allow` list if you have one) — without it, both skills stop when they try to load the standard:

```json
{
  "permissions": {
    "allow": ["Read(~/.claude/dev-standard/**)"]
  }
}
```

That's it. Open Claude Code and type `/` — you'll see all 38 skills ready to use.

> A skill you already have with the same name (for example your own `fix`) is replaced by the copy. No skill here shares a name with Claude Code's own commands, so none of them hides a built-in one.

### Install a Single Skill

If you only want specific skills:

```bash
cp -R claude-skills/skills/engineering/build ~/.claude/skills/
```

### Install for a Specific Project

Share skills with your team by adding them to your project's repo:

```bash
# Inside your project directory
mkdir -p .claude/skills
cp -R claude-skills/skills/engineering/build .claude/skills/
```

Project-level skills are shared via git — everyone who clones the repo gets them.

### User-Level vs Project-Level

| Location | Scope | Shared with Team |
|----------|-------|-----------------|
| `~/.claude/skills/` | Available in **all** your projects | No — only on your machine |
| `your-project/.claude/skills/` | Available in **that project** only | Yes — committed to git |

### Upgrading From the Old Version

Earlier versions installed single `.md` files into `~/.claude/commands/`. Five skills were renamed because Claude Code uses those names itself:

| Old | New | Why |
|-----|-----|-----|
| `/ship` | `/preflight` | Claude Code reserves `ship` — a skill with that name never loads |
| `/debug` | `/diagnose` | Replaced Claude Code's own `/debug` |
| `/plan` | `/architect` | Replaced Claude Code's `/plan` (plan mode) |
| `/review` | `/critique` | Replaced `/review`, Claude Code's shortcut for `/code-review` |
| `/design` | `/api-design` | Replaced Claude Code's own `/design` |

**Delete `debug.md`, `plan.md`, `review.md` and `design.md` from `~/.claude/commands/`** — left there, they keep replacing Claude Code's built-in commands. The other old copies are harmless (each new skill takes priority over the command with its name), and you can delete them too.

### Using a Skill

Type the skill name followed by what you want:

```
/build add a user authentication flow with OAuth2
/fix the login button doesn't respond on mobile
/hack check the payment flow for vulnerabilities
/critique
```

Everything after the command name becomes the skill's input, so be specific about what you need.

## The Skills

### [Engineering](skills/engineering/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/build`](skills/engineering/build/SKILL.md) | Plan-first implementation | Enforces understand → plan → approve → implement → verify. Eliminates cowboy coding. |
| [`/fix`](skills/engineering/fix/SKILL.md) | Root cause bug fixing | Traces bugs to their origin, fixes ALL instances of the pattern, not just the reported one. |
| [`/critique`](skills/engineering/critique/SKILL.md) | Hostile code review | Reviews uncommitted changes like a senior engineer who's been burned by production bugs. |
| [`/refactor`](skills/engineering/refactor/SKILL.md) | Safe code restructuring | Restructures code with zero behavior change, proven step-by-step with tests. |
| [`/test`](skills/engineering/test/SKILL.md) | Test architect | Generates meaningful tests with edge cases, boundary conditions, and mutation-resistant assertions. |
| [`/diagnose`](skills/engineering/diagnose/SKILL.md) | Systematic debugging | Binary search isolation, hypothesis-driven investigation. Never printf-and-pray again. |

### [Security](skills/security/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/hack`](skills/security/hack/SKILL.md) | Ethical security audit | Thinks like an attacker — finds injection, auth bypass, data leaks, then shows you how to fix them. |
| [`/armor`](skills/security/armor/SKILL.md) | Feature hardening | Bulletproofs existing code against edge cases, failures, abuse, and the unexpected. |
| [`/secrets`](skills/security/secrets/SKILL.md) | Secrets scanner | Finds every hardcoded key, token, password, and connection string in the codebase. |
| [`/lockdown`](skills/security/lockdown/SKILL.md) | Auth & permissions audit | Traces every access path, finds privilege escalation, verifies server-side enforcement. |

### [Architecture & Planning](skills/architecture/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/architect`](skills/architecture/architect/SKILL.md) | System architect | Breaks any task into phases with dependencies, risks, decision points, and rollback strategies. |
| [`/api-design`](skills/architecture/api-design/SKILL.md) | API & schema design | Designs APIs and data models with versioning, backwards compatibility, and migration paths. |
| [`/migrate`](skills/architecture/migrate/SKILL.md) | Zero-downtime migration | Plans data and system migrations with rollback strategy, integrity checks, and feature flags. |
| [`/scale`](skills/architecture/scale/SKILL.md) | Performance architect | Identifies bottlenecks and designs solutions for 10x/100x growth with concrete numbers. |

### [Code Quality](skills/quality/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/clean`](skills/quality/clean/SKILL.md) | Code quality sweep | Finds dead code, duplication, complexity hotspots, naming issues, and architectural smells. |
| [`/perf`](skills/quality/perf/SKILL.md) | Performance detective | Profiles, measures, and optimizes with before/after proof. No guessing, only data. |
| [`/a11y`](skills/quality/a11y/SKILL.md) | Accessibility enforcer | WCAG compliance audit — screen readers, keyboard navigation, color contrast, ARIA labels. |
| [`/i18n`](skills/quality/i18n/SKILL.md) | Internationalization audit | Finds RTL issues, hardcoded strings, date/number formatting, pluralization bugs. |

### [DevOps & Reliability](skills/devops/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/preflight`](skills/devops/preflight/SKILL.md) | Release checklist | Pre-deployment verification — tests, migrations, rollback plan, monitoring, go/no-go gate. |
| [`/incident`](skills/devops/incident/SKILL.md) | Incident response | Production fire protocol — triage, mitigate, communicate, root cause, prevent recurrence. |
| [`/monitor`](skills/devops/monitor/SKILL.md) | Observability architect | Designs what to measure, alert on, and dashboard for any system. |
| [`/docker`](skills/devops/docker/SKILL.md) | Container review | Dockerfile security, layer optimization, multi-stage builds, supply chain hardening. |

### [Documentation](skills/documentation/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/explain`](skills/documentation/explain/SKILL.md) | Code explainer | Traces any flow end-to-end, calibrated to the reader's level. Perfect for onboarding or handoff. |
| [`/adr`](skills/documentation/adr/SKILL.md) | Architecture Decision Record | Captures the WHY behind decisions — context, options, tradeoffs, consequences. |
| [`/rfc`](skills/documentation/rfc/SKILL.md) | Technical proposal | Structured proposal — problem, options, tradeoffs, recommendation, rollout plan. |
| [`/postmortem`](skills/documentation/postmortem/SKILL.md) | Incident postmortem | Blameless incident report — timeline, impact, root cause, action items, follow-up. |

### [Data & Backend](skills/data/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/sql`](skills/data/sql/SKILL.md) | SQL surgeon | Query review for correctness, performance, injection prevention, and explain plan analysis. |
| [`/schema`](skills/data/schema/SKILL.md) | Database schema review | Normalization, indexing strategy, constraint validation, migration safety. |
| [`/pipeline`](skills/data/pipeline/SKILL.md) | Data pipeline architect | ETL/ELT design with idempotency, exactly-once semantics, error handling, and backfill. |

### [Product & Strategy](skills/product/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/prd`](skills/product/prd/SKILL.md) | Product spec writer | From rough idea to detailed requirements with user stories, edge cases, and acceptance criteria. |
| [`/pitch`](skills/product/pitch/SKILL.md) | Pitch deck architect | Problem, solution, market, traction, business model, ask — structured for impact. |
| [`/estimate`](skills/product/estimate/SKILL.md) | Estimation framework | Scope breakdown with risk buffers, confidence intervals, and dependency mapping. |
| [`/prioritize`](skills/product/prioritize/SKILL.md) | Feature prioritization | Impact vs effort matrix with data-backed reasoning and stakeholder alignment. |

### [Learning & Growth](skills/learning/)

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/learn`](skills/learning/learn/SKILL.md) | Code tutor | Explains any concept calibrated to your level, with analogies, examples, and exercises. |
| [`/interview`](skills/learning/interview/SKILL.md) | Interview architect | Designs technical interview questions, evaluates approaches, provides structured feedback. |
| [`/convert`](skills/learning/convert/SKILL.md) | Code converter | Ports code between languages/frameworks preserving logic, idioms, and edge case handling. |

### [Production Readiness](skills/production/)

Two skills built on one shared [104-point standard](dev-standard/STANDARD.md): one prevents problems while you build, the other finds them afterwards. They need the extra install steps above, and install per user only (they read the standard from `~/.claude/dev-standard/`).

| Skill | Short Description | What It Does |
|-------|-------------------|--------------|
| [`/dev-intelligence`](skills/production/dev-intelligence/SKILL.md) | Senior-engineer judgment | Before non-trivial work: finds the requirements, risks and edge cases the request didn't mention, picks the simplest correct design, and keeps production rules active while coding. Claude starts it on its own for non-trivial changes. |
| [`/dev-audit`](skills/production/dev-audit/SKILL.md) | Independent audit | Launches a fresh, read-only [auditor agent](agents/dev-auditor.md) — its shell commands pass through a [lock](dev-standard/auditor_guard.py) — then fixes the BLOCKER/HIGH problems the change caused, with regression tests, re-audits, and logs every finding. Runs only when you type it: `/dev-audit`, `/dev-audit project`, `/dev-audit deep project`. One auditor typically takes 10–30 minutes and about 250k tokens; `deep` runs several in parallel. |

## Staying Updated

Pull the latest skills anytime:

```bash
cd claude-skills && git pull

# Re-copy to your skills directory
for d in skills/*/*/; do cp -R "${d%/}" ~/.claude/skills/; done
cp dev-standard/STANDARD.md dev-standard/auditor_guard.py ~/.claude/dev-standard/
cp agents/dev-auditor.md ~/.claude/agents/
```

## What Makes a Great Skill

1. **Opinionated** — Hard rules, not suggestions. "NEVER do X" beats "consider avoiding X."
2. **Sequential** — Mandatory steps in order. No skipping to the "fun part."
3. **Verification gates** — Built-in checkpoints that catch mistakes before they ship.
4. **Battle-tested** — Born from real incidents, not hypothetical best practices.
5. **Scope-limited** — Does one thing extremely well. No Swiss Army knives.

## Contributing

We welcome contributions! See [CONTRIBUTING.md](CONTRIBUTING.md) for the skill quality standards and submission process.

**The bar is high.** Every skill in this repo should feel like it was written by the best practitioner in that domain. Generic advice doesn't make the cut.

## License

MIT License — use these skills however you want.

---

**Built by [Firas Bchir](https://github.com/Firas-Bchir)**

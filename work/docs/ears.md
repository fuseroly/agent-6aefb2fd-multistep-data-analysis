EARS — Experience And Reasoning System
EARS is an open-source knowledge capture system for Claude Code. It monitors your development work, captures moments of insight (errors fixed, decisions made, patterns discovered), and distills them into reusable knowledge — all without interrupting your workflow.
Why EARS?
Development sessions generate valuable knowledge that is typically lost when the context window ends. EARS solves this with a three-component architecture:
- Moment Capture — automatic, via a PostToolUse hook
- Pattern Distillation — on-demand, via /distill
- Principle Surfacing — human-gated promotion to project rules

The Six Triggers
The EARS hook (ears-trace) is a state-machine that fires at six meaningful transition points:
Session StartFirst tool call of a session — captures task context and intent
Error→FixA command fails, then you fix it — the most valuable moment for learning. Fires after the fix lands.
StuckSame file edited 4+ times recently — thrashing signal, prompts reflection on approach
Commit DigestOn every git commit — includes diff summary for post-commit reflection
Session EndOn git merge or wrap-up — nudges writing lessons to persistent memory
Activity Pulse30+ min of active edits without a commit — captures in-flight decisions before they’re forgotten

All triggers are rate-limited (at most once per 10 minutes, except Commit Digest which fires on every commit). The hook is state-machine based — it tracks pending errors in /tmp/ears_*/ and only fires when meaningful transitions occur.
Knowledge Flow
Session work → [EARS hook] → trace.md (raw, with concept tags)
                               ↓
trace.md → [/distill] → knowledge entries (structured, reusable)
                               ↓
strong patterns → [human review] → CLAUDE.md (surface principles)
The Skill Ecosystem
EARS ships with 7 complementary skills that cover the full development lifecycle:
/checkpointSave session progress to structured YAML before context runs out
/resumeRestore state from a checkpoint in a new session
/reflectExtract lessons learned into persistent .claude/memory/ files
/distillDistill recurring patterns from traces into reusable knowledge
/orchestrateCoordinate multiple Claude Code sessions as parallel workers
/wrap-upFinalize branch: update docs, commit, merge to main
/brainstormMulti-model review using GPT, Gemini, Qwen, and Kimi in parallel

Installation
EARS installs in one command: the hook, every skill in the table above, the settings.json config, and the session protocol — idempotent, safe to run multiple times.
Method 1: From the platform API (recommended)
Nothing to clone — the installer and every component are served by the platform:
curl -sL https://play.bohrium.com/api/ears/install \
  | EARS_BASE_URL=https://play.bohrium.com bash
The installer resolves its skill list from the platform manifest (/api/ears/manifest), so it installs exactly what the platform distributes today, and aborts instead of half-installing if that list cannot be resolved.
Method 2: From GitHub
Clone the standalone repo and run its installer:
git clone https://github.com/tianhanz/ears.git
cd ears
bash install.sh
That repo is an independent EARS mirror and evolves separately from the platform manifest — use Method 1 if you want an exact match.
Method 3: Manual (advanced)
If you would rather not pipe a script into bash, fetch the components one by one:
# 1. hooks
mkdir -p ~/.local/bin
for hook in ears-trace ears-state; do
  curl -fsSL https://play.bohrium.com/api/ears/component/$hook \
    -o ~/.local/bin/$hook && chmod +x ~/.local/bin/$hook
done

# 2. skills
for skill in checkpoint resume reflect distill orchestrate wrap-up brainstorm; do
  mkdir -p ~/.claude/skills/$skill
  curl -fsSL https://play.bohrium.com/api/ears/component/skill-$skill \
    -o ~/.claude/skills/$skill/SKILL.md
done

# 3. configure the PostToolUse hook in ~/.claude/settings.json
#    (see the installer source: https://play.bohrium.com/api/ears/install)
What Gets Installed
- ~/.local/bin/ears-trace — PostToolUse hook (v7, state-machine based)
- ~/.local/bin/ears-state — State management helper
- ~/.claude/skills/<skill>/SKILL.md — one directory per skill in the table above
- ~/.claude/settings.json — PostToolUse hook config (non-destructive merge)
- ~/.claude/CLAUDE.md — Session Protocol appendix (appended if not present)

Verify Installation
After installing, verify the components are in place:
# Check hook
ls -la ~/.local/bin/ears-trace

# Check skills
ls ~/.claude/skills/{checkpoint,resume,reflect,distill,orchestrate,wrap-up,brainstorm}/SKILL.md

# Check hook config
grep ears-trace ~/.claude/settings.json

# Compare against what the platform distributes
curl -s https://play.bohrium.com/api/ears/manifest | python3 -m json.tool
How Trace Files Work
When EARS fires, the agent appends an entry to the nearest trace.md file (walking up from the file being edited). Each entry includes:
- A header with trigger type and timestamp
- A <!-- concepts: area1, area2 --> tag for knowledge graph ingestion
- A brief description of what happened and why it matters

Traces are the raw material for /distill and /reflect. They accumulate per-branch in trace/ directories and merge to trace/master.md as a summary index.
Memory System
EARS encourages writing distilled knowledge to .claude/memory/ — structured YAML files that persist across sessions:
- pitfalls.yaml — things that broke and how to avoid them (expires in 3 months)
- patterns.yaml — confirmed multi-step workflows
- decisions.yaml — architectural choices with rationale (expires in 6 months)

The Session End trigger explicitly nudges writing to memory, so critical findings survive even if /reflect never runs (e.g., abrupt session end or context overflow).
Design Philosophy
EARS is built on three principles:
- Capture at the moment of insight — don’t rely on end-of-session recall. The hook fires when the error is fixed, not 30 minutes later.
- Progressive refinement — raw traces → distilled patterns → surface principles. Each layer is more compact and more general.
- Human-gated promotion — only humans decide what becomes a project rule. The system flags candidates; the researcher decides.

Source Code
EARS is open source under the MIT license:
- tianhanz/ears — standalone repo with hook, skills, installer, and documentation
- The Playground — the platform where EARS was born, and the source the installer above reads from
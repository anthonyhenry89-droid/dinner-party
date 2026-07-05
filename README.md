# The Dinner Party

A six-character comedy engine with a local LLM cast. You are Margaret,
the host. The caterer never showed, dinner is gas-station food replated
on wedding china, and five guests — each carrying a secret of their own —
are at your table. Survive ten rounds.

The design bet: **don't simulate a world, simulate a sitcom.** A
deterministic rules engine owns all state (secrets, suspicion,
composure, complications); the LLM only plays one character at a time,
picking from a short action menu and writing one line of dialogue as
JSON. Comedy is engineered as game rules — clashing wants, tracked
dramatic irony, forced escalation, one room — not prompted for.

## Run it

Requires Python 3 and [Ollama](https://ollama.com) with a model pulled
(defaults to `llama3:latest`). No other dependencies.

**In the browser** (recommended):

```
python3 web.py                # then open http://127.0.0.1:8377
```

**In the terminal:**

```
python3 game.py               # play
python3 game.py --demo        # watch an autopiloted episode
python3 game.py --no-llm      # canned dialogue, no Ollama needed
python3 game.py --rounds 6    # shorter episode
python3 game.py --model qwen3:4b
```

Both take the same flags. The game runs locally because the cast does:
it needs your Ollama server, so there's no hosted version — clone and
dine in.

If Ollama is down or the model misbehaves, the game falls back to
hand-written canned lines and keeps running.

## How it works

- [cast.py](cast.py) — all hand-written content: the five personas
  (each pair designed to collide), five secrets, the complication deck,
  courses, endings. This file *is* the comedy writing.
- [engine.py](engine.py) — deterministic state: evening meter, per-guest
  composure and suspicion, secret exposure logic, the director that
  draws complications with rising probability. No LLM access.
- [llm.py](llm.py) — thin Ollama client. One call per character turn,
  JSON-constrained; any failure returns None and the engine uses canned
  lines.
- [game.py](game.py) — the loop: complication → a guest corners Margaret
  with a direct question → you type her answer → the guest reacts and
  privately judges it (satisfied / unconvinced / offended, with meter
  consequences) → two other guests riff.
- [web.py](web.py) + [web/index.html](web/index.html) — stdlib HTTP
  server and a single-file browser UI. NPC lines stream in one at a
  time as each model call finishes.

## Mechanics cheat sheet

- **Every round a guest corners you** — the suspicious and the fraying
  push to the front. Your typed reply is judged in character: satisfied
  calms things down, unconvinced raises suspicion, offended is worse.
  Serving food or hiding in the kitchen instead of answering counts as
  a dodge, and they notice.
- **Suspicion** (Susan, Roland): reaches 100 → your food fraud is exposed.
  Serving courses feeds the evening meter but raises scrutiny — and if
  you go too long *without* serving, the table gets restless.
- **Composure**: guests below 40 may CRACK — coming dangerously close to
  spilling their own secret; below 20, it comes out.
- **A complication fires every round** after the first (each at most
  once). Slipping into the kitchen suppresses the next one.
- Exposed secrets change the scene: everyone riffs on them, and a
  disgraced critic's verdicts stop mattering.

## Tuning notes / next ideas

- NPCs favor their WANT action; a "your previous action was X, vary it"
  nudge keeps them from looping.
- Jab lines sometimes aim at a different guest than the mechanical
  target — cosmetic, rarely noticeable.
- Ideas: let the player's free-text line have mechanical teeth (LLM
  judge scores it), an end-of-episode "review" written by Roland,
  multiple scenarios sharing the same engine.

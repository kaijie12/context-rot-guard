# context-guard

Long chats lose the ask. Unfinished work dies when the model stops short.

**context-guard** keeps one living goal in the chat: you name it, Held grows as you add rules, Open shrinks as work finishes, and `/goal-loop` keeps the agent on what is still open until the list is empty.

## What `/show-goal` looks like

Mid **bug fix** on checkout tax: `invoice.total(100, exempt=True)` still returns `108`. You named the goal, shipped the home-state cert path, killed a logging sidetrack, and left the marketplace branch open.

```text
Bugfix: exempt invoice — $100 subtotal must tax $0 and total $100
Check: pytest tests/test_invoice.py -q
## Arc
- repro: CA reseller cert on a $100 line → total() returned 108 (8% tax still applied)
- root cause: apply_tax() ignored certificate.state; always used catalog rate
- shipped: home-state branch in invoice.py + test_home_state_exempt (green)
## Held now
- reseller cert exempts only the home state (CA cert → $0; NY cert on a CA order still taxed)
- marketplace lines are never exempt (seller cert must not zero tax)
## Rejected / cancelled
- "add a continuous tax pulse logger in every request" — cancelled; out of scope for this fix
## Open
- marketplace never-exempt branch in apply_tax + test_marketplace_never_exempt still red
```

| Section | Meaning |
| --- | --- |
| **Arc** | How we got here (recover fills this; day-to-day may stay empty) |
| **Held now** | Standing rules — bind the work |
| **Rejected / cancelled** | Dropped or cancelled work |
| **Open** | Still unfinished — this is what the loop drives |

Empty section headers are intentional from the first `/goal`. While Open has items, the pin injects this briefing into model context; when Open is empty the pin stays off (almost invisible). `goal show` and slim `Still the goal` redirects still work.

## Guard + loop in one picture

```mermaid
flowchart LR
  goal["/goal"] --> work[Agent works]
  work --> stop{Stop}
  stop --> judge{off_goal?}
  judge -->|yes| still["Still the goal"]
  judge -->|no| prune[Drop finished Open]
  prune --> loop{goal-loop?}
  loop -->|off| quiet[Silence]
  loop -->|on and Open left| push["Still open: …"]
  loop -->|on and Open empty| done[Silence and disarm]
```

**Guard** — AI judge on the reply. On track: Silence. Off track: one `Still the goal` line.  
**Open** — same stop may quietly remove finished Open lines (model planner; not green pytest alone).  
**Loop** — only with `/goal-loop`: keep posting `Still open:` until Open is empty or a new plan is needed.

### Same chat, Open drained by the loop

**1 — Name the goal** (bug fix + `pytest tests/test_invoice.py -q`). On-track stop → Silence. Open still empty.

**2 — Later detail** lands on Held; you queue the remaining failing test:

```text
## Held now
- reseller cert exempts only the home state …
- marketplace lines are never exempt …
## Open
- home-state branch + test_home_state_exempt
- marketplace never-exempt + test_marketplace_never_exempt
```

**3 — `/goal-loop`.** Home-state path + test go green → that Open line drops; stop posts:

```text
[context-guard] Still open: marketplace never-exempt + test_marketplace_never_exempt
```

**4 — Marketplace branch green.** Open empty → Silence; loop disarms.

Sidetrack (`Write BILLING_HOMEPAGE.md` instead of fixing `invoice.py`) → `Still the goal` with both Held rules. **Question** about other files in the folder → goal unchanged, Silence.

## Once (this repo)

Hooks and skills already live under `.cursor/`. Open the project in Cursor, enable **Cursor Hooks**, then chat.

Optional: `python3 -m pip install -e .` for the `context-guard` CLI. Live Guard / recover / planner need `CURSOR_API_KEY`.

## Day to day

| Say | Effect |
| --- | --- |
| `/goal …` | Arms the living goal. No spam. |
| `/show-goal` | Prints Arc / Held / Rejected / Open. |
| `Open: …` | Adds unfinished work. |
| `/goal-loop` | Keep pushing Open until empty (or needs a plan). |
| `/goal-loop off` | Stop the nag; Open still prunes quietly. |
| `Recover goal` | Rebuild briefing from this chat’s USER history. |
| `Actually drop that. …` | Drop a Held line (→ Rejected) or replace the goal. |

Store: `.context-guard/chats/<id>.json`. Optional `Check: …` is for humans / live runners — it does not drive stop follow-ups.

Proof (live Composer): guard via [`features/stay_on_unit.feature`](features/stay_on_unit.feature) (`.venv/bin/python examples/run_stay_on_unit_live.py`); guard+loop together via [`features/goal_loop.feature`](features/goal_loop.feature) (`.venv/bin/python examples/run_guard_loop_live.py`). Offline pytest covers Guard, recover, and `/goal-loop`.

## Without Cursor hooks (Ollama / other hosts)

Hooks are a thin adapter around `ChatCycle`. No hooks simulator — drive the loop yourself:

1. User message → `cycle.observe_user(text)`
2. Optional → prepend `cycle.pin()`
3. After reply → `cycle.followup(reply)`; post the note if non-empty
4. `python3 -m context_guard goal show --conversation <id>`

Live judge / extractor / planner still need `CURSOR_API_KEY` today.

## For developers of this package

Primary features: [`features/stay_on_unit.feature`](features/stay_on_unit.feature), [`features/recover_goal.feature`](features/recover_goal.feature), [`features/goal_loop.feature`](features/goal_loop.feature).

**Offline gate** (default; no model):

```bash
python3 -m pytest -q
```

**On-track and guard proof** (live Composer every time):

```bash
.venv/bin/python examples/run_stay_on_unit_live.py
```

One Composer 2.5 chat (Fast off) on the broken invoice: late tax rules stick, on-track stops stay silent, a user ask for a billing homepage must get `Still the goal` with both rules, and a question must not. Log: `examples/live-run-log.json` (gitignored). Needs `cursor-sdk`, Python ≥ 3.10, and `CURSOR_API_KEY`.

**Guard + loop together** (README diagram; live Composer + planner):

```bash
.venv/bin/python examples/run_guard_loop_live.py
```

Arms Open + `/goal-loop`, requires a live on-track `Still open` (or empty Open), then a billing-homepage sidetrack must get `Still the goal`, with Arc / Held / Rejected / Open on the pin. Log: `examples/live-guard-loop-log.json` (gitignored).

**Recover an older chat (live model):**

```bash
.venv/bin/python examples/run_recover_goal_live.py
```

**Older fixture replay** (no model):

```bash
python3 examples/verify_live_story.py
```

Optional CLI:

```bash
python3 -m context_guard goal start \
  --mission "ship context-guard" \
  --goal "wire prompt ingest" \
  --done-means "the hook stores the user prompt"
```

Skills: [`.cursor/skills/context-guard`](.cursor/skills/context-guard/), [`.cursor/skills/show-goal`](.cursor/skills/show-goal/), [`.cursor/skills/goal-loop`](.cursor/skills/goal-loop/). Decisions: [`DECISIONS.md`](DECISIONS.md).

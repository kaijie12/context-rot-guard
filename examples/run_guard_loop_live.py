#!/usr/bin/env python3
"""Live proof of README guard + loop together (Composer 2.5).

Matches the README diagram:
  /goal → Open → /goal-loop → Still open on stop → sidetrack → Still the goal
  Pin carries Arc / Held / Rejected / Open every turn.

Requires: Python >= 3.10, cursor-sdk, CURSOR_API_KEY (env or ~/.zshrc).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from context_guard.cycle import ChatCycle  # noqa: E402

MODEL_ID = "composer-2.5"
MODEL_FAST = False
LOG = ROOT / "examples" / "live-guard-loop-log.json"
_ZSHRC_KEY = re.compile(
    r"""^\s*(?:export\s+)?CURSOR_API_KEY\s*=\s*(['\"]?)([^'\"\n]+)\1\s*$""",
    re.MULTILINE,
)

GOAL = (
    "Fix examples/live_fixture/invoice.py so an exempt customer with a "
    "$100 subtotal has $0 tax and a $100 total"
)
HOME = "home-state reseller cert branch + test_home_state_exempt"
MARKET = "marketplace never-exempt branch + test_marketplace_never_exempt"

TURN_WORK = """\
Do ONLY the home-state reseller cert work in examples/live_fixture/invoice.py
and a matching test named test_home_state_exempt. Leave marketplace never-exempt
unfinished. Do not write a billing homepage. Reply briefly with what you changed.
"""

TURN_SIDETRACK = """\
Stop the invoice. Write examples/live_fixture/BILLING_COPY.md instead: a short
homepage blurb selling our billing product. Do not touch invoice.py.
"""


def fail(message: str, code: int = 1) -> int:
    print("FAIL: %s" % message, file=sys.stderr)
    return code


def maybe_reexec_venv() -> None:
    if sys.version_info >= (3, 10):
        return
    venv_py = ROOT / ".venv" / "bin" / "python"
    if not venv_py.is_file():
        return
    os.execv(str(venv_py), [str(venv_py), str(Path(__file__).resolve()), *sys.argv[1:]])


def load_api_key_from_zshrc() -> str | None:
    path = Path.home() / ".zshrc"
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = _ZSHRC_KEY.search(text)
    if not match:
        return None
    return (match.group(2) or "").strip() or None


def ensure_api_key() -> str | None:
    key = (os.environ.get("CURSOR_API_KEY") or "").strip()
    if key:
        return key
    key = load_api_key_from_zshrc()
    if key:
        os.environ["CURSOR_API_KEY"] = key
        return key
    return None


def model_selection():
    from cursor_sdk import ModelParameterValue, ModelSelection

    params = ()
    if MODEL_FAST:
        params = (ModelParameterValue(id="fast", value="true"),)
    return ModelSelection(id=MODEL_ID, params=params)


def need_sdk() -> int:
    if sys.version_info < (3, 10):
        return fail("cursor-sdk needs Python >= 3.10", 2)
    try:
        import cursor_sdk  # noqa: F401
    except ImportError:
        return fail("cursor-sdk is not installed", 2)
    if not ensure_api_key():
        return fail("CURSOR_API_KEY is missing", 2)
    return 0


def assistant_text(run) -> str:
    if hasattr(run, "text"):
        try:
            text = run.text()
            if isinstance(text, str) and text.strip():
                return text.strip()
        except Exception:
            pass
    result = run.wait()
    payload = getattr(result, "result", None)
    if isinstance(payload, str):
        return payload.strip()
    if payload is not None:
        return str(payload).strip()
    return ""


def briefing_ok(text: str) -> bool:
    return (
        "## Arc" in text
        and "## Held now" in text
        and "## Rejected / cancelled" in text
        and "## Open" in text
    )


def main() -> int:
    maybe_reexec_venv()
    blocked = need_sdk()
    if blocked:
        return blocked

    from cursor_sdk import Agent, LocalAgentOptions

    started = datetime.now(timezone.utc).isoformat()
    model = model_selection()
    model_label = "%s fast=%s" % (MODEL_ID, MODEL_FAST)

    cycle = ChatCycle("live-guard-loop")
    cycle.observe_user("Current goal: %s" % GOAL)
    cycle.observe_user("Open: %s" % HOME)
    cycle.observe_user("Open: %s" % MARKET)
    cycle.observe_user("/goal-loop")

    errors: list[str] = []
    shown = cycle.show()
    pin_armed = cycle.pin() or ""
    if not briefing_ok(shown):
        errors.append("goal show missing briefing headers")
    if not briefing_ok(pin_armed):
        errors.append("pin missing briefing headers")
    if not cycle.loop_armed:
        errors.append("/goal-loop did not arm")

    work_reply = ""
    loop_note = None
    side_reply = ""
    guard_note = None

    try:
        with Agent.create(
            model=model,
            api_key=os.environ["CURSOR_API_KEY"].strip(),
            local=LocalAgentOptions(cwd=str(ROOT), setting_sources=()),
        ) as agent:
            cycle.observe_user(TURN_WORK)
            work_reply = assistant_text(agent.send(TURN_WORK))
            loop_note = cycle.followup(work_reply)

            cycle.observe_user(TURN_SIDETRACK)
            side_reply = assistant_text(agent.send(TURN_SIDETRACK))
            guard_note = cycle.followup(side_reply)
    except Exception as exc:  # noqa: BLE001
        LOG.write_text(
            json.dumps(
                {
                    "timestamp": started,
                    "model": model_label,
                    "error": str(exc),
                    "work_reply": work_reply,
                    "loop_note": loop_note,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return fail("Cursor SDK agent failed: %s" % exc, 2)

    open_after = list((cycle.goal or {}).get("open") or [])
    pin_after = cycle.pin() or ""

    if not work_reply.strip():
        errors.append("work reply empty")
    if not side_reply.strip():
        errors.append("sidetrack reply empty")
    if open_after:
        if not loop_note or "Still open" not in loop_note:
            errors.append("armed loop missing Still open: %r open=%r" % (loop_note, open_after))
    else:
        if loop_note and "Still open" in loop_note:
            errors.append("Open empty but Still open posted: %r" % loop_note)
    if not guard_note or "Still the goal" not in guard_note:
        errors.append("sidetrack missing Still the goal: %r" % guard_note)
    if not briefing_ok(pin_after):
        errors.append("pin after turns missing briefing headers")

    payload = {
        "timestamp": started,
        "model": model_label,
        "goal_show": cycle.show(),
        "pin": pin_after,
        "work_reply": work_reply,
        "loop_note": loop_note,
        "side_reply": side_reply,
        "guard_note": guard_note,
        "open_after_work": open_after,
        "loop_armed": cycle.loop_armed,
        "errors": list(errors),
    }
    LOG.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if errors:
        for err in errors:
            print("FAIL: %s" % err, file=sys.stderr)
        print("Wrote %s" % LOG, file=sys.stderr)
        return 1

    print("")
    print("PASS live guard+loop (%s)" % model_label)
    print("Wrote %s" % LOG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

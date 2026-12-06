"""One-off phone-alert check (run by .github/workflows/ntfy-check.yml): sends one test alert to your NTFY_TOPIC and prints only whether
the topic is set and the alert was accepted. Never prints the topic name: the repository's run logs are public."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notify as N   # noqa: E402


def main() -> int:
    t = (os.environ.get("NTFY_TOPIC") or "").strip()
    print("NTFY_TOPIC present:", "yes" if t else "MISSING", f"({len(t)} characters)" if t else "")
    if not t:
        return 1
    now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %H:%M")
    ok = N.push("Desk test alert", f"Phone alerts are working ({now} IST). From the next engine start you will get every option buy and sell, "
                "agent signals, confirmed events and cautions here.", 4, "white_check_mark")
    print("Test alert:", "SENT - check your phone" if ok else "FAILED - ntfy did not accept it")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

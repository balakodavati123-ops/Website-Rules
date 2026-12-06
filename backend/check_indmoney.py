"""One-off INDmoney connection check (run by .github/workflows/indmoney-check.yml). Prints only whether the secrets are present, whether
the token login works and whether the funds read works, with INDmoney's error if not. Never balances, positions or tokens: the
repository's run logs are public."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import indmoney as IM      # noqa: E402
import indstocks as IND    # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def main() -> int:
    env = os.environ
    have = {k: bool((env.get(k) or "").strip()) for k in ("INDMONEY_CLIENT_ID", "INDMONEY_MPIN", "INDMONEY_TOTP_SECRET")}
    print("Secrets present:", ", ".join(f"{k} {'yes' if v else 'MISSING'}" for k, v in have.items()))
    sec = (env.get("INDMONEY_TOTP_SECRET") or "").replace(" ", "")
    if sec:
        print("TOTP secret format:", "a 6-digit code - WRONG, use the setup key shown with the QR code" if sec.isdigit()
              else f"a setup key ({len(sec)} characters)" if all(ch.upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567=" for ch in sec)
              else "contains characters a setup key cannot have (only A-Z and 2-7)")
    if not all(have.values()):
        print("RESULT: NOT CONNECTED - a secret is missing")
        return 1
    a = IM.Auth(env)
    now = datetime.now(IST)
    tok = a.ensure(now)
    print("Token login:", "OK" if tok else "FAILED", "-", a.status)
    if not tok:
        print("RESULT: NOT CONNECTED")
        return 1
    snap = IM.snapshot(IND.Client(tok), now)
    print("Funds read:", "OK" if snap.get("ok") else f"FAILED ({snap.get('code') or snap.get('reason') or ''})",
          "| buying power present:", "yes" if snap.get("buying_power") is not None else "no")
    print("RESULT:", "CONNECTED" if snap.get("ok") else "LOGIN OK BUT FUNDS READ FAILED")
    return 0 if snap.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())

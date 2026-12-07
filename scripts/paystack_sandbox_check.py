#!/usr/bin/env python
"""Opt-in Paystack sandbox check script. Refuses any key that is not sk_test_."""
from __future__ import annotations

import sys
import os

def main() -> None:
    key = os.getenv("PAYSTACK_SECRET_KEY", "")
    if not key.startswith("sk_test_"):
        print("ERROR: Refusing to run with non-test key or missing key. Must start with sk_test_.")
        sys.exit(1)
    print("SUCCESS: Sandbox key verified as test key. (Dry-run mode)")

if __name__ == "__main__":
    main()

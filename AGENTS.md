# AGENTS.md — run instructions for judges and agents

OrbitArisan runs on Stellar **testnet** only. No secrets, no environment
variables, no mainnet funds.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_core.py                                   # offline tests
PYTHONPATH=src .venv/bin/python tests/test_verify.py                  # verifier tamper tests
PYTHONPATH=src .venv/bin/python -m orbit_arisan demo --members 3 --contribution 10
PYTHONPATH=src .venv/bin/python -m orbit_arisan verify --evidence evidence/testnet-run.json
python3 -m http.server --directory web 8000                           # payment viewer
```

- `demo` creates Friendbot-funded testnet accounts and runs a full arisan
  cycle (contributions to escrow, pot payout each round), writing
  `evidence/testnet-run.json` (public keys + tx hashes only).
- `verify` re-checks that evidence against Horizon testnet and the
  commit-reveal verifiable draw commitment. Exit code 0 means every check passed.
- Pre-existing proof from 23 Dec 2026 is in `evidence/`; escrow account
  `GDIIKF6U6NOS2BHXYQOEG26EY4YXFBSCAHT2QCRCZEWCSNS5YBZANZW2` on
  stellar.expert testnet explorer.
- Known limitation, stated in README: escrow custody is not yet trustless
  (Soroban contract is the roadmap). Do not present it as trustless.

"""OrbitArisan CLI.

  python -m orbit_arisan demo   --members 3 --contribution 10
  python -m orbit_arisan verify --evidence evidence/testnet-run.json

``demo`` runs a complete arisan cycle on Stellar testnet and writes an
evidence file (public keys + tx hashes only; secret keys are never saved).
``verify`` re-reads Horizon and independently re-checks every round:
contributions in, pot out, winner matches the commit-reveal verifiable draw.
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from .core import ArisanPlan, draw_commitment, draw_order
from .stellar_client import EXPLORER_ACCOUNT, EXPLORER_TX, StellarTestnet


def run_demo(members: int, contribution: Decimal, out: Path) -> dict:
    client = StellarTestnet()
    member_ids = [f"member-{i + 1}" for i in range(members)]
    seed = secrets.token_hex(16)
    plan = ArisanPlan.create(member_ids, contribution, seed)

    print(f"Arisan: {members} members, {contribution} XLM/round, pot {plan.pot_xlm} XLM")
    print(f"Draw commitment (publish before round 1): {draw_commitment(seed)}")
    print(f"Payout order: {' -> '.join(plan.order)}")

    print("Funding escrow + member accounts via Friendbot (testnet)...")
    escrow = client.create_funded_account()
    wallets = {mid: client.create_funded_account() for mid in member_ids}
    print(f"  escrow  {escrow.public_key}")
    for mid, kp in wallets.items():
        print(f"  {mid}  {kp.public_key}")

    rounds = []
    for r in range(plan.rounds):
        contributions = []
        for mid in member_ids:
            tx_hash = client.pay(
                wallets[mid], escrow.public_key, contribution, plan.contribution_memo(r, mid)
            )
            print(f"  round {r + 1}: {mid} contributed {contribution} XLM  tx {tx_hash}")
            contributions.append({"member": mid, "tx_hash": tx_hash})
        winner = plan.winner(r)
        payout_hash = client.pay(
            escrow, wallets[winner].public_key, plan.pot_xlm, plan.payout_memo(r)
        )
        print(f"  round {r + 1}: pot {plan.pot_xlm} XLM -> {winner}  tx {payout_hash}")
        rounds.append(
            {"round": r + 1, "winner": winner, "contributions": contributions,
             "payout_tx_hash": payout_hash}
        )

    evidence = {
        "app": "OrbitArisan",
        "network": "stellar-testnet",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "contribution_xlm": str(contribution),
        "pot_xlm": str(plan.pot_xlm),
        "draw_seed_revealed": seed,
        "draw_commitment": draw_commitment(seed),
        "payout_order": list(plan.order),
        "escrow_account": escrow.public_key,
        "escrow_explorer": EXPLORER_ACCOUNT.format(account=escrow.public_key),
        "members": {mid: kp.public_key for mid, kp in wallets.items()},
        "rounds": rounds,
        "note": "Public keys and tx hashes only. Secret keys were generated "
                "in memory for this demo run and never written to disk.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"\nEvidence written to {out}")
    print(f"Escrow on explorer: {evidence['escrow_explorer']}")
    return evidence


def check_evidence(evidence: dict, payments: list[dict]) -> list[tuple[str, bool]]:
    """Pure verification core: evidence + Horizon payments in, checks out.

    For an N-member cycle this returns exactly 2 + N*N + N checks
    (14 for the published 3-member run): seed matches commitment, payout
    order reproduced from seed, one check per contribution (tx exists on
    Horizon with the right sender, escrow recipient, amount and
    round/member memo), one check per pot payout (tx exists with escrow
    sender, scheduled winner as recipient, pot amount and payout memo).
    Kept network-free so tamper cases are unit-testable offline.
    """
    escrow = evidence["escrow_account"]
    members = evidence["members"]
    contribution = Decimal(evidence["contribution_xlm"])
    pot = Decimal(evidence["pot_xlm"])
    seed = evidence["draw_seed_revealed"]

    checks: list[tuple[str, bool]] = [
        ("draw seed matches published commitment",
         draw_commitment(seed) == evidence["draw_commitment"]),
    ]
    recomputed = draw_order(list(members.keys()), seed)
    checks.append((
        f"payout order reproduced from seed: {recomputed}",
        recomputed == evidence["payout_order"],
    ))

    by_hash = {p["hash"]: p for p in payments}
    for rnd in evidence["rounds"]:
        r = rnd["round"]
        for c in rnd["contributions"]:
            p = by_hash.get(c["tx_hash"])
            good = (
                p is not None
                and p["from"] == members[c["member"]]
                and p["to"] == escrow
                and Decimal(p["amount"]) == contribution
                and p.get("memo", "") == f"OA:c:r{r}:{c['member']}"
            )
            checks.append((
                f"round {r} contribution from {c['member']}  "
                f"{EXPLORER_TX.format(hash=c['tx_hash'])}",
                good,
            ))
        p = by_hash.get(rnd["payout_tx_hash"])
        good = (
            p is not None
            and p["from"] == escrow
            and p["to"] == members[rnd["winner"]]
            and Decimal(p["amount"]) == pot
            and p.get("memo", "") == f"OA:p:r{r}:{rnd['winner']}"
        )
        checks.append((
            f"round {r} pot {pot} XLM -> {rnd['winner']}  "
            f"{EXPLORER_TX.format(hash=rnd['payout_tx_hash'])}",
            good,
        ))
    return checks


def run_verify(evidence_path: Path) -> bool:
    evidence = json.loads(evidence_path.read_text())
    payments = StellarTestnet().payments_for_account(evidence["escrow_account"])
    checks = check_evidence(evidence, payments)
    for label, good in checks:
        print(f"[{'PASS' if good else 'FAIL'}] {label}")
    passed = sum(good for _, good in checks)
    ok = passed == len(checks)
    print(f"\n{passed}/{len(checks)} checks passed")
    print("VERDICT:", "ALL CHECKS PASS" if ok else "CHECKS FAILED")
    return ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orbit-arisan")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="run a full arisan cycle on Stellar testnet")
    demo.add_argument("--members", type=int, default=3)
    demo.add_argument("--contribution", type=Decimal, default=Decimal("10"))
    demo.add_argument("--out", type=Path, default=Path("evidence/testnet-run.json"))

    verify = sub.add_parser("verify", help="re-check an evidence file against Horizon")
    verify.add_argument("--evidence", type=Path, default=Path("evidence/testnet-run.json"))

    args = parser.parse_args(argv)
    if args.command == "demo":
        run_demo(args.members, args.contribution, args.out)
        return 0
    return 0 if run_verify(args.evidence) else 1


if __name__ == "__main__":
    sys.exit(main())

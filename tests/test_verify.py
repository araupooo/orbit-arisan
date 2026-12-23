"""Offline tamper tests for the verifier core (check_evidence).

Builds a synthetic 3-member evidence file plus matching fake Horizon
payments, then breaks one thing at a time: commitment mismatch, wrong
payout recipient, wrong amount, missing transaction, wrong memo.
Run: PYTHONPATH=src python tests/test_verify.py  (or pytest tests/ -q)
"""
import copy
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from orbit_arisan.cli import check_evidence  # noqa: E402
from orbit_arisan.core import ArisanPlan, draw_commitment  # noqa: E402

MEMBERS = ["member-1", "member-2", "member-3"]
ACCOUNTS = {m: "G" + m[-1] * 55 for m in MEMBERS}
ESCROW = "G" + "E" * 55
SEED = "test-seed-123"


def make_fixture():
    plan = ArisanPlan.create(MEMBERS, Decimal("10"), SEED)
    evidence = {
        "contribution_xlm": "10",
        "pot_xlm": "30",
        "draw_seed_revealed": SEED,
        "draw_commitment": draw_commitment(SEED),
        "payout_order": list(plan.order),
        "escrow_account": ESCROW,
        "members": dict(ACCOUNTS),
        "rounds": [],
    }
    payments = []
    for r in range(plan.rounds):
        contributions = []
        for mid in MEMBERS:
            tx = f"contrib-r{r + 1}-{mid}"
            contributions.append({"member": mid, "tx_hash": tx})
            payments.append({
                "hash": tx, "from": ACCOUNTS[mid], "to": ESCROW,
                "amount": "10.0000000", "memo": plan.contribution_memo(r, mid),
            })
        winner = plan.winner(r)
        tx = f"payout-r{r + 1}"
        evidence["rounds"].append({
            "round": r + 1, "winner": winner,
            "contributions": contributions, "payout_tx_hash": tx,
        })
        payments.append({
            "hash": tx, "from": ESCROW, "to": ACCOUNTS[winner],
            "amount": "30.0000000", "memo": plan.payout_memo(r),
        })
    return evidence, payments


def failed_labels(evidence, payments):
    return [label for label, good in check_evidence(evidence, payments) if not good]


def test_honest_cycle_passes_all_14_checks():
    evidence, payments = make_fixture()
    checks = check_evidence(evidence, payments)
    assert len(checks) == 14, checks
    assert all(good for _, good in checks), checks


def test_commitment_mismatch_fails():
    evidence, payments = make_fixture()
    evidence["draw_commitment"] = draw_commitment("a-different-seed")
    assert failed_labels(evidence, payments) == [
        "draw seed matches published commitment"]


def test_wrong_payout_recipient_fails():
    evidence, payments = make_fixture()
    payout = next(p for p in payments if p["hash"] == "payout-r1")
    payout["to"] = ACCOUNTS["member-1"] if payout["to"] != ACCOUNTS["member-1"] \
        else ACCOUNTS["member-2"]
    fails = failed_labels(evidence, payments)
    assert len(fails) == 1 and "round 1 pot" in fails[0], fails


def test_wrong_contribution_amount_fails():
    evidence, payments = make_fixture()
    payments[0]["amount"] = "9.0000000"
    fails = failed_labels(evidence, payments)
    assert len(fails) == 1 and "contribution" in fails[0], fails


def test_missing_transaction_fails():
    evidence, payments = make_fixture()
    payments = [p for p in payments if p["hash"] != "payout-r2"]
    fails = failed_labels(evidence, payments)
    assert len(fails) == 1 and "round 2 pot" in fails[0], fails


def test_wrong_memo_fails():
    evidence, payments = make_fixture()
    payments[0]["memo"] = "OA:c:r1:member-9"
    fails = failed_labels(evidence, payments)
    assert len(fails) == 1 and "contribution" in fails[0], fails


def test_swapped_payout_order_fails():
    evidence, payments = make_fixture()
    evidence = copy.deepcopy(evidence)
    evidence["payout_order"] = list(reversed(evidence["payout_order"]))
    fails = failed_labels(evidence, payments)
    assert len(fails) == 1 and "payout order" in fails[0], fails


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all tests passed")

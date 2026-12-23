"""Offline unit tests for the arisan logic. Run: python -m pytest tests/ -q
(or plain: PYTHONPATH=src python tests/test_core.py)"""
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from orbit_arisan.core import ArisanPlan, draw_commitment, draw_order  # noqa: E402

MEMBERS = ["member-1", "member-2", "member-3", "member-4"]


def test_draw_is_deterministic_permutation():
    order = draw_order(MEMBERS, "seed-123")
    assert sorted(order) == sorted(MEMBERS)
    assert order == draw_order(MEMBERS, "seed-123")


def test_commitment_hides_but_binds_seed():
    assert draw_commitment("seed-123") != draw_commitment("seed-124")
    assert len(draw_commitment("seed-123")) == 64


def test_pot_and_zero_net():
    plan = ArisanPlan.create(MEMBERS, Decimal("10"), "seed-123")
    assert plan.pot_xlm == Decimal("40")
    assert plan.rounds == 4
    for member in MEMBERS:
        assert plan.expected_net_xlm(member) == 0


def test_every_member_wins_exactly_once():
    plan = ArisanPlan.create(MEMBERS, Decimal("2.5"), "another-seed")
    assert sorted(plan.order) == sorted(MEMBERS)


def test_memos_fit_stellar_limit():
    plan = ArisanPlan.create(MEMBERS, Decimal("10"), "seed-123")
    for r in range(plan.rounds):
        assert len(plan.payout_memo(r).encode()) <= 28
        for member in MEMBERS:
            assert len(plan.contribution_memo(r, member).encode()) <= 28


def test_rejects_bad_input():
    for bad in (["only-one"], ["a", "a"]):
        try:
            draw_order(bad, "s")
            raise AssertionError("should have raised")
        except ValueError:
            pass
    try:
        ArisanPlan.create(MEMBERS, Decimal("0.00000001"), "s")  # 8 decimals
        raise AssertionError("should have raised")
    except ValueError:
        pass


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all tests passed")

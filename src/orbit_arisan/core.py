"""Pure ROSCA (arisan) logic for OrbitArisan.

No network access in this module: everything here is deterministic and
unit-testable offline. The Stellar layer lives in ``stellar_client.py``.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal


def draw_commitment(seed: str) -> str:
    """Hash commitment published before round 1 so the draw cannot be rigged."""
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def draw_order(member_ids: list[str], seed: str) -> list[str]:
    """Commit-reveal verifiable payout order: sort by sha256(seed + member_id).

    Anyone who knows the revealed seed can recompute the exact order and
    check it against the commitment published before the first round.
    """
    if len(set(member_ids)) != len(member_ids):
        raise ValueError("member_ids must be unique")
    if len(member_ids) < 2:
        raise ValueError("an arisan needs at least 2 members")
    return sorted(
        member_ids,
        key=lambda m: hashlib.sha256(f"{seed}:{m}".encode("utf-8")).hexdigest(),
    )


@dataclass(frozen=True)
class ArisanPlan:
    """One full arisan cycle: every member contributes every round,
    exactly one member receives the whole pot each round."""

    member_ids: tuple[str, ...]
    contribution_xlm: Decimal
    order: tuple[str, ...]  # payout order, one winner per round

    @classmethod
    def create(cls, member_ids: list[str], contribution_xlm: Decimal, seed: str) -> "ArisanPlan":
        if contribution_xlm <= 0:
            raise ValueError("contribution must be positive")
        # Stellar amounts carry at most 7 decimal places (stroops).
        if -contribution_xlm.as_tuple().exponent > 7:
            raise ValueError("contribution has more than 7 decimal places")
        return cls(
            member_ids=tuple(member_ids),
            contribution_xlm=contribution_xlm,
            order=tuple(draw_order(member_ids, seed)),
        )

    @property
    def rounds(self) -> int:
        return len(self.member_ids)

    @property
    def pot_xlm(self) -> Decimal:
        return self.contribution_xlm * len(self.member_ids)

    def winner(self, round_index: int) -> str:
        """Winner of a 0-based round."""
        return self.order[round_index]

    def contribution_memo(self, round_index: int, member_id: str) -> str:
        memo = f"OA:c:r{round_index + 1}:{member_id}"
        assert len(memo.encode()) <= 28, "Stellar text memo limit is 28 bytes"
        return memo

    def payout_memo(self, round_index: int) -> str:
        return f"OA:p:r{round_index + 1}:{self.winner(round_index)}"

    def expected_net_xlm(self, member_id: str) -> Decimal:
        """Net over a full cycle before network fees: exactly zero by design."""
        paid = self.contribution_xlm * self.rounds
        received = self.pot_xlm if member_id in self.order else Decimal(0)
        return received - paid

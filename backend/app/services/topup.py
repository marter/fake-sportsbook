"""Daily top-up, so a player who has lost their bankroll isn't stuck.

The rule: once every `topup_interval_hours` (24), a verified player whose money (balance plus
stakes in open bets) is under `topup_target_cents` ($100) can claim the difference. Open
stakes count so a player can't top up while money is still riding on bets, and the claim
only brings them back to the target, never above it.

The last claim is the newest DAILY_TOPUP ledger entry, so no extra column is needed. Claims
hold the user's row lock (`wallet.lock_user`) while checking and paying, so concurrent claims
can't both pay out.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import DateTime, cast, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.bet import Bet, BetStatus
from app.models.ledger import LedgerEntry, LedgerKind
from app.models.user import User
from app.services import verification, wallet


class TopUpUnavailable(Exception):
    pass


@dataclass(frozen=True)
class TopUpStatus:
    available: bool
    amount_cents: int  # what a claim pays now (0 when not available)
    target_cents: int
    open_stake_cents: int
    # When the next claim is allowed, if the player claimed within the interval.
    next_available_at: datetime | None
    reason: str | None  # why it isn't available


def _open_stake_cents(db: Session, user_id: uuid.UUID) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(Bet.stake_cents), 0)).where(
            Bet.user_id == user_id, Bet.status == BetStatus.PENDING
        )
    ) or 0


def _next_claim_at(db: Session, user_id: uuid.UUID, interval: timedelta) -> datetime | None:
    """When the user may claim again, or None if they haven't claimed within `interval`.

    Compared in the database: created_at is the DB server's now() without a time zone.
    """
    last_claim = cast(func.max(LedgerEntry.created_at), DateTime(timezone=True))
    return db.scalar(
        select(last_claim + interval).where(
            LedgerEntry.user_id == user_id,
            LedgerEntry.kind == LedgerKind.DAILY_TOPUP,
            LedgerEntry.created_at > func.now() - interval,
        )
    )


def status(db: Session, user: User) -> TopUpStatus:
    """Whether `user` can claim a top-up right now, and how much it would pay."""
    settings = get_settings()
    target = settings.topup_target_cents
    open_stake = _open_stake_cents(db, user.id)
    amount = max(target - user.balance_cents - open_stake, 0)
    next_at = _next_claim_at(db, user.id, timedelta(hours=settings.topup_interval_hours))

    reason = None
    if not verification.is_verified(user):
        reason = "Verify your email to claim a top-up"
    elif next_at is not None:
        reason = "You've already claimed today's top-up"
    elif amount == 0:
        dollars = f"${target / 100:,.2f}".removesuffix(".00")
        reason = f"Top-ups are for players with less than {dollars}, counting open bets"
    return TopUpStatus(
        available=reason is None,
        amount_cents=amount if reason is None else 0,
        target_cents=target,
        open_stake_cents=open_stake,
        next_available_at=next_at,
        reason=reason,
    )


def claim(db: Session, user_id: uuid.UUID) -> LedgerEntry:
    """Pays the top-up if the user is eligible. Caller commits; raises TopUpUnavailable."""
    user = wallet.lock_user(db, user_id)  # checked and paid under the lock: one claim wins
    current = status(db, user)
    if not current.available:
        assert current.reason is not None
        raise TopUpUnavailable(current.reason)
    return wallet.apply(db, user, current.amount_cents, LedgerKind.DAILY_TOPUP)

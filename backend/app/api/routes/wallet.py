from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.ledger import LedgerEntry
from app.models.user import User
from app.schemas.bet import LedgerEntryRead, TopUpStatusRead
from app.services import topup

router = APIRouter(prefix="/api/wallet", tags=["wallet"])


@router.get("/ledger", response_model=list[LedgerEntryRead])
def ledger(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[LedgerEntry]:
    """The user's balance history, newest first."""
    return list(
        db.scalars(
            select(LedgerEntry)
            .where(LedgerEntry.user_id == current.id)
            .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id)
            .limit(limit)
        ).all()
    )


@router.get("/topup", response_model=TopUpStatusRead)
def topup_status(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> topup.TopUpStatus:
    """Whether the user can claim the daily top-up now (see services/topup.py for the rule)."""
    return topup.status(db, current)


@router.post("/topup", response_model=LedgerEntryRead)
def claim_topup(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> LedgerEntry:
    try:
        entry = topup.claim(db, current.id)
    except topup.TopUpUnavailable as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return entry

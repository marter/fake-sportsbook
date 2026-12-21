from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.bet import Bet, BetStatus
from app.models.ledger import LedgerEntry, LedgerKind
from app.models.user import User
from tests.test_bets import balance, bet_payload, first_line


def lose_open_bets(db: Session) -> None:
    """Grades every open bet as lost (settlement itself is tested elsewhere)."""
    db.execute(
        update(Bet)
        .where(Bet.status == BetStatus.PENDING)
        .values(status=BetStatus.LOST, payout_cents=0)
    )
    db.commit()


def go_broke(client: TestClient, db: Session, headers: dict[str, str], keep_cents: int = 0):
    """Bets everything but `keep_cents` and loses it."""
    line = first_line(client, headers)
    stake = balance(client, headers) - keep_cents
    response = client.post("/api/bets", json=bet_payload(line, stake), headers=headers)
    assert response.status_code == 201, response.text
    lose_open_bets(db)


def ledger_matches_balance(db: Session) -> bool:
    user = db.scalars(select(User)).one()
    db.refresh(user)
    total = db.scalar(
        select(func.sum(LedgerEntry.amount_cents)).where(LedgerEntry.user_id == user.id)
    )
    return total == user.balance_cents


def test_not_available_with_money_left(client: TestClient, auth_headers: dict[str, str]) -> None:
    status = client.get("/api/wallet/topup", headers=auth_headers).json()
    assert status["available"] is False
    assert status["amount_cents"] == 0
    assert status["target_cents"] == 10_000
    assert "less than $100" in status["reason"]

    response = client.post("/api/wallet/topup", headers=auth_headers)
    assert response.status_code == 400
    assert balance(client, auth_headers) == 100_000


def test_claim_tops_up_to_target_once_per_day(
    client: TestClient, db: Session, auth_headers: dict[str, str]
) -> None:
    go_broke(client, db, auth_headers)
    status = client.get("/api/wallet/topup", headers=auth_headers).json()
    assert (status["available"], status["amount_cents"]) == (True, 10_000)

    response = client.post("/api/wallet/topup", headers=auth_headers)
    assert response.status_code == 200, response.text
    entry = response.json()
    assert (entry["kind"], entry["amount_cents"], entry["balance_after_cents"]) == (
        "daily_topup",
        10_000,
        10_000,
    )
    assert balance(client, auth_headers) == 10_000
    assert ledger_matches_balance(db)

    # Lose it again the same day: no second top-up until 24h after the first.
    go_broke(client, db, auth_headers)
    status = client.get("/api/wallet/topup", headers=auth_headers).json()
    assert status["available"] is False
    assert status["next_available_at"] is not None
    assert client.post("/api/wallet/topup", headers=auth_headers).status_code == 400
    assert balance(client, auth_headers) == 0

    # A day later it's available again.
    db.execute(
        update(LedgerEntry)
        .where(LedgerEntry.kind == LedgerKind.DAILY_TOPUP)
        .values(created_at=LedgerEntry.created_at - timedelta(hours=24, seconds=1))
    )
    db.commit()
    assert client.post("/api/wallet/topup", headers=auth_headers).status_code == 200
    assert balance(client, auth_headers) == 10_000
    assert ledger_matches_balance(db)


def test_open_stakes_count_toward_the_target(
    client: TestClient, db: Session, auth_headers: dict[str, str]
) -> None:
    go_broke(client, db, auth_headers, keep_cents=8_000)  # $80 left
    line = first_line(client, auth_headers)
    client.post("/api/bets", json=bet_payload(line, 5_000), headers=auth_headers)  # $50 riding

    # $30 balance + $50 open = $80, so the top-up is the missing $20.
    status = client.get("/api/wallet/topup", headers=auth_headers).json()
    assert (status["available"], status["amount_cents"], status["open_stake_cents"]) == (
        True,
        2_000,
        5_000,
    )
    assert client.post("/api/wallet/topup", headers=auth_headers).json()["amount_cents"] == 2_000
    assert balance(client, auth_headers) == 5_000


def test_money_on_open_bets_blocks_a_top_up(
    client: TestClient, db: Session, auth_headers: dict[str, str]
) -> None:
    line = first_line(client, auth_headers)
    client.post("/api/bets", json=bet_payload(line, 100_000), headers=auth_headers)  # all in
    assert balance(client, auth_headers) == 0
    assert client.get("/api/wallet/topup", headers=auth_headers).json()["available"] is False
    assert client.post("/api/wallet/topup", headers=auth_headers).status_code == 400


def test_target_comes_from_settings(
    client: TestClient, db: Session, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "topup_target_cents", 2_500)
    go_broke(client, db, auth_headers)
    assert client.post("/api/wallet/topup", headers=auth_headers).json()["amount_cents"] == 2_500


@pytest.mark.usefixtures("verification_on")
def test_unverified_users_cannot_claim(client: TestClient, db: Session) -> None:
    token = client.post(
        "/api/auth/register",
        json={"email": "new@example.com", "password": "hunter22!", "display_name": "New"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user = db.scalars(select(User)).one()
    user.balance_cents = 0  # however they got there
    db.commit()

    status = client.get("/api/wallet/topup", headers=headers).json()
    assert status["available"] is False
    assert "Verify" in status["reason"]
    assert client.post("/api/wallet/topup", headers=headers).status_code == 400


def test_top_up_is_not_betting_profit(
    client: TestClient, db: Session, auth_headers: dict[str, str]
) -> None:
    go_broke(client, db, auth_headers)
    assert client.post("/api/wallet/topup", headers=auth_headers).status_code == 200

    [row] = client.get("/api/leaderboard", headers=auth_headers).json()
    assert row["profit_cents"] == -100_000  # the lost bet, not offset by the $100 top-up
    assert row["staked_cents"] == 100_000


def test_concurrent_claims_pay_once(
    client: TestClient, db: Session, engine, auth_headers: dict[str, str]
) -> None:
    """Five simultaneous claims, each in its own DB session: exactly one may pay."""
    from concurrent.futures import ThreadPoolExecutor

    from sqlalchemy.orm import sessionmaker

    from app.core.db import get_db
    from app.main import app

    go_broke(client, db, auth_headers)
    Session_ = sessionmaker(bind=engine)

    def per_request_session():
        session = Session_()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = per_request_session

    def claim(_: int) -> int:
        return client.post("/api/wallet/topup", headers=auth_headers).status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = sorted(pool.map(claim, range(5)))

    assert codes == [200, 400, 400, 400, 400]
    assert balance(client, auth_headers) == 10_000
    with Session_() as fresh:
        entries = fresh.scalars(
            select(LedgerEntry).where(LedgerEntry.kind == LedgerKind.DAILY_TOPUP)
        ).all()
    assert len(entries) == 1

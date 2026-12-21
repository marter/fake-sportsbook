from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.test_bets import bet_payload, first_line


def assert_now_with_offset(value: str) -> None:
    """An API timestamp must carry its UTC offset, or browsers read it as local time."""
    parsed = datetime.fromisoformat(value)
    assert parsed.tzinfo is not None, value
    assert abs(parsed - datetime.now(UTC)) < timedelta(minutes=1)


def test_created_at_is_sent_with_a_time_zone(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    line = first_line(client, auth_headers)
    bet = client.post("/api/bets", json=bet_payload(line), headers=auth_headers).json()["bet"]
    assert_now_with_offset(bet["created_at"])
    for entry in client.get("/api/wallet/ledger", headers=auth_headers).json():
        assert_now_with_offset(entry["created_at"])

from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    environment: str = "local"
    database_url: str = (
        "postgresql+psycopg://sportsbook:sportsbook@localhost:5433/fake_sportsbook"
    )
    jwt_secret_key: str = "change-me-in-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    cors_origins: list[str] = ["http://localhost:5174"]

    # Play money every new account starts with ($1,000.00).
    starting_balance_cents: int = 100_000
    # Registration closes once this many accounts exist. Keeps the public site to friends.
    max_users: int = 5
    # Daily top-up: once every `topup_interval_hours`, a player whose balance plus stakes in
    # open bets is under `topup_target_cents` can claim the difference ($100 by default).
    topup_target_cents: int = 10_000
    topup_interval_hours: int = 24

    # Email verification. New accounts must verify before betting; unverified accounts
    # are deleted after `unverified_account_ttl_hours` so they don't hold a sign-up slot.
    email_verification_required: bool = True
    email_backend: str = "console"  # "console" (logs the email), "resend", or "memory" (tests)
    resend_api_key: str = ""
    email_from: str = "Fake Sportsbook <no-reply@martinteran.me>"
    app_base_url: str = "http://localhost:5174"  # used to build links in emails
    verification_token_ttl_hours: int = 24
    unverified_account_ttl_hours: int = 48

    # The Odds API. With no key set, odds load from fixtures/nfl_odds.json instead.
    odds_api_key: str = ""
    odds_api_base_url: str = "https://api.the-odds-api.com/v4"
    # Leagues offered (see app/sports.py), e.g. ENABLED_SPORTS=nfl,nba,mlb. Out-of-season
    # ones show as dimmed tabs; leave one out entirely to hide its tab and never fetch it.
    enabled_sports: Annotated[list[str], NoDecode] = ["nfl", "nba", "mlb", "wnba"]
    odds_bookmaker: str = "draftkings"
    # Credits in our Odds API plan per month (free plan: 500). Shown on the admin page.
    odds_api_monthly_credits: int = 500
    # Odds are refetched at most this often. Each refetch costs 3 credits (3 markets), so
    # daily is ~90 of the free plan's 500 monthly credits.
    odds_cache_hours: int = 24
    # Settlement: call a sport's scores endpoint (2 credits) at most this often while any bet
    # is waiting on one of its games. (How long after kickoff to start: see app/sports.py.)
    scores_min_interval_minutes: int = 30
    # Stop spending credits on a game with no final score this long after kickoff (postponed,
    # cancelled...); it shows up on the admin page instead, where its bets can be voided.
    settlement_give_up_hours: int = 24
    # Where final scores come from: "espn" (free; The Odds API only as a fallback) or
    # "odds_api" (2 credits per check). See services/espn.py.
    scores_source: str = "espn"
    # With ESPN: call The Odds API for a sport at most this often, and only when ESPN is down
    # or still doesn't list a game this long after it should have ended.
    scores_fallback_hours: int = 3
    # Skip Odds API score checks once it reports fewer credits than this, so the daily odds
    # refresh still has room. (ESPN score checks carry on.)
    scores_min_credits: int = 50
    # Player props are fetched for a game the first time someone opens them, but only once
    # kickoff is this close (lines are rarely posted earlier).
    props_window_hours: int = 48

    # Background worker (app.worker): how often it refreshes odds and settles bets.
    worker_interval_seconds: int = 900


    @field_validator("enabled_sports", mode="before")
    @classmethod
    def _split_sports(cls, value: object) -> object:
        if isinstance(value, str):
            return [s.strip().lower() for s in value.split(",") if s.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

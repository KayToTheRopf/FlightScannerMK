from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from src.deal_page import get_deals_page_url, render_deals_page, write_deals_page
from src.models import EvaluatedDeal, FlightOffer
from src.notifiers.discord import DiscordNotifier
from src.run_search import dispatch_notifications


def _deal() -> EvaluatedDeal:
    offer = FlightOffer(
        origin="MUC",
        origin_name="München",
        destination="LIS",
        destination_name="<Lissabon>",
        destination_country="Portugal",
        outbound_date="2026-11-12",
        inbound_date="2026-11-19",
        price_eur=89.0,
        airline="TAP",
        provider="travelpayouts",
        booking_url="https://example.com/book",
        is_wishlist=True,
    )
    return EvaluatedDeal(
        offer=offer,
        threshold_eur=115.0,
        historical_avg_eur=160.0,
        discount_vs_avg_percent=44.0,
        discount_vs_threshold_percent=22.6,
        deal_score=90.0,
        reason="<40% unter dem Durchschnitt>",
        exclude_url="https://github.com/example/repo/issues/new?title=exclude%3ALIS",
    )


def test_get_deals_page_url_uses_repository_and_custom_url() -> None:
    assert get_deals_page_url("owner/flight-deals") == "https://owner.github.io/flight-deals/"
    assert get_deals_page_url("owner/owner.github.io") == "https://owner.github.io/"
    assert get_deals_page_url(configured_url="https://example.com/deals///?ignored=yes") == (
        "https://example.com/deals/"
    )
    assert get_deals_page_url(configured_url="http://example.com/deals") == ""
    assert get_deals_page_url(configured_url="https://user@example.com/deals") == ""


def test_render_deals_page_escapes_text_and_disables_unsafe_links() -> None:
    deal = _deal()
    deal.offer.booking_url = "javascript:alert(1)"
    page = render_deals_page([deal], datetime(2026, 1, 2, tzinfo=timezone.utc))

    assert "<Lissabon>" not in page
    assert "&lt;Lissabon&gt;" in page
    assert "&lt;40% unter dem Durchschnitt&gt;" in page
    assert 'href="javascript:alert(1)"' not in page
    assert 'class="button button-disabled"' in page
    assert 'href="https://github.com/example/repo/issues/new?title=exclude%3ALIS"' in page
    assert "02.01.2026 00:00 UTC" in page


def test_write_deals_page_creates_parent_directory(tmp_path: Path) -> None:
    destination = tmp_path / "site" / "index.html"

    write_deals_page([_deal()], destination)

    assert destination.is_file()
    assert "1 Schnäppchen gefunden" in destination.read_text(encoding="utf-8")


def test_discord_notifier_is_disabled_even_with_webhook(monkeypatch) -> None:
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.test/webhook")

    def unexpected_request(*args, **kwargs):
        raise AssertionError("No Discord request may be sent")

    monkeypatch.setattr("requests.sessions.Session.request", unexpected_request)
    notifier = DiscordNotifier(webhook_url="https://example.test/webhook")
    assert not notifier.send_deals([_deal()])
    assert not notifier.send_deal_summary([_deal()], "https://owner.github.io/repo/")


def test_dispatch_ignores_legacy_discord_config_but_preserves_github(monkeypatch) -> None:
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.test/webhook")
    sent = []
    monkeypatch.setattr("src.run_search.GitHubIssueNotifier.send_deals",
                        lambda self, deals: sent.extend(deals) or True)
    def unexpected_request(*args, **kwargs):
        raise AssertionError("No Discord request may be sent")
    monkeypatch.setattr("requests.sessions.Session.request", unexpected_request)
    sent_channels = dispatch_notifications(
        {"notifications": {"discord": {"enabled": True}, "github_issue": {"enabled": True}, "email": {"enabled": False}}},
        [_deal()],
    )
    assert sent_channels == 1
    assert len(sent) == 1
    assert dispatch_notifications({"notifications": {"discord": {"enabled": True}, "github_issue": {"enabled": False}, "email": {"enabled": False}}}, [_deal()]) == 0


def test_render_deals_page_displays_exclusions_and_wishlist() -> None:
    page = render_deals_page(
        [_deal()],
        generated_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
        paused_until="2026-11-20",
        blacklist={
            "excluded_airports": ["BNX", "TIA"],
            "excluded_cities": ["Banja Luka", "Skopje"],
            "excluded_countries": ["Albanien"],
        },
        excluded_deals=["FMM-BNX:2026-12-05:2026-12-11"],
        wishlist_destinations=[
            {"code": "PMI", "name": "Palma de Mallorca", "country": "Spanien", "max_price_eur": 65.0},
        ],
        departure_airports=[
            {"code": "FMM", "name": "Memmingen", "max_explore_price_eur": 55.0},
        ],
    )

    assert "Pausiert bis einschl. 2026-11-20" in page
    assert "Ausgeschlossene Ziele &amp; Deals (Blacklist)" in page
    assert "6 Ausschlüsse aktiv" in page
    assert "BNX (Banja Luka)" in page
    assert "TIA (Tirana)" in page
    assert "Skopje" in page
    assert "Albanien" in page
    assert "FMM-BNX:2026-12-05:2026-12-11" in page
    assert "Palma de Mallorca (PMI, Spanien) ≤ 65 €" in page
    assert "1 Wunschziele aktiv" in page
    assert "unwatch%3APMI" in page
    assert 'id="wishlist-code-input"' in page
    assert 'id="wishlist-price-input"' in page
    assert 'id="wishlist-name-input"' in page
    assert "saveWishlistFromInput()" in page
    assert "Memmingen (FMM) · Explore ≤ 55 €" in page
    assert "Test-Discord senden" not in page
    assert "sendTestDiscord(this.href)" not in page
    assert "Radar aktiv (1x wöchentlich)" in render_deals_page([_deal()])



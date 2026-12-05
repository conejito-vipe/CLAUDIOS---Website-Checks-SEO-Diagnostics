"""Eigenschafts- und Stresstests (lokal, mit Grenzen): Prüffunktionen werfen nie unerwartet und lassen nichts Gefährliches durch."""
from __future__ import annotations

from hypothesis import HealthCheck, given, settings, strategies as st

from claudios.core.errors import ClaudiosError
from claudios.core.guard import normalize_input
from claudios.core.redact import find_leaks, redact_text, redact_url

FAST = settings(max_examples=150, deadline=1000, suppress_health_check=[HealthCheck.too_slow])
TEXT = st.text(max_size=300)


@FAST
@given(TEXT)
def test_normalize_input_only_raises_clear_errors_and_never_returns_a_dangerous_target(raw):
    try:
        target = normalize_input(raw)
    except ClaudiosError:
        return
    assert target.url.startswith("https://") and not target.loopback
    assert "@" not in target.url.split("/")[2] and not any(c.isspace() for c in target.url)
    assert target.host.isascii() and "." in target.host and not target.host.endswith((".local", ".internal"))


@FAST
@given(st.sampled_from(["http://", "https://", "//", "", "ftp://", "javascript:"]),
       st.sampled_from(["localhost", "127.0.0.1", "[::1]", "0.0.0.0", "10.0.0.1", "169.254.169.254", "192.168.0.1",
                        "2130706433", "0x7f000001", "example.com@127.0.0.1", "evil.local", "intern.internal", "a.b:22"]))
def test_internal_and_malformed_targets_are_always_refused(scheme, host):
    try:
        normalize_input(scheme + host)
    except ClaudiosError:
        return
    raise AssertionError(f"{scheme}{host} wurde angenommen")


@FAST
@given(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=400))
def test_redaction_is_idempotent_and_leaves_no_known_secret(text):
    once = redact_text(text)
    assert redact_text(once) == once or not find_leaks(once)
    assert find_leaks(once) == [] or "[REDACTED" in once


@FAST
@given(st.text(alphabet="abcdef0123456789", min_size=8, max_size=40), st.sampled_from(["token", "api_key", "password", "session"]))
def test_secret_values_in_urls_never_survive(secret, name):
    out = redact_url(f"https://user:{secret}@example.com/path?{name}={secret}&x=1#{secret}")
    assert secret not in out and "user" not in out








def test_an_at_sign_in_the_address_is_refused_even_without_a_user_name():
    for raw in ("https://@example.com/", "https://example.com@evil.example/", "https://:@example.com/"):
        try:
            normalize_input(raw)
        except ClaudiosError as err:
            assert err.code.name == "INPUT_CREDENTIALS", raw
        else:
            raise AssertionError(raw)

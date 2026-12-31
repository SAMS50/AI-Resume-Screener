import pytest

from rolefit.core.settings import Settings

READY = {
    "ai_analysis_enabled": True,
    "gemini_api_key": "test-key-value",
    "gemini_billing_confirmed": True,
}


def make_settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def test_gemini_needs_every_safeguard():
    assert make_settings(**READY).can_use_gemini
    assert not make_settings().can_use_gemini


@pytest.mark.parametrize(
    "change",
    [
        {"ai_analysis_enabled": False},
        {"gemini_api_key": ""},
        {"gemini_billing_confirmed": False},
    ],
)
def test_one_missing_safeguard_keeps_gemini_off(change):
    assert not make_settings(**READY | change).can_use_gemini


def test_api_key_is_hidden_when_settings_are_printed():
    assert "test-key-value" not in repr(make_settings(**READY))


def test_accounts_need_a_long_signing_secret():
    with pytest.raises(ValueError, match="JWT_SECRET"):
        make_settings(database_url="sqlite://", jwt_secret="short")

    assert make_settings(database_url="sqlite://", jwt_secret="x" * 32).has_accounts
    assert not make_settings().has_accounts

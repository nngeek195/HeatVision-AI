from app.config import Settings


def make_settings(**overrides) -> Settings:
    # _env_file=None: tests must never read the real project .env
    base = dict(
        fortyguard_api_key="fg-test-key",
        qwen_api_base="https://qwen.example/v1",
        qwen_api_key="qwen-test-key",
        qwen_model_name="qwen4-35b-a3b",
        next_public_supabase_url="https://abcdefgh.supabase.co",
        supabase_secret_key="sb_secret_test",
    )
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_complete_settings_have_no_missing_required():
    assert make_settings().missing_required() == []


def test_missing_required_reports_env_var_names_only():
    settings = make_settings(fortyguard_api_key=None, supabase_secret_key="")
    assert settings.missing_required() == ["FORTYGUARD_API_KEY", "SUPABASE_SECRET_KEY"]


def test_secrets_are_masked_in_repr():
    text = repr(make_settings())
    for secret in ("fg-test-key", "qwen-test-key", "sb_secret_test"):
        assert secret not in text


def test_supabase_rest_url_is_derived_from_project_url():
    assert make_settings().supabase_rest_url == "https://abcdefgh.supabase.co/rest/v1"
    assert make_settings(next_public_supabase_url="https://x.supabase.co/").supabase_rest_url == (
        "https://x.supabase.co/rest/v1"
    )
    assert make_settings(next_public_supabase_url=None).supabase_rest_url is None

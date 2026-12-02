from app.db import clean_url


def test_clean_url_drops_vercel_supa_param_and_requires_ssl():
    url = "postgres://u:p%40ss@aws-0-eu.pooler.supabase.com:6543/postgres?supa=base-pooler.x"
    out = clean_url(url)
    assert "supa=" not in out and "sslmode=require" in out
    assert out.startswith(
        "postgres://u:p%40ss@aws-0-eu.pooler.supabase.com:6543/postgres"
    )


def test_clean_url_keeps_existing_sslmode_and_skips_localhost():
    assert (
        clean_url("postgres://u@h.supabase.com/db?sslmode=verify-full")
        == "postgres://u@h.supabase.com/db?sslmode=verify-full"
    )
    assert "sslmode" not in clean_url("postgresql://postgres@127.0.0.1:5432/test")

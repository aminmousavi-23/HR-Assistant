from hr_assistant.infrastructure.postgres.engine import build_database_url


def test_special_characters_in_password_are_escaped() -> None:
    url = build_database_url(
        host="127.0.0.1",
        port=5432,
        user="hr",
        password="p@ss:/w#rd",
        database="hr_assistant",
    )

    rendered = url.render_as_string(hide_password=False)

    assert rendered.startswith("postgresql+asyncpg://hr:")
    assert "p%40ss" in rendered  # '@' must be percent-encoded
    assert url.password == "p@ss:/w#rd"  # the original value is preserved


def test_password_is_hidden_when_url_is_printed() -> None:
    url = build_database_url(
        host="127.0.0.1", port=5432, user="hr", password="supersecret", database="db"
    )

    assert "supersecret" not in str(url)

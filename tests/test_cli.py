import persona_framework.cli.main as cli


def test_selftest(settings, monkeypatch):
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    assert cli.main(["self-test"]) == 0
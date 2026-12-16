"""Optional public app link: invalid settings stay inert and never disclose credentials."""
import importlib.util
import json
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def server(monkeypatch):
    monkeypatch.delenv("OKO_TAIL_APP_URL", raising=False)
    spec = importlib.util.spec_from_file_location("oko_tail_app_url", Path(__file__).with_name("oko-tail.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "main_session", lambda db: "s")
    monkeypatch.setattr(mod, "sessions_list", lambda db: [])
    return mod


@pytest.mark.parametrize("value,valid", [
    ("", True),
    ("https://hermes.example.com/", True),
    ("http://example.com:8080/app?q=one&other=two#home", True),
    ("https://[::1]:8080/", True),
    ("javascript:alert(1)", False),
    ("https://user:password@example.com/", False),
    ("https://user@example.com/", False),
    ("https://@example.com/", False),
    ("not a URL", False),
    ("/relative", False),
    ("//example.com", False),
    ("https://", False),
    ("https://[broken/", False),
    ("https://example.com:invalid/", False),
    ("https://example.com:65536/", False),
    ("https://example.com/\npath", False),
    ("https://example.com\\@other.example/", False),
])
def test_app_url_config(server, monkeypatch, capsys, value, valid):
    url, error = server.parse_app_url(value)
    assert url == (value if valid else "")
    assert bool(error) == (not valid)
    monkeypatch.setenv("OKO_TAIL_APP_URL", value)
    monkeypatch.setattr(server, "APP_URL", url)
    monkeypatch.setattr(server, "APP_URL_ERROR", error)
    args = SimpleNamespace(db="unused", interval=1, env="unused", gateway="unused", session="s", serve=9120)
    cfg = server.boot_cfg(args, "s")
    assert cfg.get("app_url", "") == url
    assert ("app_url" in cfg) == bool(url)

    # --check is local and never prints an invalid address (it may contain credentials).
    monkeypatch.setattr(server, "db_check", lambda db: (True, "test database"))
    monkeypatch.setattr(server, "_api_key", lambda path: "")
    monkeypatch.setattr(server, "gateway_up", lambda *a, **kw: False)
    monkeypatch.setattr(server, "SHARES", "")
    monkeypatch.setattr(server, "HOST", "127.0.0.1")
    monkeypatch.setattr(server, "auth_config", lambda: {"user": "", "header": ""})
    monkeypatch.setattr(server, "proxy_secret", lambda auth: b"")
    monkeypatch.delenv("OKO_TAIL_PROXY_SECRET_FILE", raising=False)
    assert server.check(args) == 0
    row = next(line for line in capsys.readouterr().out.splitlines() if "app url" in line)
    assert row.startswith("ok" if valid else "warn")
    assert ("button hidden" in row) == (not valid)
    if not valid:
        assert value not in row

    listener = MagicMock()
    monkeypatch.setattr(server, "ThreadingHTTPServer", listener)
    server.serve(args)
    listener.return_value.serve_forever.assert_called_once()
    warning = capsys.readouterr().err
    assert ("OKO_TAIL_APP_URL" in warning) == (not valid)
    if not valid:
        assert value not in warning


def test_app_url_page_escaping(server, monkeypatch):
    url = 'https://example.com/?q=</script><script>alert("x")</script>&a=1'
    assert server.parse_app_url(url) == (url, "")
    monkeypatch.setattr(server, "APP_URL", url)
    page = server.page(SimpleNamespace(db="unused", interval=1), "s")
    cfg = re.search(r'<script id=cfg[^>]*>(.*?)</script>', page, re.S).group(1)
    assert "<" not in cfg
    assert json.loads(cfg)["app_url"] == url


def test_app_url_unset(server):
    assert server.APP_URL == server.APP_URL_ERROR == ""
    assert "app_url" not in server.boot_cfg(SimpleNamespace(db="unused", interval=1), "s")

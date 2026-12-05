import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.llm.fake import FakeLlm
from app.main import create_app
from app.stt.fake import FakeStt

SECRET = "s3cret"


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    created = []

    def _make(script=None, llm=None, **overrides):
        fake_stt = FakeStt(script)
        fake_llm = llm or FakeLlm()
        monkeypatch.setattr("app.main.make_stt", lambda _c: fake_stt)
        monkeypatch.setattr("app.main.make_llm", lambda _c: fake_llm)
        opts = {"stt_provider": "fake", "llm_provider": "fake", "app_secret": SECRET,
                "database_url": f"sqlite:///{tmp_path / 't.db'}", **overrides}
        cfg = Settings(_env_file=None, **opts)
        client = TestClient(create_app(cfg))
        client.headers.update({"Authorization": f"Bearer {SECRET}"})
        client.fake_llm = fake_llm  # type: ignore[attr-defined]
        client.fake_stt = fake_stt  # type: ignore[attr-defined]
        created.append(client)
        return client

    yield _make
    for c in created:
        c.app.state.db.dispose()

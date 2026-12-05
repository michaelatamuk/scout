
import pytest

from scout.application.context import open_context
from scout.config import load_settings


@pytest.fixture()
def settings(tmp_path):
    return load_settings(home=tmp_path)


@pytest.fixture()
def ctx(settings):
    return open_context(settings=settings, home=settings.home)


@pytest.fixture()
def demo_ctx(ctx):
    from scout.application.demo import seed_demo

    seed_demo(ctx)
    return ctx


@pytest.fixture()
def fake_http():
    class FakeHttp:
        def __init__(self, json_payload=None, text_payload=""):
            self.json_payload = json_payload
            self.text_payload = text_payload
            self.calls = []

        def get_json(self, url, params=None):
            self.calls.append((url, params))
            return self.json_payload

        def get_text(self, url, params=None, max_bytes=5_000_000):
            self.calls.append((url, params))
            return self.text_payload

        def close(self):
            pass

    return FakeHttp

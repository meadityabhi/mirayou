"""Kourier, BharatCode and NeoNode: model resellers on the Chat Completions wire.

Each answers /chat/completions like any vLLM or OpenRouter server, so none got
an adapter of its own: a base URL, one key variable, a name for the app, and the
coordinate grid its models point on. That last one is the bug they would have
shipped with. `model_space` knew only the ids a first-party adapter pinned, so a
resold `deepseek` or `glm` id was planned in screenshot pixels and missed its
target vertically, the failure providers/deepseek.py measures. Everything here is
offline: the request is built by the real adapter and `httpx.MockTransport`
answers it, so no key or frame leaves this computer.
"""

import asyncio
import json
import re
from pathlib import Path

import httpx
import pytest

from freefall import cli, first_model
from freefall.commands import NORM1000, PIXELS, Command, coordinate_space, model_space, parse_all
from freefall.config import DEFAULT_BASE_URLS, DEFAULT_KEY_ENVS, ROUTING_VENDORS, Config
from freefall.providers import VENDORS, _http, get_provider
from freefall.providers.base import Message
from freefall.providers.deepseek import DeepSeekProvider
from freefall.providers.openai_compatible import OpenAICompatibleProvider
from freefall.server.dispatch import MissingKey, VENDOR_NAMES
from freefall.types import Frame

# vendor, the model the app and the brain default to, its key variable, its host.
RESELLERS = (
    ("kourier", "deepseek-v4.1-flash", "KOURIER_API_KEY", "https://api.kourier.sh/v1"),
    ("bharatcode", "glm-5.3-flash", "BHARATCODE_API_KEY", "https://bharatcode.ai/api/model/v1"),
    ("neonode", "glm-5.3", "NEONODE_API_KEY", "https://reseller.neonode.cloud/v1"),
)
VENDOR_CASES = pytest.mark.parametrize("vendor,model,env,url", RESELLERS)
FRAME = Frame(b"jpg", 4, 2, 0.0)
# A planner frame: 500 on the 0-1000 grid is the middle of it.
W, H = 1920, 1080


@pytest.fixture
def no_reseller_keys(monkeypatch):
    """No key from whoever runs the suite, and one place to set a synthetic one.

    FREEFALL_APP_KEYS is cleared too: the app's missing-key wording drops the
    variable name, and these tests ask for it."""
    for name in [env for _, _, env, _ in RESELLERS] + ["OPENAI_COMPATIBLE_API_KEY", "FREEFALL_APP_KEYS"]:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.fixture
def mock(monkeypatch):
    seen = []

    def install(handler):
        def wrapped(request):
            seen.append(request)
            return handler(request)

        c = httpx.AsyncClient(transport=httpx.MockTransport(wrapped))
        monkeypatch.setattr(_http, "client", lambda base_url="": c)
        return seen

    return install


def sse(events):
    body = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"
    return httpx.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})


def collect(provider):
    async def go():
        return [chunk async for chunk in provider.stream([Message("user", "ok")], images=(FRAME,), max_tokens=20)]

    return asyncio.run(go())


def test_each_reseller_is_a_registered_vendor_without_its_own_adapter():
    for vendor, _, env, url in RESELLERS:
        assert VENDORS[vendor] == "openai_compatible", "no new adapter"
        assert DEFAULT_KEY_ENVS[vendor] == [env], "its own variable, never a shared one"
        assert DEFAULT_BASE_URLS[vendor] == url
        # Their model ids carry no company prefix, so there is no upstream to
        # name: the shop the user keyed is the one that gets the screen.
        assert vendor not in ROUTING_VENDORS


@VENDOR_CASES
def test_the_provider_is_the_compatible_adapter_with_its_key_and_url(no_reseller_keys, vendor, model, env, url):
    no_reseller_keys.setenv(env, "-".join(["synthetic", vendor, "token"]))
    p = get_provider(f"{vendor}:{model}", Config())
    assert isinstance(p, OpenAICompatibleProvider)
    assert (p.vendor, p.model, p.name) == (vendor, model, f"{vendor}:{model}")
    assert p.base_url == url
    assert p.headers()["authorization"].startswith("Bearer synthetic-")
    assert Config().api_key_source(vendor) == env


@VENDOR_CASES
def test_the_plan_request_reaches_the_resellers_endpoint(mock, no_reseller_keys, vendor, model, env, url):
    seen = mock(lambda r: sse([{"choices": [{"delta": {"content": "wait 1\n"}}]}]))
    no_reseller_keys.setenv(env, "-".join(["synthetic", vendor, "token"]))
    assert collect(get_provider(f"{vendor}:{model}", Config())) == ["wait 1\n"]
    assert str(seen[0].url) == f"{url}/chat/completions"
    assert json.loads(seen[0].content)["model"] == model


def test_one_shops_key_never_reaches_another_server(no_reseller_keys):
    no_reseller_keys.setenv("KOURIER_API_KEY", "synthetic-kourier-token")
    no_reseller_keys.setenv("OPENAI_COMPATIBLE_API_KEY", "synthetic-generic-token")
    assert "authorization" in get_provider("kourier:deepseek-v4.1-flash", Config()).headers()
    for spec in ("bharatcode:glm-5.3-flash", "neonode:glm-5.3", "ollama:qwen2.5vl:7b"):
        assert "authorization" not in get_provider(spec, Config()).headers(), spec


@pytest.mark.parametrize("model", ["deepseek-v4.1-flash", "glm-5.3", "glm-5.3-flash", "z-ai/glm-5.3"])
def test_resold_deepseek_and_glm_ids_point_on_the_grid(model):
    assert model_space(model) == NORM1000


@pytest.mark.parametrize("model", ["qwen2.5vl:7b", "qwen3:4b", "llama3.2-vision", "gpt-oss:120b"])
def test_the_pixel_models_stay_in_pixels(model):
    assert model_space(model) == PIXELS


def test_gemini_still_writes_the_grid():
    assert model_space("gemini-3.1-flash-lite") == NORM1000
    assert coordinate_space(get_provider("openrouter:google/gemini-3.1-flash-lite", Config()), "auto") == NORM1000


@pytest.mark.parametrize("spec", ["kourier:deepseek-v4.1-flash", "bharatcode:glm-5.3-flash", "neonode:glm-5.3"])
def test_a_resold_grid_model_click_lands_in_the_frame(spec):
    """What the rule is for: `click 500 500` is the middle of the screen, not a
    point in its top-left quarter."""
    space = coordinate_space(get_provider(spec, Config()), "auto")
    assert space == NORM1000
    (cmd,) = parse_all("click 500 500", width=W, height=H, space=space)
    assert isinstance(cmd, Command)
    assert (cmd.args["x"], cmd.args["y"]) == (960, 540)


def test_the_first_party_deepseek_override_still_says_so():
    provider = get_provider("deepseek:deepseek-flash", Config())
    assert isinstance(provider, DeepSeekProvider)
    # The two rules agree rather than contradict.
    assert provider.coordinate_space == model_space("deepseek-flash") == NORM1000
    # The override is not dead weight: an id with no known prefix, served by
    # DeepSeek, is still planned on the grid.
    assert DeepSeekProvider("vision-router", None, "https://api.deepseek.com").coordinate_space == NORM1000


@pytest.mark.parametrize(
    "vendor,display", [("kourier", "Kourier"), ("bharatcode", "BharatCode"), ("neonode", "NeoNode")]
)
def test_the_clients_name_each_reseller_by_its_own_shop(vendor, display):
    assert VENDOR_NAMES[vendor] == display


def test_a_missing_key_names_the_shop_and_its_variable(no_reseller_keys):
    error = MissingKey("bharatcode", "BHARATCODE_API_KEY", "linux")
    assert str(error).startswith("No key for BharatCode.")
    assert "BHARATCODE_API_KEY" in str(error)


def test_the_brain_and_the_app_default_to_the_same_model():
    """doctor --ping, the app's Settings default and the key report agree."""
    static = dict(first_model.STATIC_DEFAULTS)
    for vendor, model, env, _ in RESELLERS:
        assert static[vendor] == model
        assert cli.DEFAULT_PING_MODELS[vendor] == f"{vendor}:{model}"
        assert cli.KEY_ENV_FOR[vendor] == env
        assert cli.APP_PROVIDERS[VENDOR_NAMES[vendor].lower()] == vendor


def test_the_app_checks_keys_where_the_brain_sends_them():
    """KeyCheck.swift repeats the brain's base URLs because Swift cannot read
    Python. If one moves alone the app proves a key at one host and the brain
    then sends it to another, so a saved key would be checked in the wrong place.
    """
    text = (Path(__file__).resolve().parents[1] / "app/Sources/FreefallCore/KeyCheck.swift").read_text()
    checked = dict(re.findall(r'Route\(vendor: "([a-z-]+)", base: "([^"]+)"', text))
    for vendor, base in sorted(checked.items()):
        brain = DEFAULT_BASE_URLS[vendor]
        assert base == brain, f"the app checks {vendor} at {base}, the brain sends to {brain}"
    for vendor, _, _, url in RESELLERS:
        assert checked.get(vendor) == url, f"{vendor} is not checked at the brain's address"

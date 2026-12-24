import pytest
from evalforge import provider as prov


class FakeClient:
    """Stands in for the OpenAI client. Records how it was built and what it was asked."""
    built = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        FakeClient.built.append(kwargs)
        self.calls = []
        self.fail_with = []
        outer = self

        class Completions:
            def create(self, **args):
                outer.calls.append(dict(args))
                if outer.fail_with:
                    raise Exception(outer.fail_with.pop(0))
                return Reply()

        class Chat:
            completions = Completions()

        self.chat = Chat()


class Reply:
    class Choice:
        class Message:
            content = "hello"
        message = Message()
    choices = (Choice(),)
    usage = None


@pytest.fixture(autouse=True)
def fake_openai(monkeypatch):
    FakeClient.built = []
    monkeypatch.setattr(prov, "OpenAI", FakeClient)


def test_local_default_has_no_retries_and_dummy_key():
    prov.Provider(model="m")
    built = FakeClient.built[-1]
    assert built.get("max_retries") == 0
    assert built.get("api_key") == "ollama"


def test_hosted_url_gets_retries():
    prov.Provider(model="m", base_url="https://api.example.com/v1", api_key="x")
    assert FakeClient.built[-1].get("max_retries") == 2


def test_key_is_read_from_environment(monkeypatch):
    monkeypatch.setenv("MY_TEST_KEY", "secret-123")
    prov.Provider(model="m", base_url="https://api.example.com/v1", api_key_env="MY_TEST_KEY")
    assert FakeClient.built[-1].get("api_key") == "secret-123"


def test_missing_key_gives_clear_message(monkeypatch):
    monkeypatch.delenv("NOPE_KEY", raising=False)
    with pytest.raises(ValueError) as err:
        prov.Provider(model="m", base_url="https://api.example.com/v1", api_key_env="NOPE_KEY")
    assert "NOPE_KEY" in str(err.value)
    assert "$env:NOPE_KEY" in str(err.value)


def test_rejected_max_tokens_is_swapped_once():
    p = prov.Provider(model="m", base_url="https://api.example.com/v1", api_key="x")
    p.client.fail_with = ["Unsupported parameter: 'max_tokens'. Use 'max_completion_tokens'."]
    out = p.complete("hi")
    assert out.get("output") == "hello"
    first, second = p.client.calls
    assert "max_tokens" in first
    assert "max_tokens" not in second
    assert second.get("max_completion_tokens") == 300


def test_rejected_temperature_is_dropped():
    p = prov.Provider(model="m", base_url="https://api.example.com/v1", api_key="x")
    p.client.fail_with = ["Unsupported value: 'temperature' does not support 0"]
    p.complete("hi")
    assert "temperature" not in p.client.calls[-1]


def test_other_errors_are_not_hidden():
    p = prov.Provider(model="m", base_url="https://api.example.com/v1", api_key="x")
    p.client.fail_with = ["Invalid API key"]
    with pytest.raises(Exception) as err:
        p.complete("hi")
    assert "Invalid API key" in str(err.value)
    assert len(p.client.calls) == 1


def test_providers_for_local_suite_defaults_to_ollama():
    model, judge = prov.providers_for({}, "m1", "j1")
    assert model.base_url == prov.LOCAL_URL
    assert judge.base_url == prov.LOCAL_URL


def test_judge_defaults_to_same_hosted_endpoint(monkeypatch):
    monkeypatch.setenv("K1", "abc")
    suite = {"base_url": "https://api.example.com/v1", "api_key_env": "K1"}
    model, judge = prov.providers_for(suite, "m1", "j1")
    assert judge.base_url == "https://api.example.com/v1"
    assert FakeClient.built[-1].get("api_key") == "abc"


def test_judge_can_be_local_while_model_is_hosted(monkeypatch):
    monkeypatch.setenv("K1", "abc")
    suite = {"base_url": "https://api.example.com/v1", "api_key_env": "K1",
             "judge_base_url": prov.LOCAL_URL}
    model, judge = prov.providers_for(suite, "m1", "j1")
    assert model.base_url == "https://api.example.com/v1"
    assert judge.base_url == prov.LOCAL_URL
    assert FakeClient.built[-1].get("api_key") == "ollama"
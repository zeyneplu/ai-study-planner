from study_planner.config import DEFAULT_MODEL, Settings, load_settings


def test_defaults_to_mock_mode_without_key():
    settings = load_settings({})
    assert settings.use_mock
    assert settings.api_key is None
    assert settings.model == DEFAULT_MODEL


def test_blank_values_are_treated_as_unset():
    settings = load_settings({"ANTHROPIC_API_KEY": "  ", "ANTHROPIC_MODEL": ""})
    assert settings.use_mock
    assert settings.model == DEFAULT_MODEL


def test_reads_key_and_model_from_env():
    settings = load_settings({"ANTHROPIC_API_KEY": "sk-test", "ANTHROPIC_MODEL": "some-model"})
    assert not settings.use_mock
    assert settings.model == "some-model"


def test_api_key_is_not_in_repr():
    assert "sk-test" not in repr(Settings(api_key="sk-test"))

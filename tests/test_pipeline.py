"""Smoke test phần Pipecat: dựng service và context mà không cần mạng hay mic.

Fail ở đây thường do (1) đổi provider mà chưa cập nhật services.py, hoặc
(2) nâng version Pipecat làm đổi API.
"""

from __future__ import annotations

import pytest

from voice_agent.config import load_config
from voice_agent.prompts import build_system_prompt
from voice_agent.services import build_llm, build_stt, build_tts, build_vad
from voice_agent.tools import SEARCH_KNOWLEDGE, knowledge_tool_schema, make_knowledge_handler


def test_bot_module_imports():
    import voice_agent.bot as bot

    assert callable(bot.bot)


@pytest.mark.parametrize(
    ("overrides", "stt_cls", "llm_cls", "tts_cls"),
    [
        ({}, "OpenAISTTService", "OpenAILLMService", "OpenAIRealtimeTTSService"),
        (
            {
                "LLM_PROVIDER": "anthropic",
                "ANTHROPIC_API_KEY": "sk-ant-test",
                "STT_PROVIDER": "deepgram",
                "DEEPGRAM_API_KEY": "dg-test",
                "STT_MODEL": "",
                "TTS_PROVIDER": "cartesia",
                "CARTESIA_API_KEY": "ck-test",
                "TTS_MODEL": "",
                "TTS_VOICE": "71a7ad14-091c-4e8e-a314-022ece01c121",
            },
            "DeepgramSTTService",
            "AnthropicLLMService",
            "CartesiaTTSService",
        ),
    ],
)
def test_service_factory(base_env, overrides, stt_cls, llm_cls, tts_cls):
    cfg = load_config({**base_env, **overrides})
    cfg.validate()
    assert type(build_stt(cfg)).__name__ == stt_cls
    assert type(build_llm(cfg, build_system_prompt(cfg))).__name__ == llm_cls
    assert type(build_tts(cfg)).__name__ == tts_cls
    assert build_vad(cfg) is not None


def test_openai_compatible_base_url(base_env):
    cfg = load_config({**base_env, "LLM_BASE_URL": "http://localhost:11434/v1"})
    llm = build_llm(cfg, "x")
    assert "localhost:11434" in str(llm._client.base_url)


def test_tool_registers_on_llm(base_env):
    from voice_agent.knowledge import KnowledgeBase

    cfg = load_config(base_env)
    llm = build_llm(cfg, "x")
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    llm.register_function(SEARCH_KNOWLEDGE, make_knowledge_handler(kb, cfg))
    assert llm.has_function(SEARCH_KNOWLEDGE)
    assert knowledge_tool_schema().name == SEARCH_KNOWLEDGE


async def test_tool_handler_returns_result(base_env):
    from voice_agent.knowledge import KnowledgeBase

    cfg = load_config(base_env)
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    captured = {}

    class Params:
        arguments = {"query": "câu hỏi"}

        @staticmethod
        async def result_callback(result):
            captured.update(result)

    await make_knowledge_handler(kb, cfg)(Params())
    assert captured["found"] is True


def test_system_prompt_enforces_voice_and_grounding(base_env):
    prompt = build_system_prompt(load_config({**base_env, "AGENT_NAME": "Mai"}))
    assert "Mai" in prompt
    assert SEARCH_KNOWLEDGE in prompt
    assert "markdown" in prompt


GROQ_PIPER_ENV = {
    "LLM_PROVIDER": "groq",
    "STT_PROVIDER": "groq",
    "STT_MODEL": "",
    "TTS_PROVIDER": "piper",
    "TTS_MODEL": "",
    "TTS_VOICE": "vi_VN-vais1000-medium",
    "GROQ_API_KEY": "gsk-test",
    "OPENAI_API_KEY": "",
}


def test_groq_only_config_needs_one_key(base_env):
    cfg = load_config({**base_env, **GROQ_PIPER_ENV})
    cfg.validate()  # không đòi OPENAI_API_KEY, piper không cần key
    assert cfg.required_providers() == {"groq"}
    assert cfg.model_for("stt") == "whisper-large-v3"
    assert "GROQ_API_KEY" in cfg.summary()


def test_groq_services(base_env):
    cfg = load_config({**base_env, **GROQ_PIPER_ENV})
    assert type(build_stt(cfg)).__name__ == "GroqSTTService"
    assert type(build_llm(cfg, build_system_prompt(cfg))).__name__ == "GroqLLMService"


def test_piper_tts_uses_voice_and_speed(base_env, monkeypatch):
    import pipecat.services.piper.tts as piper_tts

    captured = {}

    class FakePiper:  # tránh tải model giọng ~60 MB trong test
        Settings = piper_tts.PiperTTSService.Settings

        def __init__(self, *, settings):
            captured["settings"] = settings

    monkeypatch.setattr(piper_tts, "PiperTTSService", FakePiper)
    cfg = load_config({**base_env, **GROQ_PIPER_ENV, "TTS_SPEED": "1.25"})
    assert isinstance(build_tts(cfg), FakePiper)
    assert captured["settings"].voice == "vi_VN-vais1000-medium"
    assert captured["settings"].length_scale == 0.8


@pytest.mark.parametrize("voice", ["marin", "vi_VN", "71a7ad14-091c-4e8e-a314-022ece01c121"])
def test_piper_rejects_non_piper_voice(base_env, voice):
    from voice_agent.config import ConfigError

    cfg = load_config({**base_env, **GROQ_PIPER_ENV, "TTS_VOICE": voice})
    with pytest.raises(ConfigError, match="piper"):
        cfg.validate()


@pytest.mark.parametrize("provider", ["openai", "groq"])
def test_stt_prompt_passed_to_whisper(base_env, provider):
    env = {**base_env, **GROQ_PIPER_ENV, "STT_PROVIDER": provider, "OPENAI_API_KEY": "sk-test"}
    cfg = load_config({**env, "STT_PROMPT": "bỏng, ngã xe, cấp cứu 115"})
    assert build_stt(cfg)._settings.prompt == "bỏng, ngã xe, cấp cứu 115"


def test_system_prompt_requires_tool_for_described_situations(base_env):
    prompt = build_system_prompt(load_config(base_env))
    assert "tình huống" in prompt
    assert "kể cả khi bạn biết" in prompt

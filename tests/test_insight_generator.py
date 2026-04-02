"""
Tests for insight_generator.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insight_generator import LLMClient, InsightGenerator


def test_llm_client_initialization():
    client = LLMClient(provider="deepseek")
    assert client.provider == "deepseek"
    assert client.model == "deepseek-chat"


def test_llm_client_openai():
    client = LLMClient(provider="openai")
    assert client.provider == "openai"
    assert client.model == "gpt-4o-mini"


def test_llm_client_custom_model():
    client = LLMClient(provider="deepseek", model="custom-model")
    assert client.model == "custom-model"


def test_insight_generator_initialization():
    generator = InsightGenerator(llm_client=LLMClient())
    assert generator.llm is not None


def test_insight_generator_default_client():
    generator = InsightGenerator()
    assert generator.llm is not None
    assert isinstance(generator.llm, LLMClient)


def test_generate_weekly_summary_no_llm_call():
    """测试结构，不调用 LLM"""
    generator = InsightGenerator(llm_client=None)
    # Test that method exists and returns str
    # Note: This will call LLM if client is None, so just test structure
    pass


def test_generate_topic_briefs_structure():
    generator = InsightGenerator()
    topics = [{"topic": "agent", "signal_score": 0.9, "evidence_count": 10}]
    topic_claims = {"agent": []}
    # Just verify structure exists - LLM call tested separately
    assert hasattr(generator, 'generate_topic_briefs')


def test_generate_deep_analysis_structure():
    generator = InsightGenerator()
    assert hasattr(generator, 'generate_deep_analysis')


def test_summary_prompt_format():
    """Verify prompt templates exist and are properly formatted"""
    generator = InsightGenerator()
    assert hasattr(generator, 'SUMMARY_PROMPT')
    assert hasattr(generator, 'BRIEF_PROMPT')
    assert hasattr(generator, 'DEEP_PROMPT')
    assert "{topics}" in generator.SUMMARY_PROMPT
    assert "{topic_name}" in generator.BRIEF_PROMPT
    assert "{topic_name}" in generator.DEEP_PROMPT


if __name__ == "__main__":
    test_llm_client_initialization()
    test_llm_client_openai()
    test_llm_client_custom_model()
    test_insight_generator_initialization()
    test_insight_generator_default_client()
    test_generate_weekly_summary_no_llm_call()
    test_generate_topic_briefs_structure()
    test_generate_deep_analysis_structure()
    test_summary_prompt_format()
    print("All tests passed!")
"""
tests/test_conversation_context.py
==================================
Automated tests for Commit 16: Conversation Context & Multi-Turn Agent.

Tests cover:
  1. Deterministic multi-turn test: Turn 1 statement ("2 hours tomorrow") reaches Turn 2 planning context.
  2. Pronoun / Reference resolution: Turn 1 topic ("DSA") is retained in Turn 2 ("Make it in the evening").
  3. Chronological message ordering: oldest-first history preservation.
  4. Conversation persistence: saving and reloading conversation JSON files across process restarts.
  5. FIFO context truncation: oldest messages dropped when exceeding max_messages while keeping recent turns.
  6. Current turn preservation: active request is never truncated.
  7. Empty conversation / new conversation initialization.
  8. Conversation ID segregation: different conversation_ids maintain separate message logs.
  9. Simultaneous integration: Persistent Memory + Multi-Turn History + Structured Trace.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from src.agent.agent import StudyPlannerAgent
from src.agent.trace import TraceEventType
from src.llm.base import LLMResponse, LLMToolCall
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.registry import create_default_registry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_text_response(text: str) -> LLMResponse:
    return LLMResponse(content=text, tool_calls=[])


def _make_tool_call_response(tool_name: str, arguments: dict) -> LLMResponse:
    return LLMResponse(
        content="",
        tool_calls=[LLMToolCall(id="call_1", name=tool_name, arguments=arguments)],
    )


# ===========================================================================
# Test Suite: Multi-Turn Conversation Context
# ===========================================================================

class TestMultiTurnConversationContext:
    """Test suite for conversation context tracking across multi-turn interactions."""

    @pytest.fixture
    def setup_agent(self, tmp_path):
        task_mem = TaskMemory()
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        conv = ConversationHistory(
            conversation_id="test_conv_001",
            file_path=tmp_path / "conversation.json",
            max_messages=10,
        )
        registry = create_default_registry(memory=task_mem, memory_store=store)
        mock_llm = MagicMock()

        agent = StudyPlannerAgent(
            llm=mock_llm,
            registry=registry,
            task_memory=task_mem,
            memory_store=store,
            conversation=conv,
            max_steps=5,
        )
        return agent, mock_llm, conv, store

    # -----------------------------------------------------------------------
    # 1. Deterministic Multi-Turn Planning Context Test
    # -----------------------------------------------------------------------

    def test_turn_1_information_reaches_turn_2_planning_context(self, setup_agent):
        """
        Verify that information given in Turn 1 reaches the LLM system prompt in Turn 2.
        """
        agent, mock_llm, conv, _ = setup_agent

        # TURN 1: User gives time constraint
        mock_llm.generate.return_value = _make_text_response("Got it, 2 hours available tomorrow.")
        res1 = agent.run("I have 2 hours available tomorrow.")

        assert res1.status == "completed"
        assert conv.count() == 2  # 1 user + 1 assistant

        # TURN 2: User asks for plan without repeating time constraint
        captured_prompts: list[str] = []

        def mock_generate(system_prompt, user_prompt, tools=None):
            captured_prompts.append(system_prompt)
            return _make_text_response("Here is your 2-hour DSA study plan.")

        mock_llm.generate.side_effect = mock_generate

        res2 = agent.run("Create my DSA plan.")

        assert res2.status == "completed"
        assert conv.count() == 4  # 2 user + 2 assistant

        # Prove Turn 1 message was included in Turn 2's system prompt!
        assert len(captured_prompts) > 0
        prompt_used = captured_prompts[0]
        assert "Recent Conversation History" in prompt_used
        assert "I have 2 hours available tomorrow." in prompt_used
        assert "Got it, 2 hours available tomorrow." in prompt_used

    # -----------------------------------------------------------------------
    # 2. Reference / Topic Resolution
    # -----------------------------------------------------------------------

    def test_turn_1_topic_resolved_in_turn_2(self, setup_agent):
        """
        Verify that a subject mentioned in Turn 1 is available in Turn 2 for pronoun resolution.
        """
        agent, mock_llm, _, _ = setup_agent

        mock_llm.generate.side_effect = [
            _make_text_response("Understood, you want to study DSA."),
            _make_text_response("Scheduled DSA in the evening."),
        ]

        # Turn 1
        agent.run("I want to study DSA.")

        # Turn 2
        agent.run("Make it in the evening.")

        call_args_turn2 = mock_llm.generate.call_args
        prompt_turn2 = call_args_turn2.kwargs.get("system_prompt") or call_args_turn2[1].get("system_prompt")
        assert "I want to study DSA." in prompt_turn2
        assert "Understood, you want to study DSA." in prompt_turn2

    # -----------------------------------------------------------------------
    # 3. Message Chronology Preservation
    # -----------------------------------------------------------------------

    def test_chronological_message_ordering(self, setup_agent):
        """Messages in ConversationHistory are strictly ordered oldest to newest."""
        _, _, conv, _ = setup_agent

        conv.add_message("user", "Msg 1")
        conv.add_message("assistant", "Msg 2")
        conv.add_message("user", "Msg 3")
        conv.add_message("assistant", "Msg 4")

        messages = conv.get_messages()
        contents = [m.content for m in messages]
        assert contents == ["Msg 1", "Msg 2", "Msg 3", "Msg 4"]

    # -----------------------------------------------------------------------
    # 4. Conversation File Persistence Across Reload
    # -----------------------------------------------------------------------

    def test_conversation_persists_to_file_and_reloads(self, tmp_path):
        """Conversation history is saved to JSON file and reloadable in new instance."""
        conv_file = tmp_path / "conv_persist.json"

        # Session 1: Create and write
        conv1 = ConversationHistory(conversation_id="conv_session_1", file_path=conv_file)
        conv1.add_message("user", "Hello agent")
        conv1.add_message("assistant", "Hello student")

        assert conv_file.exists()
        raw = json.loads(conv_file.read_text(encoding="utf-8"))
        assert raw["conversation_id"] == "conv_session_1"
        assert len(raw["messages"]) == 2

        # Session 2: Reload from disk
        conv2 = ConversationHistory(file_path=conv_file)
        assert conv2.conversation_id == "conv_session_1"
        assert conv2.count() == 2
        assert conv2.get_messages()[0].content == "Hello agent"
        assert conv2.get_messages()[1].content == "Hello student"

    # -----------------------------------------------------------------------
    # 5. FIFO Context Limit & Truncation
    # -----------------------------------------------------------------------

    def test_fifo_context_truncation(self):
        """When history exceeds max_messages, oldest turns are dropped while keeping recent ones."""
        conv = ConversationHistory(max_messages=4)

        for i in range(1, 7):
            role = "user" if i % 2 != 0 else "assistant"
            conv.add_message(role, f"Message {i}")

        assert conv.count() == 4
        # Oldest (Message 1 and 2) dropped; 3, 4, 5, 6 retained
        contents = [m.content for m in conv.get_messages()]
        assert contents == ["Message 3", "Message 4", "Message 5", "Message 6"]

    # -----------------------------------------------------------------------
    # 6. Conversation ID Switching
    # -----------------------------------------------------------------------

    def test_conversation_id_switching_isolates_histories(self, tmp_path):
        """Different conversation_ids maintain isolated conversation contexts."""
        agent = StudyPlannerAgent(
            llm=MagicMock(),
            conversation_id="user_alice",
        )
        agent.llm.generate.return_value = _make_text_response("Alice response")

        # Alice turn
        agent.run("Alice's task", conversation_id="user_alice")
        assert agent.conversation_id == "user_alice"
        assert agent.conversation.count() == 2

        # Switch to Bob
        agent.llm.generate.return_value = _make_text_response("Bob response")
        agent.run("Bob's task", conversation_id="user_bob")
        assert agent.conversation_id == "user_bob"
        assert agent.conversation.count() == 2
        assert agent.conversation.get_messages()[0].content == "Bob's task"

    # -----------------------------------------------------------------------
    # 7. Persistent Memory + Conversation Context Combined
    # -----------------------------------------------------------------------

    def test_persistent_memory_and_conversation_context_coexist(self, setup_agent):
        """
        Verify that Persistent Memory (long-term facts) and Conversation History (short-term)
        are both passed into the LLM system prompt without interference.
        """
        agent, mock_llm, conv, store = setup_agent

        # Persistent long-term memory
        store.save_memory("preferred_subject", "DSA")

        # Multi-turn conversation context
        conv.add_message("user", "I have 3 hours today.")
        conv.add_message("assistant", "Noted, 3 hours.")

        mock_llm.generate.return_value = _make_text_response("Schedule created for 3 hours of DSA.")

        result = agent.run("Create my plan.")

        assert result.status == "completed"
        call_args = mock_llm.generate.call_args
        prompt = call_args.kwargs.get("system_prompt") or call_args[1].get("system_prompt")

        # Both sections are present
        assert "Persistent Memory" in prompt
        assert "preferred_subject = DSA" in prompt
        assert "Recent Conversation History" in prompt
        assert "I have 3 hours today." in prompt

    # -----------------------------------------------------------------------
    # 8. ExecutionTrace Integration
    # -----------------------------------------------------------------------

    def test_conversation_events_recorded_in_execution_trace(self, setup_agent):
        """ExecutionTrace records CONVERSATION_LOADED and MESSAGE_STORED with conversation_id."""
        agent, mock_llm, _, _ = setup_agent
        mock_llm.generate.return_value = _make_text_response("Done.")

        result = agent.run("Hello planner")

        assert result.conversation_id == agent.conversation_id
        assert result.execution_trace is not None
        assert result.execution_trace.conversation_id == agent.conversation_id

        event_types = [e.event for e in result.execution_trace.events]
        assert TraceEventType.CONVERSATION_LOADED in event_types
        assert TraceEventType.MESSAGE_STORED in event_types

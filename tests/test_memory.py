"""
tests/test_memory.py
====================
Comprehensive tests for Commit 12 memory system:
  - ConversationHistory (short-term session context)
  - AgentMemoryStore (long-term JSON persistence, crash recovery, restarts)
  - Memory Tools in ToolRegistry (save_memory, get_memory, delete_memory, list_memories)
  - Agent System Prompt context injection
  - End-to-End multi-session restart simulation (Session 1 Save -> Restart -> Session 2 Retrieve & Use)

IMPORTANT:
  - Zero real API calls — LLM interactions are mocked with MagicMock.
  - Zero pollution of production files — all tests use tmp_path.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.agent.agent import StudyPlannerAgent
from src.llm.base import LLMResponse, LLMToolCall
from src.memory.conversation import ConversationHistory
from src.memory.models import ConversationMessage, MemoryEntry
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.registry import create_default_registry


# ===========================================================================
# 1. ConversationHistory Tests (Short-term memory)
# ===========================================================================

class TestConversationHistory:
    """Unit tests for in-memory session-scoped ConversationHistory."""

    def test_empty_on_init(self):
        ch = ConversationHistory()
        assert ch.count() == 0
        assert ch.get_messages() == []

    def test_add_user_message(self):
        ch = ConversationHistory()
        msg = ch.add_message(role="user", content="Hello!")
        assert isinstance(msg, ConversationMessage)
        assert msg.role == "user"
        assert msg.content == "Hello!"
        assert ch.count() == 1

    def test_add_multiple_roles(self):
        ch = ConversationHistory()
        ch.add_message("user", "Hi")
        ch.add_message("assistant", "Hello there")
        ch.add_message("tool", "result data")
        ch.add_message("system", "system info")
        assert ch.count() == 4

    def test_invalid_role_raises(self):
        ch = ConversationHistory()
        with pytest.raises(ValueError, match="Invalid role"):
            ch.add_message(role="robot", content="Beep boop")

    def test_non_string_content_raises(self):
        ch = ConversationHistory()
        with pytest.raises(TypeError):
            ch.add_message(role="user", content=123)

    def test_max_messages_trimming(self):
        ch = ConversationHistory(max_messages=3)
        ch.add_message("user", "msg1")
        ch.add_message("user", "msg2")
        ch.add_message("user", "msg3")
        ch.add_message("user", "msg4")  # should evict msg1
        msgs = ch.get_messages()
        assert len(msgs) == 3
        assert msgs[0].content == "msg2"
        assert msgs[-1].content == "msg4"

    def test_clear(self):
        ch = ConversationHistory()
        ch.add_message("user", "Hello")
        ch.clear()
        assert ch.count() == 0

    def test_get_context_string_empty(self):
        ch = ConversationHistory()
        assert ch.get_context_string() == ""

    def test_get_context_string_format(self):
        ch = ConversationHistory()
        ch.add_message("user", "What is DSA?")
        ch.add_message("assistant", "DSA stands for Data Structures and Algorithms.")
        ctx = ch.get_context_string()
        assert "[user]: What is DSA?" in ctx
        assert "[assistant]: DSA stands for" in ctx

    def test_get_messages_returns_copy(self):
        ch = ConversationHistory()
        ch.add_message("user", "Hi")
        result = ch.get_messages()
        result.clear()
        assert ch.count() == 1

    def test_len_dunder(self):
        ch = ConversationHistory()
        ch.add_message("user", "test")
        assert len(ch) == 1


# ===========================================================================
# 2. AgentMemoryStore Tests (Long-term persistent storage)
# ===========================================================================

class TestAgentMemoryStore:
    """Unit tests for JSON-backed AgentMemoryStore."""

    @pytest.fixture
    def store(self, tmp_path):
        return AgentMemoryStore(file_path=tmp_path / "memory.json")

    def test_empty_on_init(self, store):
        assert store.count() == 0
        assert store.get_all() == []

    def test_save_and_get(self, store):
        entry = store.save_memory(key="preferred_subject", value="DSA")
        assert entry.key == "preferred_subject"
        assert entry.value == "DSA"

        retrieved = store.get_memory("preferred_subject")
        assert retrieved is not None
        assert retrieved.value == "DSA"

    def test_automatic_file_creation(self, tmp_path):
        target = tmp_path / "sub" / "dir" / "memory.json"
        assert not target.exists()
        store = AgentMemoryStore(file_path=target)
        store.save_memory("key", "val")
        assert target.exists()
        assert "key" in target.read_text()

    def test_key_normalised_to_lowercase(self, store):
        store.save_memory(key="PreferredSubject", value="DSA")
        assert store.get_memory("preferredsubject") is not None
        assert store.get_memory("PREFERREDSUBJECT") is not None

    def test_update_existing_key(self, store):
        store.save_memory(key="subject", value="Maths")
        store.save_memory(key="subject", value="Physics")
        assert store.count() == 1
        assert store.get_memory("subject").value == "Physics"

    def test_delete_existing_key(self, store):
        store.save_memory(key="color", value="blue")
        removed = store.delete_memory("color")
        assert removed is True
        assert store.get_memory("color") is None

    def test_delete_nonexistent_key(self, store):
        assert store.delete_memory("nonexistent") is False

    def test_has_key(self, store):
        store.save_memory(key="habit", value="morning study")
        assert store.has_key("habit") is True
        assert store.has_key("HABIT") is True
        assert store.has_key("unknown") is False

    def test_search(self, store):
        store.save_memory(key="preferred_subject", value="DSA")
        store.save_memory(key="study_time", value="evening")
        results = store.search("DSA")
        assert len(results) == 1
        assert results[0].key == "preferred_subject"

    def test_get_all(self, store):
        store.save_memory("k1", "v1")
        store.save_memory("k2", "v2")
        all_entries = store.get_all()
        assert len(all_entries) == 2

    def test_clear(self, store):
        store.save_memory("x", "1")
        store.clear()
        assert store.count() == 0

    def test_get_context_string_no_entries(self, store):
        ctx = store.get_context_string()
        assert "No persistent memories" in ctx

    def test_get_context_string_with_entries(self, store):
        store.save_memory("preferred_subject", "DSA")
        ctx = store.get_context_string()
        assert "[preferred_subject] = DSA" in ctx

    def test_persistence_across_instances(self, tmp_path):
        """Data saved by one store instance survives creating a new store instance."""
        path = tmp_path / "memory.json"
        store1 = AgentMemoryStore(file_path=path)
        store1.save_memory("preferred_subject", "Algorithms")
        store1.save_memory("daily_study_duration", "2 hours")

        # Simulate restart
        store2 = AgentMemoryStore(file_path=path)
        assert store2.count() == 2
        assert store2.get_memory("preferred_subject").value == "Algorithms"
        assert store2.get_memory("daily_study_duration").value == "2 hours"

    def test_missing_file_initialises_empty(self, tmp_path):
        path = tmp_path / "nonexistent_memory.json"
        store = AgentMemoryStore(file_path=path)
        assert store.count() == 0

    def test_corrupted_file_initialises_empty_without_crash(self, tmp_path):
        path = tmp_path / "corrupt.json"
        path.write_text("NOT VALID JSON {{{", encoding="utf-8")
        store = AgentMemoryStore(file_path=path)
        assert store.count() == 0

    def test_empty_key_raises(self, store):
        with pytest.raises(ValueError, match="non-empty string"):
            store.save_memory(key="", value="value")

    def test_empty_value_raises(self, store):
        with pytest.raises(ValueError, match="non-empty string"):
            store.save_memory(key="key", value="")

    def test_max_entries_eviction(self, tmp_path):
        store = AgentMemoryStore(file_path=tmp_path / "m.json", max_entries=3)
        store.save_memory("k1", "v1")
        store.save_memory("k2", "v2")
        store.save_memory("k3", "v3")
        store.save_memory("k4", "v4")  # should evict k1
        assert store.count() == 3
        assert store.get_memory("k1") is None
        assert store.get_memory("k4") is not None


# ===========================================================================
# 3. Model Tests (MemoryEntry & ConversationMessage)
# ===========================================================================

class TestMemoryModels:
    def test_memory_entry_serialization(self):
        entry = MemoryEntry(key="subject", value="DSA")
        d = entry.to_dict()
        assert d["key"] == "subject"
        assert d["value"] == "DSA"
        restored = MemoryEntry.from_dict(d)
        assert restored.key == "subject"
        assert restored.value == "DSA"

    def test_conversation_message_serialization(self):
        msg = ConversationMessage(role="user", content="Hello")
        d = msg.to_dict()
        assert d["role"] == "user"
        assert d["content"] == "Hello"
        restored = ConversationMessage.from_dict(d)
        assert restored.role == "user"
        assert restored.content == "Hello"


# ===========================================================================
# 4. Memory Tools in ToolRegistry
# ===========================================================================

class TestMemoryToolsInRegistry:
    """Verify memory tools can be executed via the ToolRegistry."""

    @pytest.fixture
    def setup(self, tmp_path):
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        task_mem = TaskMemory()
        registry = create_default_registry(memory=task_mem, memory_store=store)
        return store, registry

    def test_save_memory_tool(self, setup):
        store, registry = setup
        res = registry.execute_tool("save_memory", {"key": "preferred_subject", "value": "DSA"})
        assert res.success is True
        assert "Memory saved" in str(res.result)
        assert store.get_memory("preferred_subject") is not None
        assert store.get_memory("preferred_subject").value == "DSA"

    def test_get_memory_tool_found(self, setup):
        store, registry = setup
        store.save_memory("subject", "Networks")
        res = registry.execute_tool("get_memory", {"key": "subject"})
        assert res.success is True
        assert "Networks" in str(res.result)

    def test_get_memory_tool_not_found(self, setup):
        _, registry = setup
        res = registry.execute_tool("get_memory", {"key": "nonexistent"})
        assert res.success is True
        assert "No memory found" in str(res.result)

    def test_delete_memory_tool(self, setup):
        store, registry = setup
        store.save_memory("color", "blue")
        res = registry.execute_tool("delete_memory", {"key": "color"})
        assert res.success is True
        assert store.get_memory("color") is None

    def test_list_memories_tool_empty(self, setup):
        _, registry = setup
        res = registry.execute_tool("list_memories", {})
        assert res.success is True
        assert "No memories stored yet" in str(res.result)

    def test_list_memories_tool_with_data(self, setup):
        store, registry = setup
        store.save_memory("subject", "DSA")
        store.save_memory("time", "evening")
        res = registry.execute_tool("list_memories", {})
        assert res.success is True
        assert "subject" in str(res.result)
        assert "time" in str(res.result)


# ===========================================================================
# 5. Agent System Prompt & Context Injection
# ===========================================================================

class TestAgentContextInjection:
    """Verify that stored memories and conversation are injected into system prompt."""

    def test_system_prompt_includes_memory_entries(self, tmp_path):
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        store.save_memory("preferred_subject", "DSA")
        store.save_memory("daily_study_duration", "2 hours")

        agent = StudyPlannerAgent(
            memory_store=store,
            llm=MagicMock(),
        )

        prompt = agent._build_system_prompt()
        assert "Persistent Memory (2 entries loaded from storage)" in prompt
        assert "preferred_subject = DSA" in prompt
        assert "daily_study_duration = 2 hours" in prompt

    def test_system_prompt_includes_conversation_history(self, tmp_path):
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        conv = ConversationHistory()
        conv.add_message("user", "Hello there!")
        conv.add_message("assistant", "Hi! How can I help?")

        agent = StudyPlannerAgent(
            memory_store=store,
            conversation=conv,
            llm=MagicMock(),
        )

        prompt = agent._build_system_prompt()
        assert "Recent Conversation History (2 messages)" in prompt
        assert "[user]: Hello there!" in prompt
        assert "[assistant]: Hi! How can I help?" in prompt

    def test_system_prompt_empty_memory_and_conv(self, tmp_path):
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        agent = StudyPlannerAgent(
            memory_store=store,
            llm=MagicMock(),
        )
        prompt = agent._build_system_prompt()
        assert "entries loaded from storage" not in prompt
        assert "Recent Conversation History" not in prompt


# ===========================================================================
# 6. End-to-End Multi-Session Restart Integration Test
# ===========================================================================

class TestEndToEndMemoryPersistenceAcrossRestarts:
    """
    Simulates the exact user workflow:
    SESSION 1:
      User: "I prefer studying DSA for 2 hours every evening."
      Agent calls save_memory(key='preferred_subject', value='DSA')
      Agent calls save_memory(key='daily_study_duration', value='2 hours')
      Agent calls save_memory(key='preferred_study_time', value='evening')
      Agent produces confirmation response.
      Application exits.

    SESSION 2 (Application Restart):
      Fresh AgentMemoryStore loads memory.json from disk.
      User: "Create my study plan for today."
      Agent system prompt contains the loaded memories.
      Agent generates personalized study plan using saved preferences.
    """

    def test_save_persist_restart_retrieve_workflow(self, tmp_path):
        memory_file = tmp_path / "data" / "memory.json"

        # -------------------------------------------------------------
        # SESSION 1: Save preferences
        # -------------------------------------------------------------
        mock_llm_1 = MagicMock()
        # Step 1: LLM decides to call save_memory tools
        step1_tool_calls = [
            LLMToolCall(id="call_1", name="save_memory", arguments={"key": "preferred_subject", "value": "DSA"}),
            LLMToolCall(id="call_2", name="save_memory", arguments={"key": "daily_study_duration", "value": "2 hours"}),
            LLMToolCall(id="call_3", name="save_memory", arguments={"key": "preferred_study_time", "value": "evening"}),
        ]
        resp1 = LLMResponse(content="", tool_calls=step1_tool_calls)
        # Step 2: LLM receives observations and produces final response
        resp2 = LLMResponse(content="Understood! I have saved your preferences: DSA for 2 hours every evening.")
        mock_llm_1.generate.side_effect = [resp1, resp2]

        store_session_1 = AgentMemoryStore(file_path=memory_file)
        task_mem_session_1 = TaskMemory()
        agent_session_1 = StudyPlannerAgent(
            llm=mock_llm_1,
            task_memory=task_mem_session_1,
            memory_store=store_session_1,
        )

        result_1 = agent_session_1.run("I prefer studying DSA for 2 hours every evening.")

        assert result_1.status == "completed"
        assert store_session_1.count() == 3
        assert store_session_1.get_memory("preferred_subject").value == "DSA"
        assert store_session_1.get_memory("daily_study_duration").value == "2 hours"
        assert store_session_1.get_memory("preferred_study_time").value == "evening"

        # Verify persistence file exists on disk with valid JSON
        assert memory_file.exists()
        raw_json = json.loads(memory_file.read_text(encoding="utf-8"))
        assert len(raw_json) == 3
        saved_keys = {item["key"] for item in raw_json}
        assert saved_keys == {"preferred_subject", "daily_study_duration", "preferred_study_time"}

        # -------------------------------------------------------------
        # SESSION 2: Application Restart (New instances from disk)
        # -------------------------------------------------------------
        # Recreate everything from disk (simulating cold boot)
        store_session_2 = AgentMemoryStore(file_path=memory_file)
        task_mem_session_2 = TaskMemory()
        mock_llm_2 = MagicMock()

        captured_system_prompts: list[str] = []

        def mock_generate(system_prompt, user_prompt, tools=None):
            captured_system_prompts.append(system_prompt)
            return LLMResponse(
                content="Here is your study plan for today: 2 hours of DSA in the evening as per your saved preferences."
            )

        mock_llm_2.generate.side_effect = mock_generate

        agent_session_2 = StudyPlannerAgent(
            llm=mock_llm_2,
            task_memory=task_mem_session_2,
            memory_store=store_session_2,
        )

        # Verify memories were loaded from disk on boot
        assert store_session_2.count() == 3

        result_2 = agent_session_2.run("Create my study plan for today.")

        assert result_2.status == "completed"
        assert "2 hours of DSA in the evening" in result_2.final_response

        # Verify that the system prompt sent to the LLM in Session 2 contained the persisted memories!
        assert len(captured_system_prompts) > 0
        prompt_used = captured_system_prompts[0]
        assert "preferred_subject = DSA" in prompt_used
        assert "daily_study_duration = 2 hours" in prompt_used
        assert "preferred_study_time = evening" in prompt_used

        # Verify trace has retrieved memories recorded
        assert "preferred_subject" in result_2.retrieved_memories
        assert result_2.retrieved_memories["preferred_subject"] == "DSA"
        trace_output = result_2.format_trace()
        assert "MEMORY RETRIEVED:" in trace_output
        assert "preferred_subject = DSA" in trace_output

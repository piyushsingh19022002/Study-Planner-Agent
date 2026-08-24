"""
tests/test_tool_calling.py
==========================
Comprehensive tests for LLM tool calling, tool abstraction, registry, argument
validation, security isolation, and multi-provider integration.

IMPORTANT: All external API calls and Ollama server calls are mocked.
No real internet connection or Ollama server is required.
"""

import unittest
from datetime import date
from unittest.mock import MagicMock, patch

import ollama as ollama_sdk

from src.llm import (
    LLMClient,
    LLMResponse,
    LLMToolCall,
    LLMToolCallingNotSupportedError,
    GroqProvider,
    OllamaProvider,
)
from src.memory import TaskMemory
from src.models.task import Priority
from src.tools import (
    Tool,
    ToolParameter,
    ToolRegistry,
    ToolResult,
    create_default_registry,
    validate_arguments,
)


class TestToolRegistryAndValidation(unittest.TestCase):
    """Tests 1-3, 5-11, 15: Registry operations, argument validation, and execution safety."""

    def setUp(self):
        self.registry = ToolRegistry()
        self.sample_tool = Tool(
            name="sample_calculator",
            description="Adds two numbers",
            parameters={
                "type": "object",
                "properties": {
                    "a": {"type": "number", "description": "First number"},
                    "b": {"type": "number", "description": "Second number"},
                },
                "required": ["a", "b"],
            },
            func=lambda a, b: a + b,
        )

    def test_1_tool_can_be_registered(self):
        """1. Tool can be registered."""
        self.registry.register(self.sample_tool)
        self.assertTrue(self.registry.has_tool("sample_calculator"))

    def test_2_tool_can_be_retrieved_by_name(self):
        """2. Tool can be retrieved by name."""
        self.registry.register(self.sample_tool)
        tool = self.registry.get("sample_calculator")
        self.assertIsNotNone(tool)
        self.assertEqual(tool.name, "sample_calculator")

    def test_3_tool_list_can_be_generated(self):
        """3. Tool list can be generated."""
        self.registry.register(self.sample_tool)
        tools = self.registry.list_tools()
        self.assertEqual(len(tools), 1)
        schemas = self.registry.get_schemas()
        self.assertEqual(len(schemas), 1)
        self.assertEqual(schemas[0]["function"]["name"], "sample_calculator")

    def test_5_unknown_tool_is_rejected(self):
        """5. Unknown tool is rejected cleanly."""
        res = self.registry.execute_tool("nonexistent_tool", {"a": 1})
        self.assertFalse(res.success)
        self.assertIn("not registered", res.error)

    def test_6_missing_required_argument_is_rejected(self):
        """6. Missing required argument is rejected."""
        self.registry.register(self.sample_tool)
        res = self.registry.execute_tool("sample_calculator", {"a": 10})
        self.assertFalse(res.success)
        self.assertIn("Missing required argument", res.error)

    def test_7_invalid_argument_type_is_rejected(self):
        """7. Invalid argument type is rejected."""
        self.registry.register(self.sample_tool)
        res = self.registry.execute_tool("sample_calculator", {"a": "ten", "b": 5})
        self.assertFalse(res.success)
        self.assertIn("Invalid type", res.error)

    def test_8_unexpected_argument_is_rejected(self):
        """8. Unexpected argument is rejected."""
        self.registry.register(self.sample_tool)
        res = self.registry.execute_tool("sample_calculator", {"a": 1, "b": 2, "c": 3})
        self.assertFalse(res.success)
        self.assertIn("Unexpected argument", res.error)

    def test_9_valid_tool_arguments_execute_correctly(self):
        """9. Valid tool arguments execute correctly."""
        self.registry.register(self.sample_tool)
        res = self.registry.execute_tool("sample_calculator", {"a": 10, "b": 20})
        self.assertTrue(res.success)
        self.assertEqual(res.result, 30)

    def test_10_tool_result_captured_correctly(self):
        """10. Tool result is captured correctly in ToolResult."""
        self.registry.register(self.sample_tool)
        res = self.registry.execute_tool("sample_calculator", {"a": 5, "b": 5})
        self.assertIsInstance(res, ToolResult)
        self.assertEqual(res.tool_name, "sample_calculator")
        self.assertTrue(res.success)
        self.assertEqual(res.result, 10)
        self.assertIn("10", res.to_message_content())

    def test_11_tool_failure_represented_correctly(self):
        """11. Tool failure inside function is represented correctly."""
        bad_tool = Tool(
            name="divider",
            description="Divides numbers",
            parameters={
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"},
                },
                "required": ["a", "b"],
            },
            func=lambda a, b: a / b,
        )
        self.registry.register(bad_tool)
        res = self.registry.execute_tool("divider", {"a": 10, "b": 0})
        self.assertFalse(res.success)
        self.assertIn("division by zero", res.error)

    def test_15_arbitrary_python_code_cannot_be_executed(self):
        """15. Arbitrary Python code cannot be executed from an LLM response."""
        res = self.registry.execute_tool("import os; os.system('echo hack')", {})
        self.assertFalse(res.success)
        self.assertIn("not registered", res.error)


class TestDefaultRegistryAndAppTools(unittest.TestCase):
    """Tests application tool integration with default registry."""

    def setUp(self):
        self.memory = TaskMemory()
        self.registry = create_default_registry(self.memory)

    def test_add_task_via_registry(self):
        """add_task executes via registry with string date and string priority."""
        res = self.registry.execute_tool(
            "add_task",
            {
                "name": "DBMS Revision",
                "due": "2026-08-28",
                "estimated_hours": 6.0,
                "priority": "HIGH",
            },
        )
        self.assertTrue(res.success)
        self.assertIn("DBMS Revision", str(res.result))
        all_tasks = self.memory.get_all()
        self.assertEqual(len(all_tasks), 1)
        self.assertEqual(all_tasks[0].name, "DBMS Revision")
        self.assertEqual(all_tasks[0].priority, Priority.HIGH)

    def test_schedule_tasks_via_registry(self):
        """schedule_tasks executes via registry."""
        self.registry.execute_tool(
            "add_task",
            {
                "name": "OS Lab",
                "due": "2026-08-30",
                "estimated_hours": 4.0,
            },
        )
        res = self.registry.execute_tool(
            "schedule_tasks",
            {
                "start_date": "2026-08-25",
                "daily_hours": 2.0,
            },
        )
        self.assertTrue(res.success)
        self.assertIn("OS Lab", str(res.result))


class TestLLMToolCallingFlow(unittest.TestCase):
    """Tests 4, 12-14, 16-17: Parsing, tool definitions, tool result round-trip, Ollama errors, provider isolation."""

    @patch("src.llm.client.settings")
    @patch("src.llm.groq_provider.settings")
    @patch("src.llm.groq_provider.groq.Groq")
    def test_4_12_13_14_end_to_end_tool_flow(self, mock_groq_sdk, mock_groq_settings, mock_client_settings):
        """4, 12, 13, 14: LLM receives tools, returns tool call, tool executes, result returns to LLM, final response produced."""
        mock_client_settings.llm_provider = "groq"
        mock_groq_settings.groq_api_key = "gsk_test"
        mock_groq_settings.groq_model = "llama-3.3-70b-versatile"

        mock_groq_inst = MagicMock()
        mock_groq_sdk.return_value = mock_groq_inst
        mock_create = mock_groq_inst.chat.completions.create

        # First call returns tool call
        mock_msg_1 = MagicMock()
        mock_msg_1.content = None
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_123"
        mock_tool_call.function.name = "add_task"
        mock_tool_call.function.arguments = '{"name": "Arrays", "due": "2026-08-28", "estimated_hours": 2.0}'
        mock_msg_1.tool_calls = [mock_tool_call]
        mock_choice_1 = MagicMock(message=mock_msg_1)
        mock_completion_1 = MagicMock(choices=[mock_choice_1])

        # Second call returns final natural language response
        mock_msg_2 = MagicMock()
        mock_msg_2.content = "Done! I added Arrays as a 2-hour study task."
        mock_msg_2.tool_calls = None
        mock_choice_2 = MagicMock(message=mock_msg_2)
        mock_completion_2 = MagicMock(choices=[mock_choice_2])

        mock_create.side_effect = [mock_completion_1, mock_completion_2]

        memory = TaskMemory()
        registry = create_default_registry(memory)
        client = LLMClient()

        final_resp = client.generate_with_tools(
            system_prompt="You are a study planner.",
            user_prompt="Add Arrays task.",
            registry=registry,
        )

        self.assertEqual(final_resp, "Done! I added Arrays as a 2-hour study task.")
        self.assertEqual(mock_create.call_count, 2)

        # Verify task was added to memory
        tasks = memory.get_all()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].name, "Arrays")

    @patch("src.llm.ollama_provider.settings")
    @patch("src.llm.ollama_provider.ollama.Client")
    def test_17_ollama_unsupported_model_produces_clear_error(self, mock_ollama_client, mock_ollama_settings):
        """17. Ollama models without tool-calling support produce a clear capability error."""
        mock_ollama_settings.ollama_model = "gemma:2b"
        mock_ollama_settings.ollama_base_url = "http://localhost:11434"

        mock_inst = MagicMock()
        mock_ollama_client.return_value = mock_inst

        # Simulate Ollama throwing ResponseError for unsupported tool parameter
        mock_inst.chat.side_effect = ollama_sdk.ResponseError(
            "model 'gemma:2b' does not support tools",
            status_code=400,
        )

        provider = OllamaProvider()
        tools = [{"type": "function", "function": {"name": "test"}}]

        with self.assertRaises(LLMToolCallingNotSupportedError) as ctx:
            provider.generate("system", "user", tools=tools)

        self.assertIn("gemma:2b", str(ctx.exception))
        self.assertIn("tool calling", str(ctx.exception))

    def test_16_provider_specific_implementation_remains_isolated(self):
        """16. Provider-specific implementation remains isolated in groq_provider and ollama_provider."""
        groq_p = GroqProvider.__module__
        ollama_p = OllamaProvider.__module__
        self.assertIn("groq_provider", groq_p)
        self.assertIn("ollama_provider", ollama_p)


if __name__ == "__main__":
    unittest.main()

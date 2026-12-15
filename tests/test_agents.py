import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import database
from fastapi.testclient import TestClient
from main import app
from providers.base import InferenceResult, ValidationResult
from routes.agents import AssistantRunRequest, run_assistant


class FakeProvider:
    async def test_inference(self, api_key, model, prompt):
        role = "assistant" if "lead assistant" in prompt else next(
            name for name in ("analyst", "planner", "reviewer") if f"the {name} sub-agent" in prompt
        )
        return InferenceResult(
            success=True,
            response_text=f"{role} result",
            model=model,
            prompt_tokens=2,
            completion_tokens=3,
            total_tokens=5,
            latency_ms=1,
        )


class AssistantRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_run_calls_specialists_and_synthesizes_and_persists_usage(self):
        key = {
            "id": 4,
            "provider": "openai",
            "status": "valid",
            "models": ["test-model"],
        }
        with (
            patch("routes.agents.get_key_by_id", new=AsyncMock(return_value=key)),
            patch("routes.agents.get_decrypted_key", new=AsyncMock(return_value="secret")),
            patch("routes.agents.get_provider", return_value=FakeProvider()),
            patch("routes.agents.log_usage", new=AsyncMock()) as log_usage,
            patch("routes.agents.save_assistant_run", new=AsyncMock(side_effect=lambda **run: run)),
        ):
            result = await run_assistant(
                AssistantRunRequest(
                    key_id=4,
                    model="test-model",
                    prompt="Create a release checklist",
                )
            )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["assistant_response"], "assistant result")
        self.assertEqual(len(result["agent_results"]), 4)
        self.assertEqual(result["total_tokens"], 20)
        self.assertEqual(log_usage.await_count, 4)

    async def test_rejects_unvalidated_keys_before_provider_calls(self):
        key = {"id": 4, "provider": "openai", "status": "invalid", "models": []}
        with (
            patch("routes.agents.get_key_by_id", new=AsyncMock(return_value=key)),
            patch("routes.agents.get_provider") as get_provider,
        ):
            with self.assertRaises(Exception) as context:
                await run_assistant(
                    AssistantRunRequest(
                        key_id=4,
                        model="test-model",
                        prompt="Do the task",
                    )
                )

        self.assertEqual(context.exception.status_code, 409)
        get_provider.assert_not_called()

    async def test_assistant_run_history_round_trips_through_database(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(database, "DB_PATH", Path(temp_dir) / "agents.db"):
                await database.init_db()
                saved = await database.save_assistant_run(
                    key_id=7,
                    provider="openai",
                    model="test-model",
                    prompt="Summarize the plan",
                    status="completed",
                    agent_results=[{"role": "analyst", "success": True}],
                    assistant_response="A concise plan.",
                    total_tokens=12,
                )
                runs = await database.get_assistant_runs()

        self.assertEqual(runs[0]["id"], saved["id"])
        self.assertEqual(runs[0]["agent_results"], [{"role": "analyst", "success": True}])
        self.assertEqual(runs[0]["assistant_response"], "A concise plan.")
        self.assertEqual(runs[0]["total_tokens"], 12)

    def test_api_serves_assistant_ui_and_run_history(self):
        key = {
            "id": 4,
            "provider": "openai",
            "status": "valid",
            "models": ["test-model"],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch.object(database, "DB_PATH", Path(temp_dir) / "agents.db"),
                patch("routes.agents.get_key_by_id", new=AsyncMock(return_value=key)),
                patch("routes.agents.get_decrypted_key", new=AsyncMock(return_value="secret")),
                patch("routes.agents.get_provider", return_value=FakeProvider()),
                patch("routes.agents.log_usage", new=AsyncMock()),
                TestClient(app) as client,
            ):
                page = client.get("/")
                response = client.post(
                    "/api/agents/run",
                    json={
                        "key_id": 4,
                        "model": "test-model",
                        "prompt": "Create a release checklist",
                    },
                )
                history = client.get("/api/agents/runs")

        self.assertEqual(page.status_code, 200)
        self.assertIn('id="assistant-form"', page.text)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "completed")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()["runs"]), 1)

    async def test_run_with_direct_ollama_option_without_saved_key(self):
        ollama = FakeProvider()
        ollama._get_base_url = lambda _target: "http://localhost:11434"
        ollama.validate_key = AsyncMock(
            return_value=ValidationResult(
                is_valid=True,
                message="Connected — 1 models installed",
                models=["qwen2.5:3b"],
            )
        )
        with (
            patch("routes.agents.get_provider", return_value=ollama),
            patch("routes.agents.log_usage", new=AsyncMock()) as log_usage,
            patch("routes.agents.save_assistant_run", new=AsyncMock(side_effect=lambda **run: run)) as save_run,
        ):
            result = await run_assistant(
                AssistantRunRequest(
                    provider="ollama",
                    model="qwen2.5:3b",
                    prompt="Summarize local deployment",
                )
            )

        self.assertEqual(result["provider"], "ollama")
        self.assertEqual(result["key_id"], 0)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["total_tokens"], 20)
        self.assertEqual(log_usage.await_count, 4)
        self.assertIsNone(log_usage.await_args_list[0].kwargs["key_id"])
        save_run.assert_awaited_once()

    def test_ollama_options_endpoint_returns_models(self):
        ollama = FakeProvider()
        ollama._get_base_url = lambda _target: "http://localhost:11434"
        ollama.validate_key = AsyncMock(
            return_value=ValidationResult(
                is_valid=True,
                message="Connected — 1 models installed",
                models=["qwen2.5:3b"],
            )
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch.object(database, "DB_PATH", Path(temp_dir) / "agents.db"),
                patch("routes.agents.get_provider", return_value=ollama),
                TestClient(app) as client,
            ):
                resp = client.get("/api/agents/ollama")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(),
            {
                "available": True,
                "base_url": "http://localhost:11434",
                "models": ["qwen2.5:3b"],
                "message": "Connected — 1 models installed",
                "error": None,
            },
        )


if __name__ == "__main__":
    unittest.main()

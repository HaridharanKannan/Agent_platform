"""Async Ollama client for local LLM inference."""

from __future__ import annotations

import json
import time
from typing import AsyncGenerator, List, Optional

import httpx
from loguru import logger

from config import settings


class OllamaClient:
    def __init__(self):
        self.base_url = settings.ollama.base_url
        self.default_model = settings.ollama.default_model
        self.timeout = settings.ollama.timeout

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                data = r.json()
                return [m["name"] for m in data.get("models", [])]
        except Exception as e:
            logger.warning(f"Could not list Ollama models: {e}")
            return []

    # ------------------------------------------------------------------
    # Chat (non-streaming)
    # ------------------------------------------------------------------

    async def chat(
        self,
        messages: List[dict],
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: float = 0.7,
    ) -> str:
        model = model or self.default_model
        payload_messages = []
        if system:
            payload_messages.append({"role": "system", "content": system})
        payload_messages.extend(messages)

        payload = {
            "model": model,
            "messages": payload_messages,
            "stream": False,
            "options": {"temperature": temperature},
        }

        t0 = time.monotonic()
        success = True
        prompt_tokens = completion_tokens = 0
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.post(f"{self.base_url}/api/chat", json=payload)
                r.raise_for_status()
                data = r.json()
                prompt_tokens = data.get("prompt_eval_count", 0)
                completion_tokens = data.get("eval_count", 0)
                return data["message"]["content"]
        except httpx.TimeoutException:
            success = False
<<<<<<< HEAD
            logger.warning(f"chat timeout after {self.timeout}s for model={model}")
            return (
                f"[The model ({model}) did not respond within {self.timeout}s. "
                f"Ollama is running but the request took too long — "
                f"try a smaller model or reduce the conversation length.]"
            )
=======
            return "[Error: LLM request timed out. Ensure Ollama is running and the model is loaded.]"
>>>>>>> origin/main
        except Exception as e:
            success = False
            logger.error(f"Ollama chat error: {e}")
            return f"[Error: {e}]"
        finally:
            try:
                from monitoring.tracker import llm_tracker
                await llm_tracker.record(
                    model_name=model,
                    response_time_ms=int((time.monotonic() - t0) * 1000),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    success=success,
                )
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Generate (non-streaming)
    # ------------------------------------------------------------------

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: float = 0.7,
    ) -> str:
        model = model or self.default_model
        payload = {
            "model": model,
            "prompt": prompt,
            "system": system or "",
            "stream": False,
            "options": {"temperature": temperature},
        }

        t0 = time.monotonic()
        success = True
        prompt_tokens = completion_tokens = 0
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.post(f"{self.base_url}/api/generate", json=payload)
                r.raise_for_status()
                data = r.json()
                prompt_tokens = data.get("prompt_eval_count", 0)
                completion_tokens = data.get("eval_count", 0)
                return data.get("response", "")
        except Exception as e:
            success = False
            logger.error(f"Ollama generate error: {e}")
            return f"[Error: {e}]"
        finally:
            try:
                from monitoring.tracker import llm_tracker
                await llm_tracker.record(
                    model_name=model,
                    response_time_ms=int((time.monotonic() - t0) * 1000),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    success=success,
                )
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Stream chat
    # ------------------------------------------------------------------

    async def stream_chat(
        self,
        messages: List[dict],
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncGenerator[str, None]:
        model = model or self.default_model
        payload_messages = []
        if system:
            payload_messages.append({"role": "system", "content": system})
        payload_messages.extend(messages)

        payload = {
            "model": model,
            "messages": payload_messages,
            "stream": True,
            "options": {"temperature": temperature},
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                            if not data.get("done", False):
                                content = data.get("message", {}).get("content", "")
                                if content:
                                    yield content
                        except json.JSONDecodeError:
                            continue
        except httpx.TimeoutException:
            yield "\n[Error: Stream timed out.]"
        except Exception as e:
            logger.error(f"Ollama stream error: {e}")
            yield f"\n[Error: {e}]"

    # ------------------------------------------------------------------
    # Chat with native tool calling (Ollama >= 0.3 / llama3.1+)
    # ------------------------------------------------------------------

<<<<<<< HEAD
    @staticmethod
    def _is_thinking_model(model: str) -> bool:
        """qwen3, deepseek-r1, qwq, etc. support think:false to skip CoT."""
        m = model.lower()
        return any(x in m for x in ("qwen3", "deepseek-r1", "qwq", "qvq"))

=======
>>>>>>> origin/main
    async def chat_with_tools(
        self,
        messages: List[dict],
        tools: List[dict],
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: float = 0.7,
    ) -> dict:
        """
        Send a chat request with function/tool definitions.
        Returns {"content": str, "tool_calls": list}.

        tool_calls entries look like:
            {"function": {"name": "fs_read", "arguments": {"path": "foo.txt"}}}

        Falls back to plain text if the model doesn't support tool calling.
        """
        model = model or self.default_model
        payload_messages: list[dict] = []
        if system:
            payload_messages.append({"role": "system", "content": system})
        payload_messages.extend(messages)

<<<<<<< HEAD
        options: dict = {"temperature": temperature}
        # Thinking models (qwen3, deepseek-r1, qwq) spend 60-120s on CoT before
        # tool routing — unnecessary overhead. Disable it for tool calls.
        if self._is_thinking_model(model):
            options["think"] = False

=======
>>>>>>> origin/main
        payload = {
            "model": model,
            "messages": payload_messages,
            "tools": tools,
            "stream": False,
<<<<<<< HEAD
            "options": options,
=======
            "options": {"temperature": temperature},
>>>>>>> origin/main
        }

        t0 = time.monotonic()
        success = True
        prompt_tokens = completion_tokens = 0
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.post(f"{self.base_url}/api/chat", json=payload)
                r.raise_for_status()
                data = r.json()

            prompt_tokens = data.get("prompt_eval_count", 0)
            completion_tokens = data.get("eval_count", 0)
            msg = data.get("message", {})
            content = msg.get("content", "")
            # Thinking models (qwen3, deepseek-r1) put visible output in
            # a separate "thinking" field and leave "content" empty.
            if not content and msg.get("thinking"):
                content = msg["thinking"]
            return {
<<<<<<< HEAD
                "content":           content,
                "tool_calls":        msg.get("tool_calls") or [],
                "prompt_tokens":     prompt_tokens,
                "completion_tokens": completion_tokens,
            }
        except httpx.TimeoutException:
            success = False
            logger.warning(
                f"chat_with_tools timeout after {self.timeout}s for model={model} "
                f"(consider think:false or a smaller model)"
            )
            # Don't fall back to chat() with the same timeout — the model is already
            # overloaded and a second full wait just doubles the user's wait time.
            return {
                "content": (
                    f"[The model ({model}) timed out after {self.timeout}s while "
                    f"reasoning about tool use. Try disabling thinking mode "
                    f"(think:false in model options) or switching to a faster model.]"
                ),
                "tool_calls":        [],
                "prompt_tokens":     0,
                "completion_tokens": 0,
            }
        except Exception as e:
            success = False
            logger.warning(f"chat_with_tools error ({type(e).__name__}, will fall back to plain chat): {e}")
            text = await self.chat(messages, model=model, system=system, temperature=temperature)
            return {"content": text, "tool_calls": [], "prompt_tokens": 0, "completion_tokens": 0}
=======
                "content": content,
                "tool_calls": msg.get("tool_calls") or [],
            }
        except Exception as e:
            success = False
            logger.warning(f"chat_with_tools error (will fall back to plain chat): {e}")
            # Fallback: plain chat, no tool execution this turn
            text = await self.chat(messages, model=model, system=system, temperature=temperature)
            return {"content": text, "tool_calls": []}
>>>>>>> origin/main
        finally:
            if success:
                try:
                    from monitoring.tracker import llm_tracker
                    await llm_tracker.record(
                        model_name=model,
                        response_time_ms=int((time.monotonic() - t0) * 1000),
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        success=success,
                    )
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Vision / image description
    # ------------------------------------------------------------------

    async def describe_image(
        self,
        image_b64: str,
        prompt: str = "Describe this image in detail.",
        model: Optional[str] = None,
        system: Optional[str] = None,
    ) -> str:
        """
        Send an image to an Ollama vision model (e.g. llava, llava-next, bakllava)
        and return its text description.

        image_b64 must be a raw base64 string (no data-URI prefix).
        """
        model = model or "llava"
        message: dict = {"role": "user", "content": prompt, "images": [image_b64]}
        payload_messages: list[dict] = []
        if system:
            payload_messages.append({"role": "system", "content": system})
        payload_messages.append(message)

        payload = {
            "model": model,
            "messages": payload_messages,
            "stream": False,
            "options": {"temperature": 0.1},
        }
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                r = await client.post(f"{self.base_url}/api/chat", json=payload)
                r.raise_for_status()
                return r.json()["message"]["content"]
        except Exception as exc:
            logger.error(f"Ollama vision error (model={model}): {exc}")
            return f"[Error: {exc}]"

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------

    async def get_embedding(self, text: str, model: str = "nomic-embed-text") -> list[float]:
        payload = {"model": model, "prompt": text}
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.post(f"{self.base_url}/api/embeddings", json=payload)
                r.raise_for_status()
                return r.json().get("embedding", [])
        except Exception as e:
            logger.error(f"Ollama embedding error: {e}")
            return []


ollama_client = OllamaClient()

"""
AI Engine — evaluates each message with a custom prompt.
Supports: Google Gemini | OpenAI | Ollama (local)
Always returns a structured dict regardless of provider.
"""

import json
import logging
import re
import aiohttp


_FALLBACK = {"alert": False, "priority": "low", "summary": "", "reason": "AI error", "tags": []}


class AIEngine:
    def __init__(self, config: dict, logger: logging.Logger) -> None:
        self.config = config["ai"]
        self.logger = logger
        self.provider = self.config["provider"].lower()

    async def evaluate(self, channel: str, sender: str, message: str) -> dict:
        prompt = self.config["system_prompt"].format(
            channel=channel, sender=sender, message=message
        )
        try:
            if self.provider == "gemini":
                return await self._call_gemini(prompt)
            elif self.provider == "openai":
                return await self._call_openai(prompt)
            elif self.provider == "ollama":
                return await self._call_ollama(prompt)
            else:
                self.logger.error(f"Unknown AI provider: {self.provider}")
                return _FALLBACK
        except Exception as exc:
            self.logger.error(f"AI evaluation failed: {exc}", exc_info=True)
            return _FALLBACK

    # ------------------------------------------------------------------ #
    #  Gemini
    # ------------------------------------------------------------------ #
    async def _call_gemini(self, prompt: str) -> dict:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.config['model']}:generateContent"
            f"?key={self.config['api_key']}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                resp.raise_for_status()
                data = await resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return _parse_json(text)

    # ------------------------------------------------------------------ #
    #  OpenAI
    # ------------------------------------------------------------------ #
    async def _call_openai(self, prompt: str) -> dict:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.config['api_key']}"}
        payload = {
            "model": self.config["model"],
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                resp.raise_for_status()
                data = await resp.json()
                text = data["choices"][0]["message"]["content"]
                return _parse_json(text)

    # ------------------------------------------------------------------ #
    #  Ollama (local)
    # ------------------------------------------------------------------ #
    async def _call_ollama(self, prompt: str) -> dict:
        base_url = self.config.get("base_url", "http://localhost:11434")
        payload = {
            "model": self.config["model"],
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{base_url}/api/generate", json=payload) as resp:
                resp.raise_for_status()
                data = await resp.json()
                return _parse_json(data.get("response", "{}"))


# ------------------------------------------------------------------ #
#  JSON parser with fence stripping
# ------------------------------------------------------------------ #
def _parse_json(text: str) -> dict:
    text = text.strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        result = json.loads(text)
        # Normalise field types
        result["alert"] = bool(result.get("alert", False))
        result["priority"] = str(result.get("priority", "low")).lower()
        result["summary"] = str(result.get("summary", ""))
        result["reason"] = str(result.get("reason", ""))
        result["tags"] = list(result.get("tags", []))
        return result
    except (json.JSONDecodeError, TypeError):
        return dict(_FALLBACK)

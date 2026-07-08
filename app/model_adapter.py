import json
import logging
from typing import Any, Dict, Optional
from urllib import error as urlerror
from urllib import request as urlrequest

from app.config import Settings

logger = logging.getLogger(__name__)


class LocalModelAdapter:
    def __init__(self, settings: Settings):
        self.settings = settings

    def generate_text(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        if self.settings.model_provider == "ollama":
            return self._generate_ollama(system_prompt, user_prompt)
        if self.settings.model_provider == "vllm":
            return self._generate_vllm(system_prompt, user_prompt)
        logger.warning("Unsupported model provider configured: %s", self.settings.model_provider)
        return None

    def _generate_ollama(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        url = self.settings.ollama_base_url.rstrip("/") + "/api/generate"
        payload = {
            "model": self.settings.model_name,
            "prompt": f"{system_prompt}\n\n{user_prompt}",
            "stream": False,
            "options": {
                "temperature": self.settings.chat_temperature,
                "num_predict": self.settings.chat_max_tokens,
            },
        }
        response = self._post_json(url, payload)
        if isinstance(response, dict):
            text = response.get("response")
            if isinstance(text, str) and text.strip():
                return text.strip()
        return None

    def _generate_vllm(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        url = self.settings.vllm_base_url.rstrip("/") + "/v1/chat/completions"
        payload = {
            "model": self.settings.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.settings.chat_temperature,
            "max_tokens": self.settings.chat_max_tokens,
        }
        response = self._post_json(url, payload)
        if isinstance(response, dict):
            choices = response.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0]
                if isinstance(first, dict):
                    message = first.get("message", {})
                    if isinstance(message, dict):
                        content = message.get("content")
                        if isinstance(content, str) and content.strip():
                            return content.strip()
        return None

    def _post_json(self, url: str, payload: Dict[str, Any]) -> Optional[Any]:
        body = json.dumps(payload).encode("utf-8")
        req = urlrequest.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlrequest.urlopen(req, timeout=self.settings.chat_timeout_seconds) as response:
                raw = response.read().decode("utf-8", errors="replace")
                if not raw:
                    return None
                return json.loads(raw)
        except urlerror.HTTPError as exc:
            logger.warning("Local model HTTP error from %s: %s", url, exc)
        except urlerror.URLError as exc:
            logger.warning("Local model connection error from %s: %s", url, exc)
        except Exception as exc:
            logger.warning("Local model unexpected error from %s: %s", url, exc)
        return None

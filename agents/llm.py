"""DeepSeek LLM 调用封装 — 支持 Function Calling"""
import json
import os
import re
import urllib.request
import urllib.error
from typing import Any, Optional


def _load_config() -> dict:
    """从 ~/.hermes/config.yaml 读取 DeepSeek API 配置"""
    config_path = os.path.expanduser("~/.hermes/config.yaml")
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    base_url = "https://api.deepseek.com"
    model = "deepseek-chat"

    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            content = f.read()

        # 优先找 custom_providers 中 base_url 是 api.deepseek.com 的
        m = re.search(
            r'base_url:\s*https://api\.deepseek\.com\s*\n\s*api_key:\s*(\S+)',
            content,
        )
        if m:
            api_key = m.group(1)
            base_url = "https://api.deepseek.com"
            # 找 model
            mm = re.search(
                r'base_url:\s*https://api\.deepseek\.com[\s\S]*?model:\s*(\S+)',
                content,
            )
            if mm:
                model = mm.group(1)

    return {"api_key": api_key, "base_url": base_url, "model": model}


class LLMClient:
    """DeepSeek LLM 客户端 — 对话 + Function Calling"""

    def __init__(self):
        cfg = _load_config()
        self.api_key = cfg["api_key"]
        self.base_url = cfg["base_url"]
        self.model = cfg["model"]

    def _call(
        self,
        messages: list,
        tools: Optional[list] = None,
        temperature: float = 0.3,
        max_tokens: int = 1000,
    ) -> dict:
        """底层 API 调用"""
        url = f"{self.base_url}/chat/completions"
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            resp = urllib.request.urlopen(req, timeout=60)
            return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            body_text = e.read().decode() if e.fp else ""
            return {"error": f"HTTP {e.code}", "detail": body_text[:500]}
        except Exception as e:
            return {"error": str(e)}

    def chat(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.3,
        max_tokens: int = 1000,
    ) -> str:
        """简单对话 — 返回文本"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        result = self._call(messages, temperature=temperature, max_tokens=max_tokens)
        if "error" in result:
            return f"[LLM错误: {result['error']}]"
        return result["choices"][0]["message"]["content"]

    def chat_with_tools(
        self,
        prompt: str,
        tools: list,
        system: str = "",
        temperature: float = 0.3,
        max_tokens: int = 1000,
    ) -> dict:
        """带工具调用 — 返回完整响应（含 tool_calls）"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        return self._call(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)

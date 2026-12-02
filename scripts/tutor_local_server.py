#!/usr/bin/env python3
"""Zero-dependency local HTTP bridge for ai-tutor Phase 2 Live LLM interaction inside Interactive HTML.

Serves handout HTML/PDF files from --dir AND exposes:
  - GET  /api/health  -> checks configured LLM provider (OpenAI / DeepSeek / Gemini / local Ollama)
  - POST /api/ask     -> answers student questions in-context with ai-tutor zero-AI-speak & persona rules

Usage:
  python3 scripts/tutor_local_server.py --dir /path/to/handouts --port 8765
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def detect_provider() -> dict[str, Any]:
    """Detect available LLM endpoint from env vars or local Ollama without requiring extra packages."""
    if os.environ.get("OPENAI_API_KEY"):
        return {
            "provider": "openai_compat",
            "base_url": os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            "api_key": os.environ["OPENAI_API_KEY"],
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        }
    if os.environ.get("DEEPSEEK_API_KEY"):
        return {
            "provider": "openai_compat",
            "base_url": os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").rstrip("/"),
            "api_key": os.environ["DEEPSEEK_API_KEY"],
            "model": os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
        }
    if os.environ.get("GEMINI_API_KEY"):
        return {
            "provider": "gemini",
            "api_key": os.environ["GEMINI_API_KEY"],
            "model": os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
        }
    # Quick probe for local Ollama
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name") for m in data.get("models", []) if m.get("name")]
            if models:
                return {"provider": "ollama", "base_url": "http://127.0.0.1:11434", "model": models[0]}
    except Exception:
        pass
    return {"provider": "unconfigured", "model": "none"}


def call_llm(payload: dict[str, Any], cfg: dict[str, Any]) -> str:
    persona = payload.get("persona") or "靠谱学长"
    section = payload.get("section") or "当前章节"
    step = payload.get("stepTitle") or ""
    pinned = payload.get("pinned") or ""
    quote = payload.get("quote") or ""
    question = (payload.get("prompt") or "").strip()
    history = payload.get("history") or []

    sys_prompt = (
        f"你是大学学科私教，人设【{persona}】。要求：说人话、零 AI 腔（严禁综上所述/值得注意的是/本质上体现了/底层逻辑/闭环/赋能）、"
        "口癖绝不准放进公式或符号里、陌生符号先交代白话含义，回答简明分步（一般 120–240 字），尽量帮学生立刻接回刚才卡住的步骤。"
    )
    ctx_parts = [f"当前节：{section}"]
    if step:
        ctx_parts.append(f"当前白板停顿步骤：{step}")
    if pinned:
        ctx_parts.append(f"学生钉住的公式：{pinned}")
    if quote:
        ctx_parts.append(f"划选原文：{quote}")
    user_msg = "\n".join(ctx_parts) + f"\n学生提问：{question}"

    prov = cfg["provider"]
    if prov == "unconfigured":
        return (
            "本地服务已连上，但还没检测到模型密钥或 Ollama：\n"
            "• 在终端设置 OPENAI_API_KEY / DEEPSEEK_API_KEY / GEMINI_API_KEY 后重启本服务；\n"
            "• 或启动本地 Ollama（http://127.0.0.1:11434）即可直接页内实时回答。\n"
            "目前也可以点“复制当前上下文”粘贴回主 AI 对话窗问我！"
        )

    if prov == "openai_compat":
        msgs = [{"role": "system", "content": sys_prompt}]
        for h in history[-4:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                msgs.append({"role": h["role"], "content": str(h["content"])})
        msgs.append({"role": "user", "content": user_msg})
        body = json.dumps({"model": cfg["model"], "messages": msgs, "temperature": 0.4}).encode("utf-8")
        req = urllib.request.Request(
            cfg["base_url"] + "/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {cfg['api_key']}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()

    if prov == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['model']}:generateContent?key={cfg['api_key']}"
        body = json.dumps({
            "systemInstruction": {"parts": [{"text": sys_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_msg}]}],
        }).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    if prov == "ollama":
        body = json.dumps({
            "model": cfg["model"],
            "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
            "stream": False,
        }).encode("utf-8")
        req = urllib.request.Request(
            cfg["base_url"] + "/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["message"]["content"].strip()

    return "Unsupported provider"


class TutorBridgeHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.end_headers()

    def _send_json(self, code: int, obj: dict[str, Any]) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?")[0] == "/api/health":
            cfg = detect_provider()
            self._send_json(200, {"ok": True, "provider": cfg["provider"], "model": cfg["model"]})
            return
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        if self.path.split("?")[0] != "/api/ask":
            self._send_json(404, {"ok": False, "error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            cfg = detect_provider()
            answer = call_llm(payload, cfg)
            self._send_json(200, {"ok": True, "provider": cfg["provider"], "model": cfg["model"], "answer": answer})
        except urllib.error.URLError as exc:
            self._send_json(502, {"ok": False, "error": f"Upstream LLM error: {exc}"})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep terminal output clean


def main() -> int:
    parser = argparse.ArgumentParser(description="Local HTTP + Live LLM bridge for ai-tutor interactive textbooks.")
    parser.add_argument("--dir", default=".", help="Directory containing generated HTML/PDF files.")
    parser.add_argument("--port", type=int, default=8765, help="Localhost port (default: 8765).")
    args = parser.parse_args()

    serve_dir = Path(args.dir).expanduser().resolve()
    cfg = detect_provider()
    handler = functools.partial(TutorBridgeHandler, directory=str(serve_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"AI-Tutor Local Bridge running at http://127.0.0.1:{args.port}/ (serving {serve_dir})")
    print(f"Detected LLM provider: {cfg['provider']} (model={cfg['model']})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped local bridge.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

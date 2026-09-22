"""API arm via the author's OpenCode Go plan (OpenAI-compatible endpoint), PREREG A9.

The key comes only from the OC_KEY environment variable; it is never logged or stored.
Requests identify this client honestly and carry one stable session id per run.
"""
from __future__ import annotations

import base64
import io
import json
import os
import time
import urllib.request

from nfse_canvas.arms.prompt import INSTRUCTION, exemplar

ZEN_URL = "https://opencode.ai/zen/go/v1/chat/completions"
USER_AGENT = "nfse-canvas-eval/0.1"
SESSION = str(__import__("uuid").uuid4())


def _data_url(img) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def build_payload(model: str, target) -> dict:
    ex_img, ex_ans = exemplar()
    user = lambda img: {"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": _data_url(img)}}, {"type": "text", "text": INSTRUCTION}]}
    return {"model": model, "temperature": 0, "max_tokens": 1200,
            "messages": [user(ex_img), {"role": "assistant", "content": ex_ans}, user(target)]}


def _zen_post(payload: dict) -> dict:
    key = os.environ["OC_KEY"]
    req = urllib.request.Request(ZEN_URL, data=json.dumps(payload).encode(), headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
        "User-Agent": USER_AGENT, "x-opencode-session": SESSION})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def run_one(model: str, img, post=_zen_post) -> dict:
    t0 = time.time()
    resp = post(build_payload(model, img))
    usage = resp.get("usage", {})
    return {"arm": f"api:{model}", "seed": 0, "seconds": time.time() - t0,
            "text": resp["choices"][0]["message"]["content"] or "",
            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens")}

#!/usr/bin/env python3
"""Verify the LLM/Groq key setup with one tiny request (stdlib only).

Usage:
    cp .env.example .env   # then paste your key into .env locally
    python3 automation/test_llm.py

Reads LLM_API_KEY (or GROQ_API_KEY), LLM_BASE_URL and LLM_MODEL from the
environment or the repo-root .env (gitignored), defaulting a `gsk_...`
Groq key to https://api.groq.com/openai/v1 + openai/gpt-oss-120b.
Prints Groq's rate-limit headers so you can see your actual free limits.
Never prints the full key. Exit codes: 0 ok, 1 API error, 2 not configured.
"""
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_local_env():
    try:
        with open(os.path.join(ROOT, ".env"), encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name, value = name.strip(), value.strip().strip('"').strip("'")
        if name and value and name not in os.environ:
            os.environ[name] = value


def masked(key):
    return key[:4] + "..." + key[-4:] if len(key) > 8 else "(short)"


def main():
    load_local_env()
    key = (os.environ.get("LLM_API_KEY") or os.environ.get("GROQ_API_KEY") or "").strip()
    if not key or "replace_with" in key:
        print("No LLM key configured yet.")
        print("1. Create a free Groq key: https://console.groq.com/keys")
        print("2. Locally:  cp .env.example .env  then paste the key into .env")
        print("   (NEVER paste the key in chat or commit it.)")
        print("3. GitHub Actions: Settings -> Secrets and variables -> Actions")
        print("   add LLM_API_KEY, LLM_BASE_URL, LLM_MODEL (see .env.example).")
        print("4. Re-run: python3 automation/test_llm.py")
        return 2

    groq_key = key.startswith("gsk_") or bool((os.environ.get("GROQ_API_KEY") or "").strip())
    base = (os.environ.get("LLM_BASE_URL") or "").strip().rstrip("/") or (
        "https://api.groq.com/openai/v1" if groq_key else "https://api.openai.com/v1")
    is_groq = "groq.com" in base
    model = (os.environ.get("LLM_MODEL") or os.environ.get("GROQ_MODEL") or "").strip() or (
        "openai/gpt-oss-120b" if is_groq else "gpt-4o-mini")
    print(f"Key:    {masked(key)}")
    print(f"Base:   {base}")
    print(f"Model:  {model}")

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": 'Reply with JSON only: {"ok":true}'}],
        "temperature": 0,
    }
    if is_groq and (model.startswith("openai/gpt-oss") or model.startswith("qwen/qwen3")):
        payload.update({"max_completion_tokens": 512, "reasoning_effort": "low",
                        "reasoning_format": "hidden"})
    else:
        payload["max_tokens"] = 512

    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}",
                 "User-Agent": "GoogBriefBot/1.0 (setup test)"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
            headers = resp.headers
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read()[:500].decode("utf-8", "ignore").strip()
        except Exception:
            pass
        print(f"FAILED: HTTP {exc.code} {detail}")
        if exc.code == 401:
            print("Hint: key is invalid/revoked — create a new one at https://console.groq.com/keys")
        elif exc.code == 429:
            print("Hint: rate limited (free: 10 req/min, 100 req/day, 8K tokens/min, "
                  "200K tokens/day per model). Wait for the window, then retry.")
        elif exc.code == 400:
            print("Hint: model not accepted — LLM_MODEL must be a current Groq free model, "
                  "e.g. openai/gpt-oss-120b (llama-3.3-70b-versatile is no longer free).")
        return 1
    except Exception as exc:
        print(f"FAILED: {exc}")
        return 1

    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    usage = data.get("usage") or {}
    print(f"Reply:  {content.strip()[:200]}")
    if usage:
        print(f"Usage:  prompt={usage.get('prompt_tokens')} completion={usage.get('completion_tokens')} "
              f"total={usage.get('total_tokens')}")
    for header in ("x-ratelimit-limit-requests", "x-ratelimit-remaining-requests",
                   "x-ratelimit-limit-tokens", "x-ratelimit-remaining-tokens",
                   "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens"):
        if headers.get(header):
            print(f"{header}: {headers[header]}")
    print("OK — key works. The daily pipeline will use it via LLM_API_KEY "
          "(or the same values as GitHub secrets).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

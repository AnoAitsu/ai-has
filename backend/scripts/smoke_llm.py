"""Live smoke test for the LLM wrapper (supports Ollama and Gemini).

Prints PASS or FAIL for each check:
  1. Plain text generation
  2. JSON intent classification
  3. Function calling (create_ticket)

Usage:
    python scripts/smoke_llm.py
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass

provider = os.getenv("LLM_PROVIDER", "ollama").lower().strip()
if provider == "gemini" and not os.getenv("GEMINI_API_KEY"):
    print("SKIP — GEMINI_API_KEY not set. Set it in .env or the environment to run this smoke test.")
    sys.exit(0)

from app import llm

PASS = "PASS"
FAIL = "FAIL"
results = []


def check(label, fn):
    try:
        result = fn()
        print(f"  {PASS}  {label}")
        if result is not None:
            print(f"       → {str(result)[:120]}")
        results.append(True)
    except Exception as exc:
        print(f"  {FAIL}  {label}: {exc}")
        results.append(False)


print(f"\n=== AI-HAS LLM Smoke Test (Provider: {provider.upper()}) ===\n")

# 1. Plain text reply
check(
    "generate_text: simple IT question",
    lambda: llm.generate_text(
        "You are a concise IT assistant.",
        "In one sentence, what does VPN stand for?",
        temperature=0.2,
    ),
)

# 2. JSON reply (intent classification)
def _json_check():
    data = llm.generate_json(
        'Classify the user message as one of: ANSWER_QUESTION, PASSWORD_RESET, '
        'CREATE_TICKET, ESCALATE, OUT_OF_SCOPE. Reply with JSON {"intent": "<INTENT>"}.',
        "My VPN won't connect.",
    )
    assert isinstance(data, dict), f"Expected dict, got {type(data)}"
    assert "intent" in data, f"Missing 'intent' key: {data}"
    return data

check("generate_json: intent classification returns valid JSON", _json_check)

# 3. Function calling → create_ticket
def _tool_check():
    from app.tools import TOOLS
    create_ticket_tool = next(t for t in TOOLS if t["function"]["name"] == "create_ticket")
    result = llm.generate_with_tools(
        system_prompt="Extract the parameters needed to perform the requested action.",
        messages=[
            {"role": "user", "content": "My laptop screen is flickering. Please log a high-priority hardware ticket."}
        ],
        tools=[create_ticket_tool],
    )
    assert isinstance(result, dict), f"Expected dict, got {type(result)}"
    return result

check("generate_with_tools: function calling structure verified", _tool_check)

# Summary
print()
passed = sum(results)
total = len(results)
print(f"=== {passed}/{total} checks passed ===")
if passed < total:
    sys.exit(1)

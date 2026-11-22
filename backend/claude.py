import os

from anthropic import Anthropic, APIConnectionError, APIStatusError


def configured():
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("NB_CLAUDE_API_KEY"))


def complete(system, prompt):
    api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("NB_CLAUDE_API_KEY")
    if not api_key:
        return None, "Claude is not configured"

    model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    try:
        response = Anthropic(api_key=api_key).messages.create(
            model=model,
            max_tokens=800,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except APIStatusError as error:
        return None, f"Claude provider returned HTTP {error.status_code}"
    except APIConnectionError:
        return None, "Claude provider is unavailable"

    text = "".join(block.text for block in response.content if hasattr(block, "text")).strip()
    if not text:
        return None, "Claude returned an empty response"
    return text, None


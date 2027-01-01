"""LLM helpers. Works with any OpenAI-compatible API; the app still runs without one."""
import os
import re
from data import SKILLS

def ask(prompt):
    if not os.getenv("LLM_API_KEY"):
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=os.getenv("LLM_BASE_URL") or None)
        reply = client.chat.completions.create(
            model=os.environ["LLM_MODEL"], messages=[{"role": "user", "content": prompt}])
        return reply.choices[0].message.content
    except Exception as e:
        print("LLM error:", e)
        return None

def find_claims(text):
    # keyword match: a claim is only a claim until a task proves it
    low = text.lower()
    return {
        skill for skill, (_, _, words, _) in SKILLS.items()
        if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", low) for word in words)
    }

def find_evidence(text):
    low = text.lower()
    return {
        skill: matched
        for skill, (_, _, words, _) in SKILLS.items()
        if (matched := next((word for word in words
                             if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", low)), None))
    }

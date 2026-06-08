#!/usr/bin/env python3
from openai import OpenAI

API_KEY = "sk-qsIWOY8jWlPjW8Qb9e138e2a33384f848a82Fa394eF8E4Fe"
BASE_URL = "https://api.xi-ai.cn/v1"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

print("Testing API connection...")
print(f"Base URL: {BASE_URL}\n")

# Try to list models first
try:
    models = client.models.list()
    print("Available models:")
    for model in models.data:
        print(f"  - {model.id}")
except Exception as e:
    print(f"Cannot list models: {e}")

# Test with a common model name

try:
    response = client.chat.completions.create(
        model="gemini-3-flash-preview-thinking",
        messages=[{"role": "user", "content": "Say 'OK'"}],
        max_tokens=5
    )
    print(f"✓ Success: {response.choices[0].message.content}")
except Exception as e:
    print(f"✗ Failed: {e}")

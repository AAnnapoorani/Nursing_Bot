import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
model = os.getenv("OPENAI_MODEL")

if not api_key:
    raise ValueError("OPENAI_API_KEY is missing")
if not model:
    raise ValueError("OPENAI_MODEL is missing")

# Masked indicator for confirmation without exposing secret
print(f"API Key detected: {'*' * 8}...{api_key[-4:] if len(api_key) > 4 else '****'}")
print(f"Configured Model: {model}")

client = OpenAI(api_key=api_key)

try:
    print(f"\nAttempting generation with model '{model}' via client.responses.create...")
    response = client.responses.create(
        model=model,
        instructions="You are a nursing career awareness assistant.",
        input="Explain three career opportunities after B.Sc Nursing."
    )
    print("\nModel:", model)
    print("\nResponse:")
    print(response.output_text)
except Exception as error:
    print("\nAPI request failed:", error)


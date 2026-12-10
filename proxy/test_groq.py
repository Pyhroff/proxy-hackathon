import os
from groq import Groq


def main():
    """Explicit manual provider smoke test; pytest import does not make API calls."""
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY not found")

    client = Groq(api_key=api_key)

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "user",
                "content": "Say hello in one sentence."
            }
        ]
    )

    print(response.choices[0].message.content)

if __name__ == "__main__":
    main()

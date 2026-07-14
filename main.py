"""
main.py
-------
Simple command-line chat loop for the SaaS Support Copilot agent.

Run with:
    python main.py

Type 'exit' or 'quit' to stop.
"""

from dotenv import load_dotenv
load_dotenv()  # loads GROQ_API_KEY and TAVILY_API_KEY from .env

from agent import run_agent


def main():
    print("=" * 60)
    print("SaaS Support Copilot")
    print("Ask about tickets, past incidents, live web info, or paste")
    print("a raw customer email to extract structured fields from it.")
    print("Type 'exit' to quit.")
    print("=" * 60)

    while True:
        user_input = input("\nYou: ").strip()

        if user_input.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        answer = run_agent(user_input)
        print(f"\nAgent: {answer}")


if __name__ == "__main__":
    main()

import sys
import asyncio
import os
from core import DynaAgent

os.system("") # Enable ANSI escape sequences on Windows Native CMD/Powershell

class Colors:
    USER = '\033[92m'    # Green
    AGENT = '\033[96m'   # Cyan
    SYSTEM = '\033[95m'  # Magenta
    DIM = '\033[2m'      # Dimmed/Gray
    BOLD = '\033[1m'     # Bold
    RESET = '\033[0m'    # Reset

def show(who: str, text: str = "", code: str = ""):
    if who == "Agent":
        prefix = f"{Colors.BOLD}{Colors.AGENT}❯ DynaAgent{Colors.RESET}"
    else:
        prefix = f"{Colors.BOLD}{Colors.SYSTEM}❯ {who}{Colors.RESET}"
        
    print(f"{prefix} {Colors.DIM}•{Colors.RESET} {text}")
    if code:
        indented = "\n".join("    " + line for line in code.split("\n"))
        print(f"{Colors.DIM}{indented}{Colors.RESET}")
    print()

def ask(history, text):
    if not history:
        return text

    out = ["Chat so far:"]
    for item in history[-4:]:
        out.append(f"User: {item['q']}\nAnswer: {item['a']}")
    out.append(f"New user message: {text}")
    return "\n\n".join(out)

async def main():
    dynaagent = DynaAgent()
    dynaagent.on_event(show)
    history = []

    if not sys.stdin.isatty():
        question = sys.stdin.read().strip()
        if not question:
            question = "What is 25 multiplied by 4?"
            print(f"Using default question: {question}")
        await dynaagent.execute(question)
        return

    print(f"{Colors.BOLD}{Colors.AGENT}❯ DynaAgent{Colors.RESET} {Colors.DIM}•{Colors.RESET} {Colors.BOLD}Hi I am DynaAgent!{Colors.RESET} {Colors.DIM}Ask me Anything, or Type 'exit' or 'quit' to Stop.{Colors.RESET}\n")
    while True:
        try:
            print(f"{Colors.BOLD}{Colors.USER}❯ You{Colors.RESET} {Colors.DIM}•{Colors.RESET} ", end="", flush=True)
            question = input().strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Colors.DIM}Exiting...{Colors.RESET}")
            break

        if not question:
            continue
        if question.lower() in ["exit", "quit"]:
            break

        formatted_question = ask(history, question)
        answer = await dynaagent.execute(formatted_question)
        history.append({"q": question, "a": answer})

if __name__ == "__main__":
    asyncio.run(main())
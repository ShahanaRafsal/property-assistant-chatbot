"""Terminal chat: python -m chatbot.cli   (list saved leads: python -m chatbot.cli --leads)"""

import os
import sys

from .dialog import GREETING, Chatbot
from .leads import LeadStore
from .llm import LLMClient
from .search import PropertyIndex


def build_bot() -> Chatbot:
    return Chatbot(PropertyIndex.from_file(), LeadStore(os.environ.get("LEADS_DB", "leads.db")),
                   llm=LLMClient.from_env())


def main() -> None:
    if "--leads" in sys.argv:
        for lead in LeadStore(os.environ.get("LEADS_DB", "leads.db")).list_leads():
            print(lead)
        return
    bot = build_bot()
    session = bot.new_session()
    print("Bot:", GREETING)
    while True:
        try:
            message = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message.strip().lower() in {"quit", "exit"}:
            break
        print("Bot:", bot.handle(session, message).text)


if __name__ == "__main__":
    main()
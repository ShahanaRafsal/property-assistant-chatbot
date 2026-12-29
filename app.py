"""Flask web app: python app.py  ->  http://127.0.0.1:5000"""

from __future__ import annotations

import os
import threading
from collections import OrderedDict

from flask import Flask, jsonify, request, send_from_directory

from chatbot import Chatbot, LeadStore, LLMClient, PropertyIndex
from chatbot.dialog import GREETING

MAX_SESSIONS = 500
MAX_MESSAGE_LENGTH = 500


def create_app(bot: Chatbot | None = None) -> Flask:
    app = Flask(__name__, static_folder="static")
    bot = bot or Chatbot(PropertyIndex.from_file(),
                         LeadStore(os.environ.get("LEADS_DB", "leads.db")),
                         llm=LLMClient.from_env())
    sessions: OrderedDict = OrderedDict()
    lock = threading.Lock()

    def get_session(session_id: str):
        with lock:
            if session_id not in sessions:
                sessions[session_id] = bot.new_session()
                while len(sessions) > MAX_SESSIONS:  # evict the oldest conversations
                    sessions.popitem(last=False)
            sessions.move_to_end(session_id)
            return sessions[session_id]

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", llm_enabled=bot.llm is not None)

    @app.post("/api/chat")
    def chat():
        payload = request.get_json(silent=True) or {}
        session_id = str(payload.get("session_id", ""))[:64]
        message = str(payload.get("message", ""))
        if not session_id:
            return jsonify(error="session_id is required"), 400
        if len(message) > MAX_MESSAGE_LENGTH:
            return jsonify(error="message too long"), 400
        if message == "__start__":
            return jsonify(reply=GREETING, properties=[], stage="search")
        session = get_session(session_id)
        with lock:
            reply = bot.handle(session, message)
        return jsonify(reply=reply.text, properties=reply.properties, stage=reply.stage)

    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
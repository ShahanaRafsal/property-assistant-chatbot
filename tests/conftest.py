import pytest

from chatbot import Chatbot, LeadStore, PropertyIndex


@pytest.fixture
def bot(tmp_path):
    return Chatbot(PropertyIndex.from_file(), LeadStore(str(tmp_path / "leads.db")))


@pytest.fixture
def session(bot):
    return bot.new_session()
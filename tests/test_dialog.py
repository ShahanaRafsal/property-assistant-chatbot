def say(bot, session, text):
    return bot.handle(session, text)


def test_full_conversation_saves_a_lead(bot, session):
    assert "rent or buy" in say(bot, session, "hi").text.lower()
    assert "budget" in say(bot, session, "I want to rent").text.lower()
    assert "bedrooms" in say(bot, session, "12000").text.lower()
    reply = say(bot, session, "2")
    assert reply.properties and "Here are the best matches" in reply.text

    assert "your name" in say(bot, session, "book a viewing for #6").text.lower()
    assert "phone" in say(bot, session, "my name is sara ahmed").text.lower()
    assert "valid phone" in say(bot, session, "12345").text.lower()
    assert "email" in say(bot, session, "55123456").text.lower()
    done = say(bot, session, "sara@example.com")
    assert "agent will contact you about #6" in done.text

    leads = bot.leads.list_leads()
    assert len(leads) == 1
    assert leads[0]["name"] == "Sara Ahmed" and leads[0]["phone"] == "+97455123456"
    assert leads[0]["property_id"] == 6 and leads[0]["label"] in {"hot", "warm"}


def test_one_message_search_skips_questions(bot, session):
    reply = say(bot, session, "3 bedroom apartment in the pearl to buy under 3 million")
    assert reply.properties
    assert all(p["purpose"] == "buy" and p["price"] <= 3_000_000 for p in reply.properties)


def test_any_skips_budget_and_bedrooms(bot, session):
    say(bot, session, "I want to rent")
    say(bot, session, "any")
    reply = say(bot, session, "any")
    assert reply.properties


def test_show_more_pages_through_results(bot, session):
    say(bot, session, "apartment to rent under 20000")
    first = say(bot, session, "any")
    second = say(bot, session, "show more")
    first_ids = {p["id"] for p in first.properties}
    assert second.properties and first_ids.isdisjoint({p["id"] for p in second.properties})


def test_over_budget_fallback_is_flagged(bot, session):
    # the only 4-bed villa to rent costs 26,000: above 22,000 but within 25% slack
    reply = say(bot, session, "4 bedroom villa to rent in Al Waab under 22000")
    assert reply.properties
    assert "slightly above" in reply.text
    assert all(p["price"] > 22000 for p in reply.properties)


def test_no_results_message(bot, session):
    reply = say(bot, session, "studio to buy under 1000 in lusail")
    assert "couldn't find" in reply.text.lower()


def test_viewing_before_search_redirects(bot, session):
    assert "find a property first" in say(bot, session, "book a viewing").text.lower()


def test_cancel_leaves_lead_flow(bot, session):
    say(bot, session, "2 bedroom apartment to rent under 15000")
    say(bot, session, "book the first one")
    assert session.stage == "lead_name"
    assert "cancelled" in say(bot, session, "never mind").text.lower()
    assert session.stage == "search"
    assert bot.leads.list_leads() == []


def test_reset_clears_filters(bot, session):
    say(bot, session, "I want to rent")
    say(bot, session, "start over")
    assert session.filters == {}


def test_unknown_message_gives_help(bot, session):
    assert "didn't catch that" in say(bot, session, "blah blah").text


def test_empty_message(bot, session):
    assert "type a message" in say(bot, session, "   ").text.lower()


def test_bare_number_answers_the_bedrooms_question(bot, session):
    assert "budget" in say(bot, session, "I want to rent a flat in lusail").text.lower()
    assert "bedrooms" in say(bot, session, "12k").text.lower()
    assert session.awaiting == "bedrooms"
    reply = say(bot, session, "2")
    assert session.filters["bedrooms"] == 2
    assert reply.properties
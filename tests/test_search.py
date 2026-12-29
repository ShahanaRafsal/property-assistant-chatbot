from chatbot.search import PropertyIndex, describe, format_price


def test_budget_is_a_hard_limit():
    index = PropertyIndex.from_file()
    for match in index.search({"purpose": "rent", "budget_max": 9000}):
        assert match.property["price"] <= 9000
        assert match.property["purpose"] == "rent"


def test_area_match_ranks_first():
    index = PropertyIndex.from_file()
    matches = index.search({"purpose": "rent", "bedrooms": 2, "area": "Lusail", "budget_max": 20000})
    assert matches[0].property["area"] == "Lusail"
    assert matches[0].property["bedrooms"] == 2


def test_bedrooms_more_than_one_off_are_excluded():
    index = PropertyIndex.from_file()
    for match in index.search({"purpose": "rent", "bedrooms": 2}):
        assert abs(match.property["bedrooms"] - 2) <= 1


def test_budget_slack_widens_results():
    index = PropertyIndex.from_file()
    strict = index.search({"purpose": "rent", "bedrooms": 3, "budget_max": 15000})
    relaxed = index.search({"purpose": "rent", "bedrooms": 3, "budget_max": 15000}, budget_slack=1.25)
    assert len(relaxed) >= len(strict)


def test_formatting():
    prop = {"id": 1, "purpose": "rent", "type": "apartment", "bedrooms": 0, "area": "West Bay",
            "price": 5200, "size_sqm": 45, "furnished": True}
    assert format_price(prop) == "QAR 5,200/month"
    assert describe(prop).startswith("#1 Studio apartment in West Bay")
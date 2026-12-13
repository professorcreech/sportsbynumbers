from players import draft_declared as dd
def fake(url):
    if "page=1" in url: return {"pageCount": 1, "items": [{"$ref": "http://x/draft/athletes/1?lang=en"}, {"$ref": "http://x/draft/athletes/2?lang=en"}]}
    if "/athletes/1" in url: return {"fullName": "A One", "athlete": {"$ref": "http://x/college-football/athletes/4950400"}, "team": {"$ref": "http://x/teams/194"}, "position": {"abbreviation": "LB"}, "height": 76, "weight": 241}
    return {"fullName": "No Athlete"}
def test_fetch_parses_refs_and_skips_missing_athlete():
    rows = dd.fetch(2026, get=fake, workers=2)
    assert rows == [dict(player_id="4950400", name="A One", college_team_id="194", pos="LB", height=76, weight=241)]

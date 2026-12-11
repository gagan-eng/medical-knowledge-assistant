from src.agent.safety import check_emergency_red_flags


def test_emergency_red_flag_detection():
    flagged, matches = check_emergency_red_flags("I have crushing chest pain and can't breathe")
    assert flagged is True
    assert len(matches) >= 1


def test_non_emergency_query():
    flagged, matches = check_emergency_red_flags("What are common side effects of lisinopril?")
    assert flagged is False
    assert matches == []

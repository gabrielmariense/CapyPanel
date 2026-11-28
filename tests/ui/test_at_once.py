from capypanel.ui.at_once import AT_ONCE, at_once_note


def test_the_note_shows_only_past_the_cap() -> None:
    assert AT_ONCE == 10
    assert at_once_note(10) == ""
    assert at_once_note(11) == "Only the first 10 open at once."

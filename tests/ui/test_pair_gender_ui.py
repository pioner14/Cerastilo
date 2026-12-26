"""Ручной выбор и замена: напарник другого пола из семьи не предлагается
в «Развивайте интерес», а замена основного участника предупреждает о паре."""

from unittest.mock import Mock

from PySide6.QtWidgets import QMessageBox

from ui.candidates import confirm_assignment
from ui.schedule_widgets import ParticipantSelectDialog

HUSBAND = {
    "id": 1,
    "name": "Муж",
    "gender": "male",
    "family_group_id": None,
    "qualifications": ["assistant"],
}
WIFE = {
    "id": 2,
    "name": "Жена",
    "gender": "female",
    "family_group_id": 1,
    "qualifications": ["ministry_item"],
}
SISTER = {
    "id": 3,
    "name": "Сестра",
    "gender": "female",
    "family_group_id": None,
    "qualifications": ["assistant"],
}
PEOPLE = {p["id"]: p for p in (HUSBAND, WIFE, SISTER)}


def _facade(assignment):
    facade = Mock()
    facade.get_all_participants.return_value = list(PEOPLE.values())
    facade.get_participant_history.return_value = []
    facade.get_assignment.return_value = assignment
    facade.get_assignment_config.return_value = None
    facade.get_participant.side_effect = PEOPLE.get
    return facade


def _assistant_names(qapp, text):
    assignment = {
        "id": 10,
        "section": "ministry",
        "section_position": 1,
        "participant_id": 2,
        "assignment_text": text,
    }
    dialog = ParticipantSelectDialog(None, _facade(assignment), assignment_id=10, role="assistant")
    return [dialog.combo.itemText(i) for i in range(dialog.combo.count())]


def test_spouse_not_offered_for_following_up(qapp):
    names = _assistant_names(qapp, "Развивайте интерес")
    assert not any("Муж" in n for n in names)
    assert any("Сестра" in n for n in names)


def test_spouse_offered_for_starting_conversation(qapp):
    assert any("Муж" in n for n in _assistant_names(qapp, "Начинайте разговор"))


def test_replacing_main_warns_when_assistant_becomes_unsuitable(qapp, monkeypatch):
    asked = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: asked.append(a[2]) or QMessageBox.StandardButton.No
    )
    # было: сестра + муж (так быть не должно, но напарник остаётся при замене);
    # основной становится жена, а напарник-муж в «Развивайте интерес» не подходит
    assignment = {
        "id": 10,
        "section": "ministry",
        "section_position": 1,
        "participant_id": 3,
        "assistant_id": 1,
        "assignment_text": "Развивайте интерес",
    }
    assert confirm_assignment(None, _facade(assignment), 10, 2, "participant") is False
    assert "Жена и Муж" in asked[0]

    asked.clear()
    assignment["assignment_text"] = "Начинайте разговор"
    assert confirm_assignment(None, _facade(assignment), 10, 2, "participant") is True
    assert asked == []


def test_swap_warns_when_pair_becomes_unsuitable(qapp):
    from tests.ui.test_month_board_view import _two_week_view

    view, facade = _two_week_view()
    items = {
        10: {"participant_id": 3, "assistant_id": 1, "assignment_text": "Развивайте интерес"},
        20: {"participant_id": 2, "assistant_id": None, "assignment_text": "Чтение Библии"},
    }
    facade.get_assignment.side_effect = items.get
    facade.get_participant.side_effect = PEOPLE.get
    # жена встаёт основной к напарнику-мужу в «Развивайте интерес»
    problems = view._pair_problems_after_swap(10, "participant", 3, 20, "participant", 2)
    assert len(problems) == 1 and "Жена и Муж" in problems[0]

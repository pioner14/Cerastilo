"""«Ведёт председатель» в окне выбора участника (касание ячейки на планшете)."""

from unittest.mock import Mock, patch

from ui.schedule_widgets import ParticipantSelectDialog


def _dialog(assignment):
    facade = Mock()
    facade.get_assignment.return_value = assignment
    with patch("ui.schedule_widgets.list_candidates", return_value=[]):
        return ParticipantSelectDialog(None, facade, assignment_id=assignment["id"])


def test_select_dialog_offers_and_preselects_chairman_led(qapp):
    dialog = _dialog(
        {"id": 7, "section_position": "1", "assignment_type": "living", "status": "chairman_led"}
    )
    assert dialog.get_selected_id() == "chairman_led"
    assert not dialog.combo.isEnabled()
    dialog.chairman_led.setChecked(False)
    assert dialog.get_selected_id() is None


def test_select_dialog_hides_chairman_led_for_chairman_slot(qapp):
    dialog = _dialog({"id": 1, "section_position": "chairman", "status": "assigned"})
    assert dialog.chairman_led is None
    assert dialog.get_selected_id() is None

"""Второй учебный зал (шаг 2): окна, доска месяца и фильтры экспорта."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from core.export.compact_layout import build_week_layout
from core.export.fetcher import DataFetcher
from core.models import Assignment, AssignmentStatus, Setting, Week
from core.month_board import build_month_board
from core.repositories.week_repository import WeekRepository
from core.second_hall import (
    COUNSELOR_SETTING,
    SETTING_KEY,
    hall_allows,
    original_number,
    split_halls,
)
from tests.test_logic_orm import InMemoryDatabaseManager
from ui.candidates import list_candidates
from ui.month_board_view import MonthBoardView
from ui.participant_dialog import ParticipantEditDialog
from ui.schedule_view import ScheduleView
from ui.settings_view import SettingsView


# --- Чистые функции -------------------------------------------------------


def test_split_halls_and_original_number():
    main = {"id": 1}
    copy = {"id": 2, "hall": 2}
    explicit_main = {"id": 3, "hall": 1}
    odd = {"id": 4, "hall": None}

    assert split_halls([main, copy, explicit_main, odd]) == ([main, explicit_main, odd], [copy])
    assert original_number("3-2") == "3"
    assert original_number("10-2") == "10"
    assert original_number("4") == "4"
    assert original_number(None) == ""


def test_hall_allows():
    assert hall_allows("main", 1)
    assert not hall_allows("main", 2)
    assert not hall_allows("aux", 1)
    assert hall_allows("aux", 2)
    assert hall_allows("both", 1)
    assert hall_allows("both", 2)
    # Пустое значение считается главным залом
    assert hall_allows(None, 1)
    assert not hall_allows(None, 2)


# --- Данные: get_week_data и выборка экспорта ----------------------------


@pytest.fixture
def hall_db():
    db = InMemoryDatabaseManager()
    try:
        with db.get_session() as session:
            session.add(Setting(key=SETTING_KEY, value="1"))
            week = Week(week_title="Неделя", start_date=date(2027, 3, 1))
            session.add(week)
            session.flush()
            session.add_all(
                [
                    Assignment(
                        week_id=week.id,
                        assignment_number="3",
                        assignment_text="Чтение Библии",
                        assignment_type="reading",
                        section="treasures",
                        section_position="3",
                        status=AssignmentStatus.EMPTY.value,
                    ),
                    Assignment(
                        week_id=week.id,
                        assignment_number="3-2",
                        assignment_text="Чтение Библии",
                        assignment_type="reading",
                        section="treasures",
                        section_position="3",
                        status=AssignmentStatus.EMPTY.value,
                        hall=2,
                    ),
                ]
            )
            session.commit()
            week_id = week.id
        yield db, week_id
    finally:
        db.close()


def test_get_week_data_has_hall_and_second_hall_active(hall_db):
    db, week_id = hall_db
    data = WeekRepository(db).get_week_data(week_id)

    assert data["week"]["second_hall_active"] is True
    assert data["week"]["second_hall"] is None
    by_number = {a["assignment_number"]: a for a in data["assignments"]}
    assert by_number["3"]["hall"] == 1
    assert by_number["3-2"]["hall"] == 2


def test_fetcher_export_includes_second_hall(hall_db):
    db, week_id = hall_db
    with db.get_session() as session:
        weeks = DataFetcher().fetch_weeks(session, [week_id])

    assert len(weeks) == 1
    # Копия зала 2 показывает номер своего оригинала (он сдвигается вместе
    # с оригиналом, если выше добавлен внеочередной пункт)
    numbers = sorted((a["text"], a["hall"]) for a in weeks[0]["assignments"])
    assert numbers == [("3. Чтение Библии", 1), ("3. Чтение Библии", 2)]


# --- Доска месяца ---------------------------------------------------------


def _assignment(aid, number, section, atype, text, hall=None, pid=None, name=None):
    item = {
        "id": aid,
        "assignment_number": number,
        "section": section,
        "assignment_type": atype,
        "assignment_text": text,
        "participant_id": pid,
        "participant_name": name,
        "status": "assigned" if pid else "empty",
    }
    if hall is not None:
        item["hall"] = hall
    return item


def _board_week(assignments):
    return {
        "week": {
            "id": 1,
            "week_title": "1–7 марта",
            "start_date": "2027-03-01",
            "special_event": None,
        },
        "assignments": assignments,
    }


def _main_week_assignments():
    return [
        _assignment(1, "chairman", "fixed", "role", "Председатель", pid=10, name="Белых Д."),
        _assignment(2, "3", "treasures", "reading", "Чтение Библии", pid=11, name="Тарасюк Т."),
        _assignment(3, "4", "ministry", "student", "Начинайте разговор", pid=12, name="Белых О."),
        _assignment(4, "5", "ministry", "student", "Речь", pid=13, name="Орлова П."),
        _assignment(5, "8", "cbs", "cbs", "Изучение Библии", pid=10, name="Белых Д."),
        _assignment(6, "prayer_close", "fixed", "role", "Молитва", pid=14, name="Ларцев В."),
    ]


def test_month_board_without_copies_keeps_old_rows():
    board = build_month_board([_board_week(_main_week_assignments())], [])

    assert [row["label"] for row in board["rows"]] == [
        "Председатель",
        "Чтение Библии",
        "Служение · 1",
        "Служение · 2",
        "Изучение Библии",
        "Молитва (конец)",
    ]
    assert all(row["section"] != "hall2" for row in board["rows"])


def test_month_board_copies_do_not_shift_main_rows():
    main_board = build_month_board([_board_week(_main_week_assignments())], [])
    assignments = _main_week_assignments() + [
        _assignment(21, "3-2", "treasures", "reading", "Чтение Библии", hall=2),
        _assignment(22, "4-2", "ministry", "student", "Начинайте разговор", hall=2),
        _assignment(23, "5-2", "ministry", "student", "Речь", hall=2),
    ]
    board = build_month_board([_board_week(assignments)], [])

    labels = [row["label"] for row in board["rows"]]
    assert labels == [
        "Председатель",
        "Чтение Библии",
        "Служение · 1",
        "Служение · 2",
        "Зал 2 · Чтение Библии",
        "Зал 2 · Служение · 1",
        "Зал 2 · Служение · 2",
        "Изучение Библии",
        "Молитва (конец)",
    ]
    # Строки главного зала не сдвинулись
    main_labels = [row["label"] for row in main_board["rows"]]
    assert labels[:4] == main_labels[:4]
    assert labels[-2:] == main_labels[-2:]

    hall2_rows = [i for i, row in enumerate(board["rows"]) if row["section"] == "hall2"]
    assert [board["cells"][i][0]["assignment_id"] for i in hall2_rows] == [21, 22, 23]
    # Копии не попадают в строки главного зала
    assert board["cells"][1][0]["assignment_id"] == 2
    assert board["cells"][2][0]["assignment_id"] == 3
    assert board["cells"][3][0]["assignment_id"] == 4


# --- Экспорт (compact_layout) --------------------------------------------


def _layout_week_data():
    week = SimpleNamespace(
        start_date=date(2027, 2, 1),
        bible_reading="ИЕЗЕКИИЛЬ 19",
        songs="11,76,128",
        special_event=None,
        announcement=None,
    )
    base = {"assistant": None, "duration": 5, "participant": None, "hall": 1}
    return {
        "week": week,
        "settings": {
            "meeting_time": "19:00",
            "cong_name": "ДЕМО-СОБРАНИЕ",
            "module_announcement": "false",
        },
        "assignments": [
            {
                **base,
                "type": "chairman",
                "section": "fixed",
                "position": "chairman",
                "text": "Председатель",
                "participant": "Тарасюк Виталий",
            },
            {
                **base,
                "type": "prayer",
                "section": "fixed",
                "position": "prayer_open",
                "text": "Молитва",
                "participant": "Пахомов Виталий",
            },
            {
                **base,
                "type": "reading",
                "section": "treasures",
                "position": "3",
                "text": "3. Чтение Библии",
                "participant": "Оригинал Чтец",
                "duration": 4,
            },
            {
                **base,
                "type": "reading",
                "section": "treasures",
                "position": "3",
                "text": "3. Чтение Библии",
                "participant": "Копия Второго Зала",
                "hall": 2,
            },
            {
                **base,
                "type": "student",
                "section": "ministry",
                "position": "1",
                "text": "4. Начинайте разговор",
                "participant": "Оригинал Ученик",
            },
            {
                **base,
                "type": "student",
                "section": "ministry",
                "position": "1",
                "text": "4. Начинайте разговор",
                "participant": "Копия Второго Зала 2",
                "hall": 2,
            },
            {
                **base,
                "type": "prayer",
                "section": "fixed",
                "position": "prayer_close",
                "text": "Молитва",
                "participant": "Белых Дмитрий",
            },
        ],
    }


def test_compact_layout_export_skips_second_hall():
    layout = build_week_layout(_layout_week_data())
    texts = [row["text"] for row in layout["rows"]]
    persons = "\n".join(row["person"] for row in layout["rows"])

    assert texts.count("3. Чтение Библии") == 1
    assert texts.count("4. Начинайте разговор") == 1
    assert "Оригинал Чтец" in persons
    assert "Оригинал Ученик" in persons
    assert "Копия Второго Зала" not in persons


# --- Карточка участника ---------------------------------------------------


def _participant_facade(enabled, hall_preference="main"):
    facade = MagicMock()
    facade.is_second_hall_enabled.return_value = enabled
    facade.get_all_participants.return_value = [
        {"id": 1, "name": "Иванов Иван", "gender": "male"},
        {"id": 2, "name": "Петров Пётр", "gender": "male"},
    ]
    facade.get_participant.return_value = {
        "id": 1,
        "name": "Иванов Иван",
        "gender": "male",
        "service_type": "publisher",
        "family_group_id": None,
        "qualifications": [],
        "personal_gap": None,
        "is_minor": False,
        "unavailable_from": None,
        "unavailable_to": None,
        "hall_preference": hall_preference,
    }
    facade.participants.get_excluded_weeks.return_value = []
    facade.update_participant.return_value = True
    facade.add_participant.return_value = 5
    return facade


def test_participant_hall_hidden_and_not_saved_when_disabled(qapp, qtbot):
    facade = _participant_facade(False)
    dialog = ParticipantEditDialog(facade, participant_id=1)
    qtbot.addWidget(dialog)

    assert dialog.hall_label.isHidden()
    assert dialog.hall_combo.isHidden()
    # Скрытое поле не делает карточку «изменённой»
    assert not dialog.has_changes()

    dialog.save()

    facade.update_participant.assert_called_once()
    assert "hall_preference" not in facade.update_participant.call_args.kwargs


def test_participant_hall_saved_when_enabled(qapp, qtbot):
    facade = _participant_facade(True, hall_preference="both")
    dialog = ParticipantEditDialog(facade, participant_id=1)
    qtbot.addWidget(dialog)

    assert not dialog.hall_label.isHidden()
    assert not dialog.hall_combo.isHidden()
    assert dialog.hall_combo.currentData() == "both"
    assert not dialog.has_changes()

    dialog.hall_combo.setCurrentIndex(dialog.hall_combo.findData("aux"))
    assert dialog.has_changes()  # смена зала — такое же изменение, как остальные поля

    dialog.save()
    assert facade.update_participant.call_args.kwargs["hall_preference"] == "aux"


# --- Настройки ------------------------------------------------------------


def _settings_facade(enabled=False, counselor=""):
    facade = MagicMock()
    store = {
        "cong_name": "Тестовое Собрание",
        "meeting_day": "Четверг",
        "meeting_time": "18:30",
        "min_assignment_gap": "3",
        SETTING_KEY: "1" if enabled else "0",
        COUNSELOR_SETTING: counselor,
    }

    def get_setting(key, default=""):
        return store.get(key, default)

    def save_setting(key, value):
        store[key] = str(value)

    facade.get_setting.side_effect = get_setting
    facade.save_setting.side_effect = save_setting
    facade.registry.get_all.return_value = []
    facade.get_all_participants.return_value = [
        {"id": 1, "name": "Иванов Иван", "gender": "male", "service_type": "E"},
    ]
    facade.get_participant.return_value = {"id": 1, "name": "Иванов Иван"}
    return facade, store


def test_settings_counselor_hidden_when_disabled(qapp, qtbot):
    facade, _store = _settings_facade(enabled=False)
    view = SettingsView(facade)
    qtbot.addWidget(view)

    assert not view.second_hall_check.isChecked()
    assert view.aux_counselor_combo.isHidden()


def test_settings_toggle_enables_second_hall_and_saves_counselor(qapp, qtbot, monkeypatch):
    facade, store = _settings_facade(enabled=False)
    view = SettingsView(facade)
    qtbot.addWidget(view)

    view.second_hall_check.setChecked(True)
    assert not view.aux_counselor_combo.isHidden()
    index = view.aux_counselor_combo.findData("1")
    assert index >= 0
    view.aux_counselor_combo.setCurrentIndex(index)

    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda parent, title, text: QMessageBox.StandardButton.Ok,
    )
    view._save_settings()

    facade.set_second_hall_enabled.assert_called_once_with(True)
    assert store[COUNSELOR_SETTING] == "1"


def test_settings_loaded_enabled_shows_saved_counselor(qapp, qtbot):
    facade, _store = _settings_facade(enabled=True, counselor="1")
    view = SettingsView(facade)
    qtbot.addWidget(view)

    assert view.second_hall_check.isChecked()
    assert not view.aux_counselor_combo.isHidden()
    assert view.aux_counselor_combo.currentData() == "1"


# --- Кандидаты ------------------------------------------------------------


def _candidates_facade(enabled=True):
    facade = MagicMock()
    facade.is_second_hall_enabled.return_value = enabled
    facade.get_all_participants.return_value = [
        {
            "id": 1,
            "name": "Главный",
            "gender": "male",
            "qualifications": ["ministry_item"],
            "hall_preference": "main",
        },
        {
            "id": 2,
            "name": "Второй",
            "gender": "male",
            "qualifications": ["ministry_item"],
            "hall_preference": "aux",
        },
        {
            "id": 3,
            "name": "Оба",
            "gender": "male",
            "qualifications": ["ministry_item"],
            "hall_preference": "both",
        },
    ]
    base = {
        "week_id": 10,
        "section": "ministry",
        "section_position": "1",
        "assignment_type": "student",
        "assignment_text": "4. Начинайте разговор",
        "discussion_marker": None,
        "status": "empty",
        "participant_id": None,
        "assistant_id": None,
    }
    assignments = {
        100: {**base, "id": 100, "hall": 1},
        200: {**base, "id": 200, "hall": 2},
        300: {
            **base,
            "id": 300,
            "hall": 1,
            "section": "treasures",
            "section_position": "9",
            "assignment_type": "talk",
            "assignment_text": "9. Речь",
        },
    }
    facade.get_assignment.side_effect = assignments.get
    facade.get_assignment_config.return_value = SimpleNamespace(
        is_brothers_only=False, required_qualification=None
    )
    facade.get_candidate_stats.return_value = {}
    facade.get_pair_history.return_value = {}
    facade.get_week_data.return_value = {
        "week": {"id": 10, "start_date": "2027-03-01", "second_hall_active": enabled},
        "assignments": [],
    }
    return facade


def _candidate_names(facade, assignment_id):
    return [c["name"] for c in list_candidates(facade, assignment_id)]


def test_candidates_filtered_by_hall_only_for_student_items():
    facade = _candidates_facade(enabled=True)

    # Главный зал: main и both; aux — нет
    assert _candidate_names(facade, 100) == ["Главный", "Оба"]
    # Второй зал: aux и both; main — нет
    assert _candidate_names(facade, 200) == ["Второй", "Оба"]
    # Не учебный пункт — фильтр по залу не применяется
    assert _candidate_names(facade, 300) == ["Главный", "Второй", "Оба"]

    # Зал выключен (или не активен на этой неделе) — фильтра нет
    facade.get_week_data.return_value["week"]["second_hall_active"] = False
    assert _candidate_names(facade, 100) == ["Главный", "Второй", "Оба"]
    assert _candidate_names(facade, 200) == ["Главный", "Второй", "Оба"]


# --- Доска месяца: клетка копии и кандидаты ------------------------------


def test_month_board_copy_cell_uses_copy_id_and_filters_candidates(qapp, qtbot):
    assignments = [
        _assignment(10, "4", "ministry", "student", "Начинайте разговор"),
        _assignment(11, "4-2", "ministry", "student", "Начинайте разговор", hall=2),
    ]
    week = _board_week(assignments)
    facade = MagicMock()
    facade.is_second_hall_enabled.return_value = True
    facade.get_month_board.side_effect = lambda ids: build_month_board([week], [])
    assignment_by_id = {
        10: {
            "id": 10,
            "week_id": 1,
            "section": "ministry",
            "section_position": "1",
            "assignment_type": "student",
            "assignment_text": "Начинайте разговор",
            "discussion_marker": None,
            "status": "empty",
            "participant_id": None,
            "assistant_id": None,
            "hall": 1,
        },
        11: {
            "id": 11,
            "week_id": 1,
            "section": "ministry",
            "section_position": "1",
            "assignment_type": "student",
            "assignment_text": "Начинайте разговор",
            "discussion_marker": None,
            "status": "empty",
            "participant_id": None,
            "assistant_id": None,
            "hall": 2,
        },
    }
    facade.get_assignment.side_effect = assignment_by_id.get
    facade.get_assignment_config.return_value = SimpleNamespace(
        is_brothers_only=False, required_qualification=None
    )
    facade.get_all_participants.return_value = [
        {
            "id": 1,
            "name": "Главный",
            "gender": "male",
            "qualifications": ["ministry_item"],
            "hall_preference": "main",
        },
        {
            "id": 2,
            "name": "Второй",
            "gender": "male",
            "qualifications": ["ministry_item"],
            "hall_preference": "aux",
        },
        {
            "id": 3,
            "name": "Оба",
            "gender": "male",
            "qualifications": ["ministry_item"],
            "hall_preference": "both",
        },
    ]
    facade.get_candidate_stats.return_value = {}
    facade.get_pair_history.return_value = {}
    facade.get_week_data.return_value = {
        "week": {"id": 1, "start_date": "2027-03-01", "second_hall_active": True},
        "assignments": [],
    }

    view = MonthBoardView(facade)
    qtbot.addWidget(view)
    view.show_weeks([1])

    hall2_row = next(i for i, row in enumerate(view.board["rows"]) if row["section"] == "hall2")
    assert view.board["rows"][hall2_row]["label"] == "Зал 2 · Служение · 1"
    assert view._assignment_id_at(hall2_row, 0) == 11

    view._select_cell(hall2_row, 0)
    names = [
        view.candidates.item(i).data(Qt.ItemDataRole.UserRole + 1)
        for i in range(view.candidates.count())
    ]
    assert sorted(names) == ["Второй", "Оба"]


# --- Таблица недели -------------------------------------------------------


def _schedule_facade(enabled=True, second_hall_active=True, with_copies=True):
    facade = Mock()
    facade.is_second_hall_enabled.return_value = enabled
    facade.get_weeks_tree.return_value = {
        2027: {"Март": [{"id": 1, "title": "1–7 марта", "bible_reading": "Матфея 5–7"}]}
    }
    facade.get_setting.side_effect = lambda key, default=None: (
        "19:00" if key == "meeting_time" else default
    )
    facade.get_week_special_event.return_value = None
    facade.get_week_conflicts.return_value = set()
    facade.get_week_notification_statuses.return_value = {}
    facade.registry.get_enabled.return_value = []
    facade.events = Mock()
    facade.set_week_second_hall.return_value = True
    facade.errors = Mock()

    base = {
        "assignment_number": "",
        "section": "fixed",
        "section_position": "",
        "duration": 5,
        "participant_name": None,
        "participant_id": None,
        "assistant_name": None,
        "assistant_id": None,
        "status": "empty",
        "hall": 1,
    }
    assignments = [
        {
            **base,
            "id": 1,
            "assignment_number": "chairman",
            "assignment_text": "Председатель",
            "assignment_type": "role",
            "section_position": "chairman",
            "participant_name": "Иванов Иван",
            "participant_id": 1,
            "status": "assigned",
        },
        {
            **base,
            "id": 10,
            "assignment_number": "3",
            "assignment_text": "Чтение Библии",
            "assignment_type": "reading",
            "section": "treasures",
            "section_position": "3",
            "duration": 4,
            "participant_name": "Иванов Иван",
            "participant_id": 1,
            "status": "assigned",
        },
        {
            **base,
            "id": 11,
            "assignment_number": "4",
            "assignment_text": "4. Начинайте разговор",
            "assignment_type": "student",
            "section": "ministry",
            "section_position": "1",
            "participant_name": "Петров Пётр",
            "participant_id": 2,
            "status": "assigned",
        },
    ]
    if with_copies:
        assignments += [
            {
                **base,
                "id": 20,
                "assignment_number": "3-2",
                "assignment_text": "Чтение Библии",
                "assignment_type": "reading",
                "section": "treasures",
                "section_position": "3",
                "duration": 4,
                "participant_name": "Сидорова Анна",
                "participant_id": 3,
                "status": "assigned",
                "hall": 2,
            },
            {
                **base,
                "id": 21,
                "assignment_number": "4-2",
                "assignment_text": "4. Начинайте разговор",
                "assignment_type": "student",
                "section": "ministry",
                "section_position": "1",
                "hall": 2,
            },
        ]
    facade.get_week_data.return_value = {
        "week": {
            "id": 1,
            "week_title": "1–7 марта",
            "start_date": "2027-03-01",
            "bible_reading": "Матфея 5–7",
            "special_event": None,
            "second_hall": None,
            "second_hall_active": second_hall_active,
        },
        "assignments": assignments,
    }
    return facade


def test_schedule_view_disabled_has_no_hall2_button_or_rows(qapp, qtbot):
    facade = _schedule_facade(enabled=False, with_copies=False)
    view = ScheduleView(facade)
    qtbot.addWidget(view)

    assert view.btn_second_hall is None
    assert view.assignment_table.rowCount() == 3
    assert view.assignment_table._row_assignment_ids == [1, 10, 11]
    for row in range(view.assignment_table.rowCount()):
        assert view.assignment_table.item(row, 0).text() != "🏫 Зал 2"


def test_schedule_view_shows_hall2_rows_times_and_button(qapp, qtbot):
    facade = _schedule_facade(enabled=True, second_hall_active=True)
    view = ScheduleView(facade)
    qtbot.addWidget(view)

    table = view.assignment_table
    assert table.rowCount() == 5
    # Кнопка зала 2 есть и отмечена по активности недели
    assert view.btn_second_hall is not None
    assert view.btn_second_hall.text() == "🏫 Зал 2"
    assert view.btn_second_hall.isChecked()

    rows_by_id = {}
    for row in range(table.rowCount()):
        item = table.item(row, 0)
        rows_by_id[item.data(Qt.ItemDataRole.UserRole)] = row
    assert set(rows_by_id) == {1, 10, 11, 20, 21}

    # Строки зала 2 — в конце, с подписью «🏫 Зал 2» и номером оригинала
    for copy_id, original_id, number, text in (
        (20, 10, "3", "Чтение Библии"),
        (21, 11, "4", "Начинайте разговор"),
    ):
        copy_row = rows_by_id[copy_id]
        original_row = rows_by_id[original_id]
        assert table.item(copy_row, 0).text() == "🏫 Зал 2"
        assert table.item(copy_row, 1).text() == number
        assert table.item(copy_row, 2).text() == text
        assert table.item(copy_row, 3).text() == table.item(original_row, 3).text()

    # Перетаскиваются только строки главного зала
    assert table._draggable_row_count == 3
    assert table._row_assignment_ids == [1, 10, 11]

    # Счётчик учитывает и строки зала 2 (4 из 5: заполнены все, кроме 4-2)
    assert view.week_stats_label.text() == "Назначено 4 из 5"

    # Переключение кнопки сохраняет настройку недели и перестраивает неделю
    view.btn_second_hall.setChecked(False)
    facade.set_week_second_hall.assert_called_once_with(1, False)

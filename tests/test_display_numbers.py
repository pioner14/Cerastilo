"""Показанные номера пунктов: сквозная нумерация без изменения хранимых номеров."""

from datetime import date

from core.events import EventBus
from core.export.compact_layout import build_week_layout
from core.export.fetcher import DataFetcher
from core.models import Assignment, Setting, Week
from core.services import ScheduleService
from core.week_layout import display_numbers
from tests.test_logic_orm import InMemoryDatabaseManager


def _item(aid, number, section="living", position=None):
    return {
        "id": aid,
        "assignment_number": number,
        "section": section,
        "section_position": position,
    }


def test_display_numbers_skips_service_items_and_numbers_in_order():
    ordered = [
        _item(1, "chairman", "fixed", "chairman"),
        _item(2, "prayer_open", "fixed", "prayer_open"),
        _item(3, "1", "treasures", "1"),
        _item(4, "2", "treasures", "2"),
        _item(5, "3", "treasures", "3"),
        _item(6, "4", "ministry", "1"),
        _item(7, "5", "ministry", "2"),
        _item(8, "6", "ministry", "3"),
        _item(9, "7", "living", "7"),
        # Custom в «Жизни» хранит уникальный 9, но показывается перед ИБС
        _item(10, "9", "living", "custom_9"),
        _item(11, "8", "cbs", "cbs"),
        _item(12, "8_reader", "cbs", "cbs_reader"),
    ]

    numbers = display_numbers(ordered)

    assert numbers[10] == "8"
    assert numbers[11] == "9"
    assert 1 not in numbers
    assert 2 not in numbers
    assert 12 not in numbers
    assert numbers[3] == "1"


def _add_week_with_example(session, with_reader=True):
    week = Week(week_title="Неделя", start_date=date(2027, 3, 1), songs="1,2,3")
    session.add(week)
    session.flush()
    rows = [
        ("1", "treasures", "1", "reading", "Чтение Библии"),
        ("2", "treasures", "2", "talk", "Духовные жемчужины"),
        ("3", "treasures", "3", "talk", "Обсуждение"),
        ("4", "ministry", "1", "student", "Начинайте разговор"),
        ("5", "ministry", "2", "student", "Развивайте разговор"),
        ("6", "ministry", "3", "student", "Речь"),
        ("7", "living", "7", "student", "Пункт жизни"),
        ("8", "cbs", "8", "cbs", "Изучение Библии"),
    ]
    if with_reader:
        rows.append(("8_reader", "cbs", "8_reader", "cbs_reader", "Чтец ИБС"))
    for number, section, position, atype, text in rows:
        session.add(
            Assignment(
                week_id=week.id,
                assignment_number=number,
                assignment_text=text,
                assignment_type=atype,
                section=section,
                section_position=position,
            )
        )
    session.add(
        Assignment(
            week_id=week.id,
            assignment_number="chairman",
            assignment_text="Председатель",
            assignment_type="chairman",
            section="fixed",
            section_position="chairman",
        )
    )
    session.add(
        Assignment(
            week_id=week.id,
            assignment_number="prayer_open",
            assignment_text="Молитва",
            assignment_type="prayer",
            section="fixed",
            section_position="prayer_open",
        )
    )
    session.add(
        Assignment(
            week_id=week.id,
            assignment_number="prayer_close",
            assignment_text="Молитва",
            assignment_type="prayer",
            section="fixed",
            section_position="prayer_close",
        )
    )
    session.commit()
    return week.id


def test_add_manual_assignment_skips_cbs_number():
    db = InMemoryDatabaseManager()
    try:
        with db.get_session() as session:
            week_id = _add_week_with_example(session)
        service = ScheduleService(db, EventBus())
        event_bus = service.event_bus
        event_bus.emit = lambda *args, **kwargs: None

        assignment_id = service.add_manual_assignment(week_id, "Внеочередной пункт", "living", 5)

        assert assignment_id is not None
        with db.get_session() as session:
            created = session.get(Assignment, assignment_id)
            assert created.assignment_number == "9"
            assert created.section_position == "custom_9"
            # Существующие номера не пересчитаны
            existing = {
                a.assignment_number for a in session.query(Assignment).filter_by(week_id=week_id)
            }
            assert {"8", "8_reader"} <= existing
    finally:
        db.close()


def test_fetcher_and_compact_layout_number_custom_before_cbs():
    db = InMemoryDatabaseManager()
    try:
        with db.get_session() as session:
            session.add(Setting(key="module_announcement", value="false"))
            week_id = _add_week_with_example(session)
            # Внеочередной пункт в «Жизни» хранит 9, ИБС — 8
            session.add(
                Assignment(
                    week_id=week_id,
                    assignment_number="9",
                    assignment_text="Внеочередной пункт",
                    assignment_type="custom",
                    section="living",
                    section_position="custom_9",
                    duration=5,
                )
            )
            session.commit()
        with db.get_session() as session:
            week_data = DataFetcher().fetch_weeks(session, [week_id])[0]

        by_text = {a["text"]: a for a in week_data["assignments"]}
        assert "8. Внеочередной пункт" in by_text
        assert "9. Изучение Библии" in by_text
        assert by_text["8. Внеочередной пункт"]["assignment_number"] == "9"
        assert by_text["9. Изучение Библии"]["assignment_number"] == "8"
        assert all(not a["text"].startswith("8_reader") for a in week_data["assignments"])

        layout = build_week_layout(week_data)
        texts = [row["text"] for row in layout["rows"] if row["kind"] == "row"]
        assert "8. Внеочередной пункт" in texts
        assert "9. Изучение Библии" in texts
        assert texts.index("8. Внеочередной пункт") < texts.index("9. Изучение Библии")
    finally:
        db.close()

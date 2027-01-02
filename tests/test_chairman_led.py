"""Пункт «ведёт председатель»: участник не нужен, пункт не пустой."""

from datetime import date
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.chairman_talk import fill_chairman_led
from core.events import EventBus
from core.models import Assignment, Base, Participant, Week
from core.month_board import build_month_board
from core.services import ScheduleService


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def service(db_session):
    db = Mock()

    class Ctx:
        def __enter__(self):
            return db_session

        def __exit__(self, *args):
            pass

    db.get_session.return_value = Ctx()
    return ScheduleService(db, EventBus())


def test_set_chairman_led_clears_people_and_toggles_back(db_session, service):
    week = Week(week_title="Неделя", start_date=date(2027, 1, 4), month="Январь", year=2027)
    person = Participant(name="Иванов Иван", gender="male", service_type="ELDER")
    db_session.add_all([week, person])
    db_session.flush()
    item = Assignment(
        week_id=week.id,
        assignment_text="Местные потребности",
        assignment_number="7",
        section="living",
        section_position="1",
        participant_id=person.id,
        status="assigned",
    )
    db_session.add(item)
    db_session.commit()

    assert service.set_chairman_led(item.id, True)
    db_session.refresh(item)
    assert (item.status, item.participant_id) == ("chairman_led", None)

    assert service.set_chairman_led(item.id, False)
    db_session.refresh(item)
    assert item.status == "empty"


def test_fill_chairman_led_uses_week_chairman():
    items = [
        {"section_position": "chairman", "participant_name": "Петров Пётр", "status": "assigned"},
        {"section_position": "1", "participant_name": None, "status": "chairman_led"},
        {"section_position": "2", "participant_name": None, "status": "empty"},
    ]
    fill_chairman_led(items)
    assert items[1]["participant_name"] == "Петров Пётр"
    assert items[2]["participant_name"] is None


def test_fill_chairman_led_without_chairman():
    items = [{"section_position": "1", "participant_name": None, "status": "chairman_led"}]
    assert fill_chairman_led(items)[0]["participant_name"] == "Председатель"


def test_chairman_led_item_is_not_empty_on_board():
    week = {"id": 1, "start_date": date(2027, 1, 4), "week_title": "4–10 января"}
    assignments = fill_chairman_led(
        [
            {
                "id": 1,
                "section": "fixed",
                "section_position": "chairman",
                "assignment_number": "chairman",
                "assignment_type": "role",
                "participant_id": 5,
                "participant_name": "Петров Пётр",
                "status": "assigned",
            },
            {
                "id": 2,
                "section": "living",
                "section_position": "1",
                "assignment_number": "7",
                "assignment_type": "living",
                "assignment_text": "Местные потребности",
                "participant_id": None,
                "participant_name": None,
                "status": "chairman_led",
            },
        ]
    )
    board = build_month_board([{"week": week, "assignments": assignments}], [], [], {}, {}, {})
    living = [c for row in board["cells"] for c in row if c and c["assignment_id"] == 2]
    assert living and "empty" not in living[0]["flags"]
    assert board["summary"]["empty"] == 0

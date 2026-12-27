"""Второй учебный зал: копии учебных пунктов, распределение по залам, синхронизация."""

import sqlite3
import threading
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from core.database import DatabaseManager
from core.models import (
    Assignment,
    AssignmentConfig,
    AssignmentStatus,
    Participant,
    Setting,
    Week,
)
from core.second_hall import (
    SETTING_KEY,
    aux_number,
    is_enabled,
    sync_week,
    sync_weeks_from,
    week_active,
)
from tests.test_logic_orm import (  # noqa: F401 — фикстуры
    event_bus,
    p_service,
    s_service,
    test_db,
)

WARNING_NO_AUX = "Во втором зале нет участников — отметьте зал в карточках возвещателей"


def _enable(db, enabled=True):
    with db.get_session() as session:
        setting = session.get(Setting, SETTING_KEY)
        value = "1" if enabled else "0"
        if setting:
            setting.value = value
        else:
            session.add(Setting(key=SETTING_KEY, value=value))
        session.commit()


def _add_week(db, start=date(2027, 3, 1), **fields):
    with db.get_session() as session:
        week = Week(week_title="Неделя", start_date=start, **fields)
        session.add(week)
        session.commit()
        return week.id


def _add_assignment(
    db,
    week_id,
    number,
    text,
    assignment_type="student",
    section="ministry",
    position="1",
    **fields,
):
    with db.get_session() as session:
        assignment = Assignment(
            week_id=week_id,
            assignment_number=number,
            assignment_text=text,
            assignment_type=assignment_type,
            section=section,
            section_position=position,
            status=fields.pop("status", AssignmentStatus.EMPTY.value),
            **fields,
        )
        session.add(assignment)
        session.commit()
        return assignment.id


def _copy_rows(db, week_id):
    with db.get_session() as session:
        return (
            session.execute(
                select(Assignment)
                .where(Assignment.week_id == week_id, Assignment.hall == 2)
                .order_by(Assignment.id)
            )
            .scalars()
            .all()
        )


def test_aux_number():
    assert aux_number("3") == "3-2"
    assert aux_number("4-1") == "4-1-2"
    assert aux_number(None) is None
    assert aux_number("") is None


def test_disabled_sync_week_creates_nothing(test_db):
    week_id = _add_week(test_db)
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")
    _add_assignment(test_db, week_id, "4", "Начинайте разговор", "student", "ministry", "1")

    with test_db.get_session() as session:
        week = session.get(Week, week_id)
        assert not is_enabled(session)
        assert not week_active(session, week)
        assert sync_week(session, week) == 0
        session.commit()

    assert _copy_rows(test_db, week_id) == []


def test_copies_only_bible_reading_and_student_ministry(test_db):
    _enable(test_db)
    week_id = _add_week(test_db)
    _add_assignment(
        test_db,
        week_id,
        "3",
        "Чтение Библии",
        "reading",
        "treasures",
        "3",
        duration=4,
        sort_order=3,
    )
    _add_assignment(test_db, week_id, "2", "Духовные жемчужины", "treasures", "treasures", "2")
    _add_assignment(test_db, week_id, "1", "Вступительная речь", "treasures", "treasures", "1")
    _add_assignment(
        test_db,
        week_id,
        "4",
        "Начинайте разговор",
        "student",
        "ministry",
        "1",
        duration=3,
        sort_order=7,
    )
    _add_assignment(test_db, week_id, "5", "Что бы вы сказали?", "student", "ministry", "2")
    _add_assignment(
        test_db,
        week_id,
        "6",
        "Обсуждение",
        "student",
        "ministry",
        "3",
        discussion_marker="(10 мин.) Обсуждение",
    )
    _add_assignment(test_db, week_id, "7", "Речь", "teaching", "ministry", "4")
    _add_assignment(
        test_db,
        week_id,
        "8",
        "Речь ответственного за служение",
        "service_overseer_talk",
        "ministry",
        "4",
    )
    _add_assignment(test_db, week_id, "9", "Часть ХЖС", "talk", "living", "1")
    _add_assignment(test_db, week_id, "prayer_open", "Молитва", "role", "fixed", "prayer_open")
    _add_assignment(test_db, week_id, "chairman", "Председатель", "role", "fixed", "chairman")
    _add_assignment(
        test_db,
        week_id,
        "10",
        "Чтение (отключено)",
        "reading",
        "treasures",
        "3",
        status=AssignmentStatus.DISABLED.value,
    )

    with test_db.get_session() as session:
        week = session.get(Week, week_id)
        assert week_active(session, week)
        assert sync_week(session, week) == 3
        session.commit()

    copies = _copy_rows(test_db, week_id)
    # «Речь» в служении (teaching) — учебное задание брата, идёт во второй зал
    assert {c.assignment_number for c in copies} == {"3-2", "4-2", "7-2"}
    by_number = {c.assignment_number: c for c in copies}

    reading = by_number["3-2"]
    assert reading.assignment_text == "Чтение Библии"
    assert reading.assignment_type == "reading"
    assert reading.section == "treasures"
    assert reading.section_position == "3"
    assert reading.duration == 4
    assert reading.sort_order == 3
    assert reading.participant_id is None and reading.assistant_id is None
    assert reading.status == AssignmentStatus.EMPTY.value

    ministry = by_number["4-2"]
    assert ministry.assignment_text == "Начинайте разговор"
    assert ministry.assignment_type == "student"
    assert ministry.section == "ministry"
    assert ministry.section_position == "1"
    assert ministry.duration == 3
    assert ministry.sort_order == 7
    assert ministry.participant_id is None and ministry.assistant_id is None
    assert ministry.status == AssignmentStatus.EMPTY.value


def test_sync_week_updates_copy_and_deletes_orphan_empty(test_db):
    _enable(test_db)
    week_id = _add_week(test_db)
    reading_id = _add_assignment(
        test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3", duration=4
    )
    ministry_id = _add_assignment(
        test_db, week_id, "4", "Начинайте разговор", "student", "ministry", "1"
    )

    with test_db.get_session() as session:
        assert sync_week(session, session.get(Week, week_id)) == 2
        session.commit()

    with test_db.get_session() as session:
        reading = session.get(Assignment, reading_id)
        reading.assignment_text = "Деяния 1:1–8"
        reading.duration = 6
        reading.sort_order = 9
        ministry = session.get(Assignment, ministry_id)
        ministry.discussion_marker = "(10 мин.) Обсуждение"
        session.commit()

    with test_db.get_session() as session:
        assert sync_week(session, session.get(Week, week_id)) == 1
        session.commit()

    copies = _copy_rows(test_db, week_id)
    assert [c.assignment_number for c in copies] == ["3-2"]
    assert copies[0].assignment_text == "Деяния 1:1–8"
    assert copies[0].duration == 6
    assert copies[0].sort_order == 9

    # Заполненную копию без учебного оригинала не удаляем.
    with test_db.get_session() as session:
        p = Participant(name="Читал", gender="male", service_type="publisher")
        session.add(p)
        session.flush()
        copy = session.get(Assignment, copies[0].id)
        copy.participant_id = p.id
        copy.status = AssignmentStatus.ASSIGNED.value
        session.commit()

    with test_db.get_session() as session:
        assert sync_week(session, session.get(Week, week_id)) == 0
        session.commit()
    assert len(_copy_rows(test_db, week_id)) == 1


def test_inactive_week_removes_only_empty_copies(test_db):
    _enable(test_db)
    week_id = _add_week(test_db)
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")
    _add_assignment(test_db, week_id, "4", "Начинайте разговор", "student", "ministry", "1")

    with test_db.get_session() as session:
        assert sync_week(session, session.get(Week, week_id)) == 2
        p = Participant(name="Участник", gender="male", service_type="publisher")
        session.add(p)
        session.flush()
        kept = (
            session.query(Assignment)
            .filter_by(week_id=week_id, hall=2, assignment_number="3-2")
            .one()
        )
        kept.participant_id = p.id
        kept.status = AssignmentStatus.ASSIGNED.value
        session.commit()

    _enable(test_db, False)
    with test_db.get_session() as session:
        assert sync_week(session, session.get(Week, week_id)) == 1
        session.commit()

    copies = _copy_rows(test_db, week_id)
    assert [c.assignment_number for c in copies] == ["3-2"]
    assert copies[0].participant_id is not None


def test_circuit_overseer_and_manual_week_switches(test_db):
    _enable(test_db)
    visit_id = _add_week(test_db, special_event="circuit_overseer")
    _add_assignment(test_db, visit_id, "3", "Чтение Библии", "reading", "treasures", "3")

    with test_db.get_session() as session:
        week = session.get(Week, visit_id)
        assert not week_active(session, week)
        assert sync_week(session, week) == 0
        week.second_hall = True
        session.commit()
        assert week_active(session, week)
        assert sync_week(session, week) == 1
        session.commit()
    assert len(_copy_rows(test_db, visit_id)) == 1

    normal_id = _add_week(test_db, date(2027, 3, 8), second_hall=False)
    _add_assignment(test_db, normal_id, "3", "Чтение Библии", "reading", "treasures", "3")
    with test_db.get_session() as session:
        week = session.get(Week, normal_id)
        assert not week_active(session, week)
        assert sync_week(session, week) == 0
        session.commit()
    assert _copy_rows(test_db, normal_id) == []


def test_sync_weeks_from_date(test_db):
    _enable(test_db)
    early_id = _add_week(test_db, date(2027, 3, 1))
    late_id = _add_week(test_db, date(2027, 3, 15))
    for week_id in (early_id, late_id):
        _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")

    with test_db.get_session() as session:
        assert sync_weeks_from(session, date(2027, 3, 10)) == 1
        session.commit()

    assert _copy_rows(test_db, early_id) == []
    assert len(_copy_rows(test_db, late_id)) == 1


def test_service_toggle_second_hall(test_db, s_service):
    week_id = _add_week(test_db, date.today() + timedelta(days=7))
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")

    assert not s_service.is_second_hall_enabled()
    assert s_service.set_second_hall_enabled(True) is True
    assert s_service.is_second_hall_enabled()
    assert len(_copy_rows(test_db, week_id)) == 1

    assert s_service.set_week_second_hall(week_id, False) is True
    with test_db.get_session() as session:
        assert session.get(Week, week_id).second_hall is False
    assert _copy_rows(test_db, week_id) == []

    assert s_service.set_week_second_hall(week_id, None) is True
    with test_db.get_session() as session:
        assert session.get(Week, week_id).second_hall is None
    assert len(_copy_rows(test_db, week_id)) == 1

    assert s_service.set_second_hall_enabled(False) is True
    assert not s_service.is_second_hall_enabled()
    assert _copy_rows(test_db, week_id) == []


def _setup_reading_config(test_db):
    with test_db.get_session() as session:
        session.add_all(
            [
                AssignmentConfig(
                    section="treasures",
                    position="3",
                    assignment_name="Чтение Библии",
                    required_qualification="bible_reading",
                    is_brothers_only=True,
                    needs_assistant=False,
                ),
                AssignmentConfig(
                    section="ministry",
                    position="1",
                    assignment_name="Учебное задание",
                    required_qualification="ministry_item",
                    is_brothers_only=False,
                    needs_assistant=True,
                ),
                Setting(key="min_assignment_gap", value="0"),
                Setting(key="ms_assignment_gap", value="0"),
            ]
        )
        session.commit()


def test_auto_assign_disabled_ignores_hall_preference(test_db, p_service, s_service):
    _setup_reading_config(test_db)
    week_id = _add_week(test_db, date(2027, 3, 1))
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")
    pid = p_service.add_participant(
        "Брат из второго зала", "male", "publisher", ["bible_reading"], hall_preference="aux"
    )

    result = s_service.auto_assign_week(week_id)

    assert result["success"] is True
    assert result["count"] == 1
    with test_db.get_session() as session:
        assignment = session.query(Assignment).filter_by(week_id=week_id, hall=1).one()
        assert assignment.participant_id == pid
    assert _copy_rows(test_db, week_id) == []


def test_active_second_hall_distributes_by_preference(test_db, p_service, s_service):
    _setup_reading_config(test_db)
    _enable(test_db)
    week_id = _add_week(test_db, date(2027, 3, 1))
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")
    _add_assignment(test_db, week_id, "4", "Начинайте разговор", "student", "ministry", "1")

    quals = ["bible_reading", "ministry_item", "assistant"]
    preferences = {}
    for name, hall in [
        *[(f"Главный {i}", "main") for i in range(3)],
        *[(f"Второй {i}", "aux") for i in range(3)],
        *[(f"Общий {i}", "both") for i in range(2)],
    ]:
        pid = p_service.add_participant(name, "male", "publisher", quals, hall_preference=hall)
        preferences[pid] = hall

    result = s_service.auto_assign_week(week_id)

    assert result["success"] is True
    assert not result.get("warnings")
    with test_db.get_session() as session:
        rows = session.query(Assignment).filter_by(week_id=week_id).all()
        by_hall = {1: [], 2: []}
        for row in rows:
            if row.section in ("treasures", "ministry"):
                by_hall[row.hall].append(row)

        assert len(by_hall[1]) == 2 and len(by_hall[2]) == 2
        people = {1: set(), 2: set()}
        for hall, items in by_hall.items():
            for item in items:
                assert item.participant_id is not None
                people[hall].add(item.participant_id)
                if item.section == "ministry":
                    assert item.assistant_id is not None
                    people[hall].add(item.assistant_id)
        assert len(people[1]) == 3 and len(people[2]) == 3
        assert people[1].isdisjoint(people[2])
        for hall, allowed in ((1, ("main", "both")), (2, ("aux", "both"))):
            for pid in people[hall]:
                assert preferences[pid] in allowed


def test_auto_assign_warns_when_no_second_hall_candidates(test_db, p_service, s_service):
    _setup_reading_config(test_db)
    _enable(test_db)
    week_id = _add_week(test_db, date(2027, 3, 1))
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")
    main_id = p_service.add_participant(
        "Только главный", "male", "publisher", ["bible_reading"], hall_preference="main"
    )

    result = s_service.auto_assign_week(week_id)

    assert result["success"] is True
    assert result["count"] == 1
    assert result["warnings"] == [WARNING_NO_AUX]
    copies = _copy_rows(test_db, week_id)
    assert len(copies) == 1 and copies[0].participant_id is None
    with test_db.get_session() as session:
        original = session.query(Assignment).filter_by(week_id=week_id, hall=1).one()
        assert original.participant_id == main_id


def test_only_empty_keeps_people_in_their_hall(test_db, p_service, s_service):
    _setup_reading_config(test_db)
    _enable(test_db)
    week_id = _add_week(test_db, date(2027, 3, 1))
    _add_assignment(
        test_db,
        week_id,
        "3",
        "Чтение Библии",
        "reading",
        "treasures",
        "3",
        status=AssignmentStatus.ASSIGNED.value,
    )
    both_id = p_service.add_participant(
        "Общий", "male", "publisher", ["bible_reading"], hall_preference="both"
    )
    aux_id = p_service.add_participant(
        "Второй", "male", "publisher", ["bible_reading"], hall_preference="aux"
    )
    with test_db.get_session() as session:
        original = session.query(Assignment).filter_by(week_id=week_id, hall=1).one()
        original.participant_id = both_id
        session.commit()

    result = s_service.auto_assign_week(week_id, only_empty=True)

    assert result["success"] is True
    with test_db.get_session() as session:
        original = session.query(Assignment).filter_by(week_id=week_id, hall=1).one()
        copy = session.query(Assignment).filter_by(week_id=week_id, hall=2).one()
        assert original.participant_id == both_id
        assert copy.participant_id == aux_id


def test_sync_merges_hall_copies_and_preferences(tmp_path):
    pc = str(tmp_path / "pc.db")
    tablet = str(tmp_path / "tablet.db")
    earlier = datetime(2027, 1, 10, 12, 0)
    later = datetime(2027, 1, 20, 12, 0)

    db = DatabaseManager(pc)
    with db.get_session() as s:
        ivanov = Participant(
            name="Иванов",
            gender="male",
            service_type="publisher",
            hall_preference="main",
            updated_at=earlier,
        )
        s.add(ivanov)
        s.flush()
        week = Week(week_title="1–7 марта", start_date=date(2027, 3, 1))
        s.add(week)
        s.flush()
        s.add(
            Assignment(
                week_id=week.id,
                assignment_number="3",
                assignment_text="Чтение Библии",
                assignment_type="reading",
                section="treasures",
                section_position="3",
                participant_id=ivanov.id,
                status=AssignmentStatus.ASSIGNED.value,
                hall=1,
                updated_at=earlier,
            )
        )
        s.commit()
    db.close()

    db = DatabaseManager(tablet)
    with db.get_session() as s:
        ivanov = Participant(
            name="Иванов",
            gender="male",
            service_type="publisher",
            hall_preference="aux",
            updated_at=later,
        )
        s.add(ivanov)
        s.flush()
        week = Week(week_title="1–7 марта", start_date=date(2027, 3, 1), second_hall=True)
        s.add(week)
        s.flush()
        s.add(
            Assignment(
                week_id=week.id,
                assignment_number="3-2",
                assignment_text="Чтение Библии",
                assignment_type="reading",
                section="treasures",
                section_position="3",
                participant_id=ivanov.id,
                status=AssignmentStatus.ASSIGNED.value,
                hall=2,
                updated_at=later,
            )
        )
        s.commit()
    db.close()

    from core.sync_service import DatabaseMerger

    assert DatabaseMerger(pc, tablet).merge()

    db = DatabaseManager(pc)
    with db.get_session() as s:
        ivanov = s.query(Participant).filter_by(name="Иванов").one()
        assert ivanov.hall_preference == "aux"
        week = s.query(Week).one()
        assert week.second_hall is True
        rows = s.query(Assignment).order_by(Assignment.hall, Assignment.id).all()
        main_rows = [a for a in rows if a.hall == 1]
        aux_rows = [a for a in rows if a.hall == 2]
        assert len(main_rows) == 1
        assert main_rows[0].assignment_number == "3"
        assert main_rows[0].participant_id == ivanov.id
        assert main_rows[0].status == AssignmentStatus.ASSIGNED.value
        assert len(aux_rows) == 1
        assert aux_rows[0].assignment_number == "3-2"
        assert aux_rows[0].participant_id == ivanov.id
    db.close()


def test_sync_hall_fallback_does_not_overwrite_main_hall(tmp_path):
    pc = str(tmp_path / "pc.db")
    tablet = str(tmp_path / "tablet.db")
    earlier = datetime(2027, 1, 10, 12, 0)
    later = datetime(2027, 1, 20, 12, 0)

    db = DatabaseManager(pc)
    with db.get_session() as s:
        ivanov = Participant(
            name="Иванов", gender="male", service_type="publisher", updated_at=earlier
        )
        s.add(ivanov)
        s.flush()
        week = Week(week_title="1–7 марта", start_date=date(2027, 3, 1))
        s.add(week)
        s.flush()
        s.add(
            Assignment(
                week_id=week.id,
                assignment_number="3",
                assignment_text="Чтение Библии",
                assignment_type="reading",
                section="treasures",
                section_position="3",
                participant_id=ivanov.id,
                status=AssignmentStatus.ASSIGNED.value,
                hall=1,
                updated_at=earlier,
            )
        )
        s.commit()
    db.close()

    db = DatabaseManager(tablet)
    with db.get_session() as s:
        sidorov = Participant(
            name="Сидоров", gender="male", service_type="publisher", updated_at=later
        )
        s.add(sidorov)
        s.flush()
        week = Week(week_title="1–7 марта", start_date=date(2027, 3, 1))
        s.add(week)
        s.flush()
        # Копия без номера: fallback не должен затереть пункт главного зала
        s.add(
            Assignment(
                week_id=week.id,
                assignment_number=None,
                assignment_text="Чтение Библии",
                assignment_type="reading",
                section="treasures",
                section_position="3",
                participant_id=sidorov.id,
                status=AssignmentStatus.ASSIGNED.value,
                hall=2,
                updated_at=later,
            )
        )
        s.commit()
    db.close()

    from core.sync_service import DatabaseMerger

    assert DatabaseMerger(pc, tablet).merge()

    db = DatabaseManager(pc)
    with db.get_session() as s:
        main = s.query(Assignment).filter_by(hall=1).one()
        assert main.assignment_number == "3"
        assert s.get(Participant, main.participant_id).name == "Иванов"
        assert main.status == AssignmentStatus.ASSIGNED.value
        aux = s.query(Assignment).filter_by(hall=2).one()
        assert aux.assignment_number is None
        assert s.get(Participant, aux.participant_id).name == "Сидоров"
    db.close()


requires_psk = pytest.mark.skipif(
    not __import__("core.sync_service", fromlist=["psk_supported"]).psk_supported(),
    reason="Нет TLS-PSK",
)


@requires_psk
def test_old_client_gets_409_with_second_hall(tmp_path):
    import urllib.error
    import urllib.request

    from core.sync_service import SyncServer, _client_context, download_database

    db_path = tmp_path / "tablet.db"
    db = DatabaseManager(str(db_path))
    db.save_setting(SETTING_KEY, "1")
    db.close()

    code = "ABCDEFGHJKMN"
    server = SyncServer(str(db_path), code, port=0, host="127.0.0.1")
    server.bind()
    threading.Thread(target=server.start, daemon=True).start()
    address = f"127.0.0.1:{server.port}"
    try:
        # Новый клиент с заголовком версии получает базу
        data = download_database(address, code, timeout=5)
        assert data.startswith(b"SQLite format 3\x00")

        # Старый клиент без заголовка — 409 с понятным текстом
        request = urllib.request.Request(f"https://{address}/db")
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(request, timeout=5, context=_client_context(code))
        assert exc.value.code == 409
        assert (
            exc.value.read().decode("utf-8")
            == "Обновите Cerastilo на ПК: на планшете включён второй учебный зал."
        )
    finally:
        server.stop()


@requires_psk
def test_old_client_still_works_without_second_hall(tmp_path):
    import urllib.request

    from core.sync_service import SyncServer, _client_context

    db_path = tmp_path / "tablet.db"
    DatabaseManager(str(db_path)).close()
    code = "ABCDEFGHJKMN"
    server = SyncServer(str(db_path), code, port=0, host="127.0.0.1")
    server.bind()
    threading.Thread(target=server.start, daemon=True).start()
    try:
        request = urllib.request.Request(f"https://127.0.0.1:{server.port}/db")
        with urllib.request.urlopen(request, timeout=5, context=_client_context(code)) as response:
            assert response.status == 200
            assert response.read().startswith(b"SQLite format 3\x00")
    finally:
        server.stop()


def test_android_migration_second_hall_defaults(tmp_path):
    from core.android_migrations import apply_android_migrations

    path = str(tmp_path / "android.db")
    apply_android_migrations(path)
    con = sqlite3.connect(path)
    try:
        assert con.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            "021_second_hall"
        )
        participant_cols = {row[1]: row for row in con.execute("PRAGMA table_info(participants)")}
        assignment_cols = {row[1]: row for row in con.execute("PRAGMA table_info(assignments)")}
        week_cols = {row[1]: row for row in con.execute("PRAGMA table_info(weeks)")}
        assert participant_cols["hall_preference"][3] == 1
        assert participant_cols["hall_preference"][4] == "'main'"
        assert assignment_cols["hall"][3] == 1
        assert str(assignment_cols["hall"][4]).strip("'") == "1"
        assert week_cols["second_hall"][3] == 0
        assert week_cols["second_hall"][4] is None

        con.execute("INSERT INTO participants (name, gender) VALUES ('Брат', 'male')")
        con.execute("INSERT INTO weeks (week_title) VALUES ('Неделя')")
        con.execute("INSERT INTO assignments (week_id, assignment_text) VALUES (1, 'Чтение')")
        assert con.execute("SELECT hall_preference FROM participants").fetchone()[0] == "main"
        assert con.execute("SELECT hall FROM assignments").fetchone()[0] == 1
        assert con.execute("SELECT second_hall FROM weeks").fetchone()[0] is None
    finally:
        con.close()


def test_alembic_migration_second_hall_defaults(tmp_path):
    path = str(tmp_path / "desktop.db")
    DatabaseManager(path).close()
    con = sqlite3.connect(path)
    try:
        assert con.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            "021_second_hall"
        )
        participant_cols = {row[1]: row for row in con.execute("PRAGMA table_info(participants)")}
        assignment_cols = {row[1]: row for row in con.execute("PRAGMA table_info(assignments)")}
        week_cols = {row[1]: row for row in con.execute("PRAGMA table_info(weeks)")}
        assert participant_cols["hall_preference"][3] == 1
        assert participant_cols["hall_preference"][4] == "'main'"
        assert assignment_cols["hall"][3] == 1
        assert str(assignment_cols["hall"][4]).strip("'") == "1"
        assert week_cols["second_hall"][3] == 0

        con.execute("INSERT INTO participants (name, gender) VALUES ('Брат', 'male')")
        con.execute("INSERT INTO weeks (week_title) VALUES ('Неделя')")
        con.execute("INSERT INTO assignments (week_id, assignment_text) VALUES (1, 'Чтение')")
        assert con.execute("SELECT hall_preference FROM participants").fetchone()[0] == "main"
        assert con.execute("SELECT hall FROM assignments").fetchone()[0] == 1
        assert con.execute("SELECT second_hall FROM weeks").fetchone()[0] is None
    finally:
        con.close()


def test_workbook_import_syncs_second_hall(test_db):
    from core.workbook_import import save_weeks_to_db

    _enable(test_db)
    weeks_data = [
        {
            "week_title": "1–7 марта",
            "bible_reading": "Бытие 1:1–8",
            "month_num": 3,
            "start_day": 1,
            "songs": [23],
            "assignments": [
                {
                    "number": "3",
                    "text": "Чтение Библии",
                    "type": "reading",
                    "section": "treasures",
                    "section_position": "3",
                    "duration": 4,
                }
            ],
        }
    ]
    with test_db.get_session() as session:
        save_weeks_to_db(session, weeks_data, "mwb_U_202703.epub")
    with test_db.get_session() as session:
        week = session.query(Week).one()
        copies = session.query(Assignment).filter_by(week_id=week.id, hall=2).all()
        assert [c.assignment_number for c in copies] == ["3-2"]


def test_new_pc_refuses_old_tablet_when_hall_enabled(tmp_path, monkeypatch):
    """Старый планшет (без заголовка версии) не получает базу ПК с залами."""
    import contextlib
    import io

    import core.sync_service as sync

    pc = tmp_path / "pc.db"
    db = DatabaseManager(str(pc))
    db.save_setting(SETTING_KEY, "1")
    db.close()
    tablet_bytes = (tmp_path / "pc.db").read_bytes()

    class OldServerResponse(io.BytesIO):
        headers = {}  # старый планшет не отвечает заголовком протокола

    monkeypatch.setattr(
        sync,
        "_open_url",
        lambda *a, **k: contextlib.closing(OldServerResponse(tablet_bytes)),
    )
    with pytest.raises(sync.SyncClientError, match="старая версия"):
        sync._download_database("127.0.0.1:8765", None, 5, str(pc))

    # Без второго зала на ПК старый планшет по-прежнему годится
    plain = tmp_path / "plain.db"
    DatabaseManager(str(plain)).close()
    assert sync._download_database("127.0.0.1:8765", None, 5, str(plain)) == tablet_bytes


def test_aux_brother_still_gets_common_items(test_db, p_service, s_service):
    """Зал касается только учебных пунктов: брат «второго зала» получает молитву."""
    _setup_reading_config(test_db)
    _enable(test_db)
    week_id = _add_week(test_db, date(2027, 3, 1))
    _add_assignment(test_db, week_id, "prayer_open", "Молитва", "role", "fixed", "prayer_open")
    pid = p_service.add_participant(
        "Брат из второго зала", "male", "publisher", ["prayer"], hall_preference="aux"
    )

    s_service.auto_assign_week(week_id)

    with test_db.get_session() as session:
        prayer = session.query(Assignment).filter_by(week_id=week_id, section="fixed").one()
        assert prayer.participant_id == pid


def test_disable_removes_empty_copies_of_past_weeks(test_db, s_service):
    _enable(test_db)
    past = _add_week(test_db, date.today() - timedelta(days=30))
    _add_assignment(test_db, past, "3", "Чтение Библии", "reading", "treasures", "3")
    with test_db.get_session() as session:
        sync_week(session, session.get(Week, past))
        session.commit()
    assert len(_copy_rows(test_db, past)) == 1

    s_service.set_second_hall_enabled(False)

    assert _copy_rows(test_db, past) == []


def test_special_event_resyncs_copies(test_db):
    _enable(test_db)
    week_id = _add_week(test_db, date(2027, 3, 1))
    _add_assignment(test_db, week_id, "3", "Чтение Библии", "reading", "treasures", "3")
    test_db.set_week_special_event(week_id, None)
    assert len(_copy_rows(test_db, week_id)) == 1
    test_db.set_week_special_event(week_id, "circuit_overseer")
    assert _copy_rows(test_db, week_id) == []

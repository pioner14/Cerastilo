"""Второй учебный зал (шаг 3): бланки, письма, TXT и просмотр недели."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

from docx import Document
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.export.compact_layout import build_week_layout
from core.export.compact_v2_builder import CompactV2TableBuilder
from core.events import EventBus
from core.models import Assignment, Base, Participant, Week
from core.notification_service import _format_assignment
from core.schedule_preview import generate_week_html


def _assignment(**kw):
    base = {
        "id": 0,
        "assistant": None,
        "duration": 5,
        "participant": None,
        "hall": 1,
        "assignment_number": None,
    }
    base.update(kw)
    return base


def _week_data(with_copies: bool = False) -> dict:
    """Неделя в формате DataFetcher для compact_layout / DOCX / Qt-PDF."""
    week = SimpleNamespace(
        start_date=date(2027, 2, 1),
        bible_reading="ИЕЗЕКИИЛЬ 19, 20",
        songs="11,76,128",
        special_event=None,
        announcement=None,
    )
    assignments = [
        _assignment(
            id=1,
            assignment_number="chairman",
            type="chairman",
            section="fixed",
            position="chairman",
            text="Председатель",
            participant="Тарасюк Виталий",
        ),
        _assignment(
            id=2,
            assignment_number="prayer_open",
            type="prayer",
            section="fixed",
            position="prayer_open",
            text="Молитва",
            participant="Пахомов Виталий",
        ),
        _assignment(
            id=3,
            assignment_number="3",
            type="reading",
            section="treasures",
            position="3",
            text="3. Чтение Библии",
            raw_text="Чтение Библии",
            participant="Оригинал Чтец",
            duration=4,
        ),
        _assignment(
            id=4,
            assignment_number="4",
            type="student",
            section="ministry",
            position="1",
            text="4. Начинайте разговор",
            raw_text="Начинайте разговор",
            participant="Зорина Елена",
            assistant="Луценко Василиса",
            duration=3,
        ),
    ]
    if with_copies:
        assignments += [
            _assignment(
                id=5,
                assignment_number="3-2",
                type="reading",
                section="treasures",
                position="3",
                text="3-2. Чтение Библии",
                raw_text="Чтение Библии",
                participant="Копия Чтец",
                duration=4,
                hall=2,
            ),
            _assignment(
                id=6,
                assignment_number="4-2",
                type="student",
                section="ministry",
                position="1",
                text="4-2. Начинайте разговор",
                raw_text="Начинайте разговор",
                participant="Копия Ученик",
                assistant="Копия Напарник",
                duration=3,
                hall=2,
            ),
        ]
    return {
        "week": week,
        "settings": {
            "meeting_time": "19:00",
            "cong_name": "ДЕМО-СОБРАНИЕ",
            "module_announcement": "false",
        },
        "assignments": assignments,
    }


# --- compact_layout -------------------------------------------------------


def test_compact_layout_without_copies_keeps_old_rows_and_keys():
    layout = build_week_layout(_week_data(with_copies=False))

    assert not layout.get("second_hall")
    expected_keys = {"kind", "time", "text", "person", "section", "song"}
    assert all(set(row) == expected_keys for row in layout["rows"])
    assert all("person2" not in row for row in layout["rows"])
    assert any(
        r["text"] == "3. Чтение Библии" and r["person"] == "Оригинал Чтец" for r in layout["rows"]
    )
    assert not any(r["person"] == "Копия Чтец" for r in layout["rows"])


def test_compact_layout_with_copies_adds_person2_and_flag():
    layout = build_week_layout(_week_data(with_copies=True))

    assert layout["second_hall"] is True
    by_text = {row["text"]: row for row in layout["rows"] if row["kind"] == "row"}
    assert by_text["3. Чтение Библии"]["person2"] == "Копия Чтец"
    assert by_text["4. Начинайте разговор"]["person2"] == "Копия Ученик / Копия Напарник"
    assert "person2" not in by_text["Председатель"]
    # В главной колонке — только участники главного зала
    assert by_text["3. Чтение Библии"]["person"] == "Оригинал Чтец"
    assert by_text["4. Начинайте разговор"]["person"] == "Зорина Елена / Луценко Василиса"


# --- DOCX и Qt-PDF --------------------------------------------------------


def test_docx_builder_second_hall_extra_column():
    data = _week_data(with_copies=True)
    builder = CompactV2TableBuilder()
    builder.fit_columns([data])
    doc = Document()
    builder.build(doc, data)

    header, main = doc.tables
    assert len(main.columns) == 4
    texts = [[c.text for c in row.cells] for row in main.rows]
    assert ["Главный зал", "Доп. класс"] in [row[-2:] for row in texts]
    assert any(row[-1] == "Копия Чтец" for row in texts)
    assert any(row[-1] == "Копия Ученик / Копия Напарник" for row in texts)


def test_docx_builder_without_second_hall_keeps_three_columns():
    data = _week_data(with_copies=False)
    builder = CompactV2TableBuilder()
    builder.fit_columns([data])
    doc = Document()
    builder.build(doc, data)

    _, main = doc.tables
    assert len(main.columns) == 3
    assert all(len(row.cells) == 3 for row in main.rows)


def test_qt_pdf_renders_second_hall(qapp, tmp_path):
    from core.export.qt_pdf import render_compact_pdf, week_html

    data = _week_data(with_copies=True)
    layout = build_week_layout(data)
    html = week_html(layout)
    assert "Доп. класс" in html
    assert "Главный зал" in html
    assert "Копия Чтец" in html

    out = tmp_path / "second_hall.pdf"
    assert render_compact_pdf([data], str(out))
    assert out.exists() and out.stat().st_size > 0


# --- S-89 -----------------------------------------------------------------


def test_s89_copy_uses_aux1_classroom(tmp_path):
    from core.export_s89 import S89Exporter

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        main_p = Participant(name="Главный Ученик", gender="male", service_type="publisher")
        aux_p = Participant(name="Второй Ученик", gender="male", service_type="publisher")
        session.add_all([main_p, aux_p])
        session.flush()
        week = Week(week_title="1–7 марта", start_date=date(2027, 3, 1))
        session.add(week)
        session.flush()
        session.add_all(
            [
                Assignment(
                    week_id=week.id,
                    assignment_number="4",
                    assignment_text="Начинайте разговор",
                    assignment_type="student",
                    section="ministry",
                    section_position="1",
                    participant_id=main_p.id,
                    duration=3,
                    status="assigned",
                    hall=1,
                ),
                Assignment(
                    week_id=week.id,
                    assignment_number="4-2",
                    assignment_text="Начинайте разговор",
                    assignment_type="student",
                    section="ministry",
                    section_position="1",
                    participant_id=aux_p.id,
                    duration=3,
                    status="assigned",
                    hall=2,
                ),
            ]
        )
        session.commit()

        data = S89Exporter()._fetch_student_data(session, [week.id])
        # Номер на листке — из тетради («4»), зал — галочкой класса
        assert sorted((i["assignment_number"], i["classroom"]) for i in data) == [
            ("4", "aux1"),
            ("4", "main"),
        ]
    finally:
        session.close()
        engine.dispose()


# --- Письма ---------------------------------------------------------------


def test_assignment_text_marks_only_second_hall():
    main = _format_assignment("Начинайте разговор", 3, "participant", hall=1)
    legacy = _format_assignment("Начинайте разговор", 3, "participant")
    aux = _format_assignment("Начинайте разговор", 3, "participant", hall=2)

    assert main == legacy == "Начинайте разговор (3 мин.)"
    assert "дополнительный класс" in aux
    assert aux.startswith("Начинайте разговор (3 мин.)")

    aux_pair = _format_assignment(
        "Начинайте разговор",
        3,
        "participant",
        partner_name="Петрова Анна",
        partner_gender="female",
        hall=2,
    )
    assert "дополнительный класс" in aux_pair and "помощница: Петрова Анна" in aux_pair


# --- TXT и HTML-просмотр --------------------------------------------------


def _preview_data(with_copy: bool) -> dict:
    assignments = [
        {
            "id": 1,
            "assignment_number": "3",
            "assignment_text": "Чтение Библии",
            "assignment_type": "reading",
            "section": "treasures",
            "section_position": "3",
            "duration": 4,
            "participant_id": 1,
            "participant_name": "Оригинал Чтец",
            "status": "assigned",
            "hall": 1,
        }
    ]
    if with_copy:
        assignments.append(
            {
                "id": 2,
                "assignment_number": "3-2",
                "assignment_text": "Чтение Библии",
                "assignment_type": "reading",
                "section": "treasures",
                "section_position": "3",
                "duration": 4,
                "participant_id": 2,
                "participant_name": "Копия Чтец",
                "status": "assigned",
                "hall": 2,
            }
        )
    return {
        "week": {
            "id": 1,
            "week_title": "1–7 марта",
            "start_date": "2027-03-01",
            "bible_reading": "Исаия 1:1",
            "special_event": None,
        },
        "assignments": assignments,
    }


def test_html_preview_shows_aux_block_only_with_copies():
    from core.i18n import set_language

    try:
        set_language("ru")
        without = generate_week_html(_preview_data(False))
        with_copy = generate_week_html(_preview_data(True))
    finally:
        set_language("ru")

    assert "Дополнительный класс" not in without
    assert "Копия Чтец" not in without
    assert "Дополнительный класс" in with_copy
    assert "Копия Чтец" in with_copy


def test_txt_export_shows_aux_block_only_with_copies(tmp_path):
    from core.export_service import ExportService
    from core.i18n import set_language

    def export(with_copy: bool, name: str) -> str:
        data = _preview_data(with_copy)
        service = ExportService(
            MagicMock(),
            EventBus(),
            schedule_service=SimpleNamespace(get_week_data=lambda wid: data),
        )
        path = tmp_path / name
        assert service.export_to_txt([1], str(path))
        return path.read_text(encoding="utf-8")

    try:
        set_language("ru")
        without = export(False, "without.txt")
        with_copy = export(True, "with.txt")
    finally:
        set_language("ru")

    assert "Дополнительный класс" not in without
    assert "Копия Чтец" not in without
    assert "Дополнительный класс" in with_copy
    assert "Копия Чтец" in with_copy

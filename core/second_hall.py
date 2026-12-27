"""Второй учебный зал: копии учебных пунктов и настройка недели.

Настройка ``second_hall_enabled`` ("1"/"0") включает второй зал. На активной
неделе для каждого учебного пункта главного зала (чтение Библии и учебные
пункты служения) создаётся копия с ``hall=2`` и номером вида ``3-2``.
Участники копии подбираются авто-распределением по залам; выключение зала
удаляет только пустые копии, заполненные остаются.
"""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.assignment_rules import is_student_assignment, is_what_would_you_say, needs_slip
from core.models import Assignment, AssignmentStatus, Setting, Week

SETTING_KEY = "second_hall_enabled"
COUNSELOR_SETTING = "role_aux_counselor"


def is_enabled(session: Session) -> bool:
    """Включён ли второй учебный зал в настройках."""
    value = session.execute(select(Setting.value).where(Setting.key == SETTING_KEY)).scalar()
    return value is not None and str(value).strip() == "1"


def week_active_with(enabled: bool, week: Optional[Week]) -> bool:
    """Активен ли второй зал на неделе при уже прочитанной настройке."""
    if week is None or not enabled:
        return False
    if week.second_hall is not None:
        return bool(week.second_hall)
    return week.special_event != "circuit_overseer"


def week_active(session: Session, week: Optional[Week]) -> bool:
    """Активен ли второй зал на конкретной неделе.

    Неделя визита районного старейшины по умолчанию без второго зала;
    ``week.second_hall`` (True/False) перекрывает это правило.
    """
    return week_active_with(is_enabled(session), week)


def hall_of(assignment) -> int:
    """Зал пункта (1 — главный, 2 — второй); без значения — главный."""
    if isinstance(assignment, dict):
        value = assignment.get("hall")
    else:
        value = getattr(assignment, "hall", None)
    return 2 if value == 2 else 1


def split_halls(assignments) -> tuple:
    """Разделить пункты на (главный зал, второй зал: hall == 2)."""
    main = []
    aux = []
    for assignment in assignments:
        (aux if hall_of(assignment) == 2 else main).append(assignment)
    return main, aux


def original_number(number) -> str:
    """Номер оригинала для копии второго зала: ``3-2`` → ``3``, иначе как есть."""
    if number is None:
        return ""
    text = str(number)
    if text.endswith("-2"):
        return text[:-2]
    return text


def hall_allows(preference, hall: int) -> bool:
    """Может ли участник с предпочтением ``preference`` выступать в зале ``hall``."""
    pref = str(preference or "main").strip().lower() or "main"
    if pref not in ("main", "aux", "both"):
        pref = "main"
    if hall == 2:
        return pref in ("aux", "both")
    return pref in ("main", "both")


def aux_number(number: Optional[str]) -> Optional[str]:
    """Номер копии второго зала: ``3`` → ``3-2``; без номера — None."""
    if number is None:
        return None
    text = str(number)
    if not text.strip():
        return None
    return f"{text}-2"


def is_copyable(assignment: Assignment) -> bool:
    """Учебный пункт главного зала, для которого нужна копия во втором зале."""
    if assignment.status == AssignmentStatus.DISABLED.value:
        return False
    section = assignment.section or ""
    if section not in ("treasures", "ministry"):
        return False
    info = {
        "section": section,
        "assignment_type": assignment.assignment_type,
        "discussion_marker": assignment.discussion_marker,
        "assignment_text": assignment.assignment_text,
    }
    if not is_student_assignment(info) or not needs_slip(assignment):
        return False
    if is_what_would_you_say(assignment.assignment_text):
        return False
    return True


def sync_week(session: Session, week: Optional[Week]) -> int:
    """Привести копии второго зала недели в соответствие с главным залом.

    Возвращает число созданных и удалённых строк (изменённые не считаются).
    Commit делает вызывающий.
    """
    if week is None:
        return 0
    if week.id is None:
        session.flush()
    if week.id is None:
        return 0
    session.flush()

    # Настройку читаем тем же запросом, что и пункты недели (без лишнего SQL)
    setting_value = select(Setting.value).where(Setting.key == SETTING_KEY).scalar_subquery()
    rows = session.execute(
        select(Assignment, setting_value.label("second_hall_enabled")).where(
            Assignment.week_id == week.id
        )
    ).all()
    if not rows:
        return 0
    assignments = [row[0] for row in rows]
    enabled = rows[0].second_hall_enabled is not None and (
        str(rows[0].second_hall_enabled).strip() == "1"
    )
    originals = [a for a in assignments if (a.hall if a.hall is not None else 1) == 1]
    copies = [a for a in assignments if a.hall == 2]
    changed = 0

    if not week_active_with(enabled, week):
        for copy in copies:
            if copy.participant_id is None and copy.assistant_id is None:
                session.delete(copy)
                changed += 1
        if changed:
            session.flush()
        return changed

    used_ids = set()
    copies_by_number = {}
    for copy in copies:
        if copy.assignment_number:
            copies_by_number.setdefault(copy.assignment_number, copy)

    for orig in originals:
        if not is_copyable(orig):
            continue

        copy = None
        aux = aux_number(orig.assignment_number)
        if aux:
            candidate = copies_by_number.get(aux)
            if candidate is not None and candidate.id not in used_ids:
                copy = candidate
        if copy is None and not aux:
            key = (orig.section, orig.section_position, orig.assignment_text)
            for candidate in copies:
                if candidate.id in used_ids or candidate.assignment_number:
                    continue
                if (
                    candidate.section,
                    candidate.section_position,
                    candidate.assignment_text,
                ) == key:
                    copy = candidate
                    break

        if copy is not None:
            used_ids.add(copy.id)
            copy.assignment_text = orig.assignment_text
            copy.assignment_type = orig.assignment_type
            copy.section = orig.section
            copy.section_position = orig.section_position
            copy.duration = orig.duration
            copy.sort_order = orig.sort_order
            copy.discussion_marker = orig.discussion_marker
            continue

        new_copy = Assignment(
            week_id=week.id,
            assignment_number=aux,
            assignment_text=orig.assignment_text,
            assignment_type=orig.assignment_type,
            section=orig.section,
            section_position=orig.section_position,
            duration=orig.duration,
            sort_order=orig.sort_order,
            discussion_marker=orig.discussion_marker,
            participant_id=None,
            assistant_id=None,
            status=AssignmentStatus.EMPTY.value,
            hall=2,
        )
        session.add(new_copy)
        session.flush()
        used_ids.add(new_copy.id)
        changed += 1

    # Копии без действующего учебного оригинала: пустые удаляем.
    for copy in copies:
        if copy.id in used_ids:
            continue
        if copy.participant_id is None and copy.assistant_id is None:
            session.delete(copy)
            changed += 1

    if changed:
        session.flush()
    return changed


def sync_weeks_from(session: Session, start_date) -> int:
    """Синхронизировать копии второго зала у всех недель с start_date и позже."""
    weeks = (
        session.execute(select(Week).where(Week.start_date >= start_date).order_by(Week.start_date))
        .scalars()
        .all()
    )
    total = 0
    for week in weeks:
        total += sync_week(session, week)
    return total

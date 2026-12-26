"""
Ответы участников на email-уведомления: «Подтверждаю» / «Не смогу».

Без ботов и без сервера: в теме письма метка [NHJS-<участник>-<недели>],
кнопки в письме открывают ответ (mailto:) с той же меткой и словом OK или NO.
Приложение читает входящие по IMAP (NotificationService.fetch_replies) и
разбирает ответы здесь. Чистая логика — без Qt и без базы.
"""

import re
from typing import Iterable, List, NamedTuple, Optional, Tuple
from urllib.parse import quote

from core.i18n import _

CONFIRMED = "confirmed"
DECLINED = "declined"

TAG_PREFIX = "NHJS-"
_TAG_RE = re.compile(r"\[NHJS-(\d+)-([\d.]+)(?:-(OK|NO))?\]", re.IGNORECASE)

# Фразы обычного ответа без кнопки, в нормализованном виде.
_YES_WORDS = (
    "подтверждаю",
    "да",
    "ок",
    "ok",
    "okay",
    "хорошо",
    "ладно",
    "буду",
    "приду",
    "согласен",
    "согласна",
    "готов",
    "готова",
    "конечно",
    "постараюсь",
    "смогу",
    "договорились",
    "принято",
    "yes",
    "sure",
    "confirm",
    "i confirm",
    "i will be there",
    "i can make it",
    "count me in",
    "fine",
)
_NO_WORDS = (
    "не могу",
    "не получится",
    "нет",
    "отказываюсь",
    "к сожалению",
    "no",
    "can t",
    "cannot",
    "can not",
    "i decline",
    "decline",
    "unable",
    "won t",
)
_YES_PHRASES = (
    "нет проблем",
    "нет вопросов",
    "без проблем",
    "no problem",
    "no worries",
    "not a problem",
)
_YES_PATTERN = "|".join(_YES_WORDS)
_RESPONSE_RE = re.compile(
    rf"\b(?:(?P<phrase>{'|'.join(_YES_PHRASES)})"
    rf"|(?P<no>не (?:{_YES_PATTERN})|{'|'.join(_NO_WORDS)})"
    rf"|(?P<yes>{_YES_PATTERN}))\b"
)
_REPLY_BOUNDARY_RE = re.compile(
    r"^(?:>|--$|on\s+.+\s+wrote\s*:$|le\s+.+\s+a écrit\s*:$"
    r"|(?:.*\s+)?(?:написал(?:а|\(а\))?|пишет)\s*:$"
    r"|-+\s*(?:original message|исходное сообщение)\s*-+$"
    r"|отправлено с iphone\b|sent from my\b)",
    re.IGNORECASE,
)


class Reply(NamedTuple):
    participant_id: int
    week_ids: List[int]
    response: str  # CONFIRMED | DECLINED
    sender: str = ""  # адрес отправителя ответа (From), если известен


def normalize_email(address: str) -> str:
    """Адрес для сравнения. Gmail не различает точки в имени и часть после «+»:
    mr.alex@gmail.com и mralex+x@googlemail.com — один ящик."""
    address = (address or "").strip().lower()
    local, at, domain = address.rpartition("@")
    if at and domain in ("gmail.com", "googlemail.com"):
        return local.split("+", 1)[0].replace(".", "") + "@gmail.com"
    return address


def make_tag(participant_id: int, week_ids: Iterable[int]) -> str:
    """«[NHJS-93-63.64]» — метка письма участнику 93 о неделях 63 и 64."""
    weeks = ".".join(str(w) for w in sorted(set(week_ids)))
    return f"[{TAG_PREFIX}{participant_id}-{weeks}]"


def _kind_tag(tag: str, response: str) -> str:
    return tag[:-1] + ("-OK]" if response == CONFIRMED else "-NO]")


def mailto_url(sender_email: str, subject: str, tag: str, response: str) -> str:
    """Ссылка-кнопка: открывает ответное письмо с готовой темой и текстом."""
    word = _("Подтверждаю") if response == CONFIRMED else _("Не смогу")
    reply_subject = f"{word}: {subject} {_kind_tag(tag, response)}"
    return f"mailto:{sender_email}?subject={quote(reply_subject)}&body={quote(word)}"


def _own_lines(body: str) -> List[str]:
    lines = []
    for line in (body or "").splitlines():
        line = line.strip()
        if _REPLY_BOUNDARY_RE.match(line):
            break
        if line:
            lines.append(line)
            if len(lines) == 5:
                break
    return lines


def _line_responses(line: str) -> set[str]:
    normalized = line.lower().replace("ё", "е").replace("’", "'")
    normalized = " ".join(re.sub(r"[^\w]|_", " ", normalized).split())
    return {
        DECLINED if match.lastgroup == "no" else CONFIRMED
        for match in _RESPONSE_RE.finditer(normalized)
    }


def _response_from_text(subject: str, body: str) -> Optional[str]:
    lowered = (subject or "").lower()
    if lowered.startswith(
        ("не смогу", "i can't make it", "i can’t make it", "i cannot make it", "i decline")
    ):
        return DECLINED
    if lowered.startswith(("подтверждаю", "i confirm:", "i confirm ")):
        return CONFIRMED
    lines = _own_lines(body)
    if not lines:
        return None
    responses = _line_responses(lines[0])
    if len(responses) == 1:
        return next(iter(responses))
    for line in lines[1:]:
        responses.update(_line_responses(line))
    return next(iter(responses)) if len(responses) == 1 else None


def parse_reply(subject: str, body: str = "") -> Optional[Reply]:
    """Разобрать ответ. None — в теме нет метки или непонятно, да это или нет."""
    match = _TAG_RE.search(subject or "")
    if not match:
        return None
    pid, weeks, kind = match.groups()
    if kind:
        response = CONFIRMED if kind.upper() == "OK" else DECLINED
    else:
        response = _response_from_text(subject, body)
        if response is None:
            return None
    week_ids = [int(w) for w in weeks.split(".") if w]
    return Reply(int(pid), week_ids, response)


_REPLY_PREFIX_RE = re.compile(r"\s*(?:re|aw|fwd?|ответ|отв)\s*:", re.IGNORECASE)


def reply_tag(subject: str) -> Optional[Tuple[int, List[int]]]:
    """(участник, недели) из метки в теме или None."""
    match = _TAG_RE.search(subject or "")
    if not match:
        return None
    return int(match.group(1)), [int(w) for w in match.group(2).split(".") if w]


def is_own_notification(subject: str, sender: str, own_address: str) -> bool:
    """Само уведомление, а не ответ: письмо со своего адреса, метка без -OK/-NO
    и тема без «Re:». Такие лежат во «Входящих», когда уведомление ушло себе."""
    match = _TAG_RE.search(subject or "")
    if not match or match.group(3) or not own_address:
        return False
    if normalize_email(sender) != normalize_email(own_address):
        return False
    return not _REPLY_PREFIX_RE.match(subject or "")


def count_unclear(unclear_tags: Iterable[Tuple[int, List[int]]], replies: Iterable[Reply]) -> int:
    """Непонятные письма, на которые нет понятного ответа того же участника
    о тех же неделях («Спасибо, выздоравливай!» рядом с кнопкой «Подтверждаю»
    не считается)."""
    answered = [(r.participant_id, set(r.week_ids)) for r in replies]
    return sum(
        1
        for pid, weeks in unclear_tags
        if not any(pid == apid and set(weeks) <= aweeks for apid, aweeks in answered)
    )

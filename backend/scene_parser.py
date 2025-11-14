"""Парсинг сценария и нормализация заголовков сцен.

Этот модуль:
- режет сценарий на сцены (split_to_scenes)
- угадывает номер эпизода по имени файла (guess_episode_number)
- нормализует НАТ/ИНТ, время суток и локации
- предоставляет утилиты для scene_logic: detect_time_of_day, expand_int_ext,
  extract_location_from_text, extract_object_subobject, get_location_code, split_locations.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Регулярные выражения
# ---------------------------------------------------------------------------

# Отдельный номер сцены: "1-20.", "1-20", "1.20."
SCENE_NUMBER_RE = re.compile(
    r"^\s*(?P<ep>\d{1,3})\s*[-–\.]\s*(?P<num>\d{1,4})(?:\s*[A-ЯA-Z])?\s*\.?\s*$",
    re.IGNORECASE,
)

# Специальные сцены типа "МОНТАЖ", "ЗТМ" и т.п.
SPECIAL_SCENE_RE = re.compile(
    r"^(МОНТАЖ|ЗТМ|ПРОЛОГ|ЭПИЛОГ|СОН|FLASHBACK|MONTAGE)",
    re.IGNORECASE,
)

# Эпизод из имени файла
EPISODE_FROM_FILENAME_RE = re.compile(
    r"(?:серия|серии|эпизод|episode|ep)\s*(?P<ep>\d{1,2})",
    re.IGNORECASE,
)

# Заголовок вида: "ИНТ./НАТ. КВАРТИРА ФИЛА – НОЧЬ"
HEADER_RE = re.compile(
    r"""
    ^\s*
    (?P<int_ext>(?:ИНТ|НАТ|INT|EXT|ЭКСТ)
        (?:\s*(?:[/.]|/)\s*(?:ИНТ|НАТ|INT|EXT|ЭКСТ))*
    )
    (?:\s*[.\-–—:]\s*|\s+)
    (?P<location_and_time>.+?)
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Разделитель между локацией и временем суток внутри заголовка
SEPARATOR_RE = re.compile(r"\s*[–—\-:]\s*")

# ---------------------------------------------------------------------------
# Словари нормализации
# ---------------------------------------------------------------------------

INT_EXT_ALIASES: Dict[str, str] = {
    "INT": "ИНТ",
    "INT.": "ИНТ",
    "ИНТ": "ИНТ",
    "ИНТ.": "ИНТ",
    "НАТ": "НАТ",
    "НАТ.": "НАТ",
    "EXT": "НАТ",
    "EXT.": "НАТ",
    "EXTERIOR": "НАТ",
    "ЭКСТ": "НАТ",
    "ЭКСТ.": "НАТ",
}

# Упрощённый словарь для split_to_scenes
INT_EXT_NORM = {
    "ИНТ": "ИНТ",
    "ИНТ.": "ИНТ",
    "НАТ": "НАТ",
    "НАТ.": "НАТ",
    "INT": "ИНТ",
    "EXT": "НАТ",
}

TIME_OF_DAY_ALIASES: Dict[str, str] = {
    # Ночь
    "ночь": "Ночь",
    "ночью": "Ночь",
    "night": "Ночь",
    "полночь": "Ночь",
    "темно": "Ночь",
    "темень": "Ночь",
    "луна": "Ночь",
    "фонари": "Ночь",
    # Сумерки
    "сумрак": "Сумерки",
    "сумерки": "Сумерки",
    "предрассветные сумерки": "Сумерки",
    # Утро / рассвет
    "утро": "Утро",
    "утром": "Утро",
    "morning": "Утро",
    "рассвет": "Рассвет",
    "рассветает": "Рассвет",
    "светает": "Рассвет",
    # День
    "день": "День",
    "днем": "День",
    "днём": "День",
    "day": "День",
    "полдень": "День",
    # Погода / прочее
    "солнечно": "Солнечно",
    "ярко": "Солнечно",
    "пасмурно": "Пасмурно",
    "туман": "Туман",
    "туманно": "Туман",
    "ливень": "Дождь",
    "дождь": "Дождь",
    "дождливо": "Дождь",
    "снег": "Снег",
    "снежно": "Снег",
    "метель": "Снег",
    "вьюга": "Снег",
    # Общее
    "вечер": "Вечер",
    "вечером": "Вечер",
}

# Типовые коды локаций, чтобы считать "смены" в КПП
LOCATION_KEYWORDS: Dict[str, List[str]] = {
    "Д": ["дом", "квартира", "дача", "коттедж", "особняк", "комната", "спальня", "кухня"],
    "У": ["улица", "двор", "площадь", "проспект", "переулок", "набережная"],
    "О": ["офис", "бизнес-центр", "кабинет", "переговорная"],
    "Ш": ["школа", "университет", "институт", "аудитория", "класс"],
    "Т": ["поезд", "вагон", "метро", "автобус", "трамвай", "машина", "автомобиль", "гараж", "такси"],
    "Р": ["кафе", "ресторан", "бар", "столовая", "кофейня", "пиццерия"],
    "С": ["спортзал", "стадион", "площадка", "каток", "зал борьбы"],
    "М": ["больница", "клиника", "палата", "медпункт", "операционная"],
    "П": ["полицейский участок", "полиция", "отделение", "допросная"],
    "КП": ["клуб", "ночной клуб", "концерт", "сцена", "арена"],
}

KEYWORD_TO_LOCATION: Dict[str, str] = {
    keyword: code for code, keywords in LOCATION_KEYWORDS.items() for keyword in keywords
}

# ---------------------------------------------------------------------------
# dataclass для внутренних нужд парсера
# ---------------------------------------------------------------------------


@dataclass
class SceneHeader:
    ep: Optional[int]
    num: Optional[int]
    int_ext: str
    location: str
    time_of_day: str
    raw: str = ""


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------


def _normalize(value: Optional[str]) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _clean_header_candidate(line: str) -> str:
    """
    Удаляет ведущий № сцены типа "1-12." из строки, оставляя только часть
    "ИНТ. КВАРТИРА ФИЛА – НОЧЬ".
    """
    cleaned = re.sub(r"^\s*\d+[.)\s–—:\-]*", "", line.strip())
    cleaned = cleaned.replace("ИНТ./", "ИНТ/").replace("НАТ./", "НАТ/")
    cleaned = cleaned.replace("INT./", "INT/").replace("EXT./", "EXT/")
    return cleaned.strip()


def normalize_time_of_day(text: str) -> str:
    t = text.lower().strip()
    # сначала ищем более длинные ключи
    for key in sorted(TIME_OF_DAY_ALIASES.keys(), key=len, reverse=True):
        if key in t:
            return TIME_OF_DAY_ALIASES[key]
    # если ничего не нашли — возвращаем аккуратно обрезанный текст
    return text.strip()


def extract_object_subobject(location: str) -> Tuple[str, str]:
    """
    'СТРОЯЩИЙСЯ ДОМ (чердак)' -> ('СТРОЯЩИЙСЯ ДОМ', 'чердак')
    """
    if "(" in location and ")" in location:
        obj, sub = location.split("(", 1)
        sub = sub.replace(")", "").strip()
        return obj.strip(), sub.strip()
    return location.strip(), ""


# ---------------------------------------------------------------------------
# Утилиты, используемые из scene_logic
# ---------------------------------------------------------------------------


def detect_time_of_day(text: str, nat_int: Optional[str] = None) -> str:
    """
    Определение времени суток по тексту сцены (заголовок + тело).
    Если не удаётся — возвращает пустую строку.
    """
    if not text:
        return ""

    normalized = normalize_time_of_day(text)
    if normalized != text.strip():
        return normalized

    # fallback: пару эвристик
    low = text.lower()
    if "ноч" in low or "полноч" in low:
        return "Ночь"
    if any(k in low for k in ["рассвет", "светает"]):
        return "Рассвет"
    if "утро" in low or "утром" in low:
        return "Утро"
    if "вечер" in low or "вечером" in low:
        return "Вечер"
    if "день" in low or "днём" in low or "днем" in low:
        return "День"

    # Если совсем ничего не нашли — для ИНТ по умолчанию пусть будет "День"
    if nat_int and nat_int.upper().startswith("ИНТ"):
        return "День"

    return ""


def expand_int_ext(raw: str) -> List[str]:
    """
    'ИНТ/НАТ' -> ['ИНТ', 'НАТ']
    'INT./EXT.' -> ['ИНТ', 'НАТ']
    """
    if not raw:
        return []
    parts = re.split(r"[\/,&]|(?:\s+и\s+)", raw)
    result: List[str] = []
    for p in parts:
        token = p.strip().upper().replace(".", "")
        if not token:
            continue
        norm = INT_EXT_ALIASES.get(token, token)
        if norm and norm not in result:
            result.append(norm)
    return result


def split_locations(location_raw: str) -> List[str]:
    """
    Делит сложную локацию по разделителям.
    'КВАРТИРА ФИЛА / ПОДЪЕЗД' -> ['КВАРТИРА ФИЛА', 'ПОДЪЕЗД']
    """
    if not location_raw:
        return []
    # не трогаем содержимое в скобках, просто делим по символам / , ; и слову "и"
    parts = re.split(r"\s*[\/,;]\s+|\s+\bи\b\s+", location_raw, flags=re.IGNORECASE)
    cleaned = [_normalize(p) for p in parts if _normalize(p)]
    return cleaned or [location_raw.strip()]


def get_location_code(location_value: str) -> str:
    """
    Возвращает код локации ("Д", "У", "О" и т.п.) для логики смен.
    Если ничего не нашли — возвращаем саму локацию в верхнем регистре.
    """
    if not location_value:
        return ""
    low = location_value.lower()
    for keyword, code in KEYWORD_TO_LOCATION.items():
        if keyword in low:
            return code
    return _normalize(location_value).upper()


def extract_location_from_text(body_text: str) -> str:
    """
    Пытается угадать локацию из текста сцены, если её нет в заголовке.
    Использует ключевые слова из LOCATION_KEYWORDS.
    """
    if not body_text:
        return ""
    low = body_text.lower()
    best_keyword = None
    best_pos = None
    for keyword in KEYWORD_TO_LOCATION.keys():
        pos = low.find(keyword)
        if pos != -1 and (best_pos is None or pos < best_pos):
            best_pos = pos
            best_keyword = keyword
    if best_keyword:
        return best_keyword.upper()
    return ""


# ---------------------------------------------------------------------------
# Основная функция: разбиение текста сценария на сцены
# ---------------------------------------------------------------------------


def split_to_scenes(text: str) -> List[Tuple[Dict[str, str], List[str], Optional[int], Optional[int]]]:
    """
    Возвращает список сцен:
    [
        (
          { "int_ext": "НАТ", "loc": "СТРОЯЩИЙСЯ ДОМ", "sub": "чердак", "tod": "Ночь" },
          [строки тела],
          ep,
          num
        )
    ]
    """

    lines = [l.rstrip() for l in text.splitlines()]

    scenes: List[Tuple[Dict[str, str], List[str], Optional[int], Optional[int]]] = []

    current_ep: Optional[int] = None
    current_num: Optional[int] = None
    current_header: Optional[SceneHeader] = None
    current_body: List[str] = []

    def push_scene():
        nonlocal current_header, current_body
        if current_header:
            obj, sub = extract_object_subobject(current_header.location)
            scenes.append(
                (
                    {
                        "int_ext": current_header.int_ext,
                        "loc": obj,
                        "sub": sub,
                        "tod": current_header.time_of_day,
                    },
                    current_body.copy(),
                    current_header.ep,
                    current_header.num,
                )
            )

    for raw in lines:
        line = raw.strip()
        if not line:
            if current_header:
                current_body.append(raw)
            continue

        # 1) Номер сцены на отдельной строке: "3-1."
        m_num = SCENE_NUMBER_RE.match(line)
        if m_num:
            # Закрываем предыдущую сцену
            push_scene()

            current_ep = int(m_num.group("ep"))
            current_num = int(m_num.group("num"))
            current_header = None
            current_body = []
            continue

        # 2) Заголовок сцены. Часто номер и заголовок на одной строке:
        # "3-1.  ИНТ. КВАРТИРА ФИЛА – НОЧЬ"
        candidate = _clean_header_candidate(raw)
        m_hdr = HEADER_RE.match(candidate)
        if m_hdr:
            # Закрываем предыдущую сцену, если она была
            push_scene()

            int_ext_raw = m_hdr.group("int_ext").upper().replace(" ", "")
            int_ext_values = expand_int_ext(int_ext_raw)
            # Для заголовка берём первую компоненту, остальные пойдут через expand_int_ext в scene_logic
            int_ext = int_ext_values[0] if int_ext_values else INT_EXT_ALIASES.get(int_ext_raw, int_ext_raw)

            loc_and_time = m_hdr.group("location_and_time")
            parts = SEPARATOR_RE.split(loc_and_time, maxsplit=1)
            location_part = parts[0].strip()
            tod_part = parts[1].strip() if len(parts) > 1 else ""

            tod_norm = normalize_time_of_day(tod_part) if tod_part else ""

            # Если эпизод/номер не были явно заданы отдельной строкой,
            # пытаемся выдернуть их ещё раз из оригинала
            if current_ep is None or current_num is None:
                m_inline = SCENE_NUMBER_RE.match(line)
                if m_inline:
                    current_ep = int(m_inline.group("ep"))
                    current_num = int(m_inline.group("num"))

            header = SceneHeader(
                ep=current_ep,
                num=current_num,
                int_ext=int_ext,
                location=location_part,
                time_of_day=tod_norm,
                raw=raw,
            )
            current_header = header
            current_body = []
            continue

        # 3) Любая строка тела сцены
        if current_header:
            current_body.append(raw)

    # Финальная сцена
    push_scene()

    return scenes


# ---------------------------------------------------------------------------
# Определение эпизода из имени файла
# ---------------------------------------------------------------------------


def guess_episode_number(filename: str) -> int:
    m = EPISODE_FROM_FILENAME_RE.search(filename or "")
    if m:
        try:
            return int(m.group("ep"))
        except Exception:
            logger.debug("Не удалось распарсить номер эпизода из '%s'", filename)
    return 1


__all__ = [
    "split_to_scenes",
    "guess_episode_number",
    "detect_time_of_day",
    "expand_int_ext",
    "extract_location_from_text",
    "extract_object_subobject",
    "get_location_code",
    "split_locations",
]

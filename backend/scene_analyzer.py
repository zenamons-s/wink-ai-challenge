"""Анализ содержимого сцен: персонажи, реквизит, транспорт, массовка, трюки, спецэффекты."""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Set

logger = logging.getLogger(__name__)

# --- NLP и NER --------------------------------------------------------------

try:
    import spacy  # type: ignore

    _NLP = None

    def _load_ru():
        global _NLP
        if _NLP is None:
            try:
                _NLP = spacy.load("ru_core_news_sm")
                logger.info("spaCy модель ru_core_news_sm загружена")
            except Exception as exc:  # pragma: no cover - зависит от окружения
                logger.warning("Не удалось загрузить spaCy модель: %s", exc)
                _NLP = None
        return _NLP

except Exception:  # pragma: no cover - spaCy может отсутствовать
    _NLP = None

    def _load_ru():
        return None

    logger.warning("spaCy не установлен, используем эвристический анализ")

# --- Константы и словари ----------------------------------------------------

CHARACTER_ALIASES: Dict[str, str] = {
    "фил": "Фил",
    "филипп": "Фил",
    "чак": "Чак",
    "чарльз": "Чак",
    "вжик": "Вжик",
    "олеся": "Олеся",
    "олесь": "Олеся",
    "иван": "Иван",
    "анна": "Анна",
    "петр": "Петр",
    "петя": "Петр",
}

PROPS_WORDS = {
    "пистолет",
    "ружье",
    "автомат",
    "нож",
    "телефон",
    "смартфон",
    "планшет",
    "ключ",
    "ключи",
    "кольцо",
    "крестик",
    "цветы",
    "сумка",
    "портфель",
    "документ",
    "папка",
    "досье",
    "деньги",
    "пачка денег",
    "кошелек",
    "паспорт",
    "жетон",
    "стакан",
    "бутылка",
    "зажигалка",
    "фонарик",
    "граната",
    "бинокль",
    "радиостанция",
    "фото",
    "фотография",
    "камера",
    "пистолеты",
}

PROP_ACTION_VERBS = {
    "берет",
    "берёт",
    "держит",
    "кладет",
    "кладёт",
    "поднимает",
    "достает",
    "достаёт",
    "несет",
    "несёт",
    "передает",
    "передаёт",
    "направляет",
    "целится",
}
PROP_ACTION_PHRASES = {
    "в руках",
    "из кармана",
    "из сумки",
    "из ящика",
    "в карман",
    "на стол",
    "со стола",
}

VEHICLE_WORDS = {
    "машина",
    "авто",
    "автомобиль",
    "автобус",
    "поезд",
    "самолет",
    "вертолет",
    "такси",
    "катер",
    "лодка",
    "яхта",
    "микроавтобус",
    "мотоцикл",
    "байк",
    "скутер",
    "велосипед",
    "грузовик",
    "фургон",
    "джип",
    "трамвай",
    "метро",
    "лимузин",
    "кабриолет",
    "квадроцикл",
    "бмв",
    "bmw",
    "вольво",
    "volvo",
    "мерседес",
    "mercedes",
    "ауди",
    "audi",
    "форд",
    "ford",
}

CROWD_KEYWORDS = {
    "толпа",
    "люди",
    "публика",
    "охранники",
    "персонал",
    "зрители",
    "рабочие",
    "прохожие",
    "массовка",
    "группа",
    "компания",
    "собрание",
    "митинг",
    "демонстрация",
    "гости",
    "болельщики",
    "команда",
    "экипаж",
    "участники",
    "толпой",
    "много людей",
    "несколько человек",
}

MAKEUP_COSTUME_KEYWORDS = {
    "в куртке",
    "в форме",
    "в халате",
    "в платье",
    "лысый",
    "в крови",
    "грязный",
    "в костюме",
    "в пальто",
    "в шапке",
    "в очках",
    "с бородой",
    "с усами",
    "брит",
    "макияж",
    "грим",
    "переодет",
    "в маске",
    "в перчатках",
    "в сапогах",
    "в кроссовках",
    "в джинсах",
    "в рубашке",
    "в футболке",
    "в бронежилете",
    "в каске",
    "в форме полиции",
}

SET_KEYWORDS = {
    "декорация",
    "декорации",
    "интерьер",
    "оформление",
    "павильон",
    "реквизит",
    "мебель",
    "обстановка",
    "стилизован",
    "оформлен",
    "украшен",
    "построен",
    "сценография",
}

STUNTS_PYRO_KEYWORDS = {
    "драка",
    "стреляет",
    "стрельба",
    "взрыв",
    "горит",
    "пожар",
    "прыгает",
    "авария",
    "падение",
    "прыжок",
    "погоня",
    "трюк",
    "каскадер",
    "каскадеры",
    "пиротехника",
    "огонь",
    "дым",
    "столкновение",
    "удар",
    "перестрелка",
    "детонация",
    "крушение",
}

SPECIAL_EQUIPMENT_KEYWORDS = {
    "кран",
    "краны",
    "дрон",
    "дроны",
    "платформа",
    "подъемник",
    "стабилизатор",
    "операторский кран",
    "подъемная платформа",
    "квадрокоптер",
    "камера на кране",
    "steadicam",
    "стедикам",
    "кронштейн",
}

ADMINISTRATION_KEYWORDS = {
    "дпс",
    "разрешение",
    "сопровождение",
    "администрация",
    "согласование",
    "полиция",
    "охрана",
    "безопасность",
    "допуск",
    "лицензия",
    "патруль",
    "перекрытие дороги",
}

CG_VFX_KEYWORDS = {
    "cg",
    "vfx",
    "графика",
    "постобработка",
    "композитинг",
    "компьютерная графика",
    "спецэффекты",
    "визуальные эффекты",
    "3d",
    "анимация",
    "моушн дизайн",
    "композит",
    "задник",
    "digital",
    "виртуальный фон",
}

STOP_AS_CHARACTER = {
    "ЗТМ",
    "ИНТ",
    "НАТ",
    "ОСОБНЯК",
    "ДОМ",
    "АВТО",
    "ПАЛАТКА",
    "КАБИНЕТ",
    "УЛИЦА",
    "КВАРТИРА",
    "КОРИДОР",
    "МОСКВА",
    "РОССИЯ",
    "РФ",
    "США",
    "BMW",
    "VOLVO",
    "MERCEDES",
    "AUDI",
    "FORD",
}


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def normalize_character_name(name: str) -> str:
    key = name.lower().strip()
    if key in CHARACTER_ALIASES:
        return CHARACTER_ALIASES[key]
    return name.capitalize() if name else name


def extract_characters(text: str) -> List[str]:
    names: Set[str] = set()
    for token in re.findall(r"\b[А-ЯЁA-Z]{3,}\b", text):
        if token not in STOP_AS_CHARACTER:
            names.add(token)
    dialog_pattern = re.compile(r"^([А-ЯЁA-Z][А-ЯЁA-Zа-яёa-z]+)\s*[:(–—\-]", re.MULTILINE)
    for match in dialog_pattern.finditer(text):
        name = match.group(1)
        if len(name) >= 3:
            names.add(name.upper())
    nlp = _load_ru()
    if nlp:
        try:
            doc = nlp(text)
            for ent in doc.ents:
                if ent.label_ == "PER":
                    candidate = _normalize(ent.text)
                    if candidate and len(candidate) >= 3:
                        names.add(candidate)
        except Exception as exc:  # pragma: no cover - зависит от spaCy
            logger.debug("spaCy processing error: %s", exc)
    normalized = []
    for name in sorted(names):
        if name.upper() not in STOP_AS_CHARACTER:
            norm = normalize_character_name(name)
            if norm and norm not in normalized:
                normalized.append(norm)
    return normalized


def keywords_bucket(text: str, vocab: Set[str]) -> List[str]:
    low = text.lower()
    return [word for word in sorted(vocab) if word in low]


def extract_props(text: str) -> List[str]:
    found: Set[str] = set()
    for line in text.splitlines():
        low = line.lower()
        has_action = any(v in low for v in PROP_ACTION_VERBS) or any(
            phrase in low for phrase in PROP_ACTION_PHRASES
        )
        for item in PROPS_WORDS:
            if item in low and (has_action or item in {"пистолет", "оружие", "нож", "телефон"}):
                found.add(item)
    return sorted(found)


def extract_vehicles(text: str) -> List[str]:
    vehicles = keywords_bucket(text, VEHICLE_WORDS)
    brand_mapping = {
        "бмв": "BMW",
        "bmw": "BMW",
        "вольво": "Volvo",
        "volvo": "Volvo",
        "мерседес": "Mercedes",
        "mercedes": "Mercedes",
        "ауди": "Audi",
        "audi": "Audi",
        "форд": "Ford",
        "ford": "Ford",
    }
    normalized: List[str] = []
    for value in vehicles:
        key = value.lower()
        normalized.append(brand_mapping.get(key, value.capitalize()))
    deduped: List[str] = []
    seen: Set[str] = set()
    for item in normalized:
        upper = item.upper()
        if upper not in seen:
            seen.add(upper)
            deduped.append(item)
    return deduped


def detect_crowd(text: str) -> bool:
    low = text.lower()
    return any(keyword in low for keyword in CROWD_KEYWORDS)


def extract_makeup_costumes(text: str) -> List[str]:
    low = text.lower()
    return [keyword for keyword in MAKEUP_COSTUME_KEYWORDS if keyword in low]


def detect_set_decorations(text: str) -> bool:
    low = text.lower()
    return any(keyword in low for keyword in SET_KEYWORDS)


def detect_stunts_pyro(text: str) -> List[str]:
    low = text.lower()
    return [keyword for keyword in STUNTS_PYRO_KEYWORDS if keyword in low]


def extract_special_equipment(text: str) -> List[str]:
    low = text.lower()
    return [keyword for keyword in SPECIAL_EQUIPMENT_KEYWORDS if keyword in low]


def extract_administration(text: str) -> List[str]:
    low = text.lower()
    return [keyword for keyword in ADMINISTRATION_KEYWORDS if keyword in low]


def extract_cg_vfx(text: str) -> List[str]:
    low = text.lower()
    return [keyword for keyword in CG_VFX_KEYWORDS if keyword in low]


def create_summary(text: str, max_sentences: int = 2) -> str:
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    meaningful = [sentence.strip() for sentence in sentences if len(sentence.strip()) > 10]
    summary = " ".join(meaningful[:max_sentences])
    return _normalize(summary)


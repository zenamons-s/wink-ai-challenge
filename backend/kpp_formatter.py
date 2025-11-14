"""Форматирование и экспорт данных КПП, контроль качества и сбор метрик."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

QUALITY_FIELDS = {
    "Объект": 0.15,
    "Подобъект": 0.15,
    "Локация": 0.15,
    "Время суток": 0.15,
    "Описание и действие": 0.2,
    "Персонажи": 0.25,
}


def convert_to_reference_format(rows: List[Dict[str, object]], episode_num: int = 1) -> List[Dict[str, object]]:
    logger.info("Конвертация в reference формат")
    reference_rows = []
    for row in rows:
        notes_parts = []
        if row.get("Спец. оборудование"):
            notes_parts.append(f"Спец. оборудование: {row.get('Спец. оборудование')}")
        if row.get("Администрация"):
            notes_parts.append(f"Администрация: {row.get('Администрация')}")
        if row.get("CG / VFX"):
            notes_parts.append(f"CG/VFX: {row.get('CG / VFX')}")
        notes_str = " / ".join(notes_parts) if notes_parts else ""
        reference_rows.append(
            {
                "Серия": str(episode_num),
                "Сцена": row.get("Номер сцены", ""),
                "Режим": row.get("Смена", ""),
                "Инт / нат": row.get("НАТ/ИНТ", ""),
                "Объект": row.get("Объект", ""),
                "Подобъект": row.get("Подобъект", ""),
                "Синопсис": row.get("Описание и действие", ""),
                "Персонажи": row.get("Персонажи", ""),
                "Массовка / Групповка": row.get("Массовка", ""),
                "Грим / Костюм": row.get("Грим/Костюмы", ""),
                "Реквизит / Животное / Игровые фото": row.get("Реквизит", ""),
                "Игровой транспорт": row.get("Транспорт", ""),
                "Декорация": row.get("Декорации", ""),
                "Примечание / Спец. оборудование / Администрация / CG": notes_str,
                "Трюк / Пиротехник": row.get("Трюки/Пиротехника", ""),
            }
        )
    logger.info("Reference формат подготовлен (%s строк)", len(reference_rows))
    return reference_rows


def get_kpp_columns(mode: str = "default") -> List[str]:
    if mode == "reference":
        return [
            "Серия",
            "Сцена",
            "Режим",
            "Инт / нат",
            "Объект",
            "Подобъект",
            "Синопсис",
            "Персонажи",
            "Массовка / Групповка",
            "Грим / Костюм",
            "Реквизит / Животное / Игровые фото",
            "Игровой транспорт",
            "Декорация",
            "Примечание / Спец. оборудование / Администрация / CG",
            "Трюк / Пиротехник",
        ]
    return [
        "Смена",
        "Номер сцены",
        "НАТ/ИНТ",
        "Время суток",
        "Локация",
        "Объект",
        "Подобъект",
        "Описание и действие",
        "Персонажи",
        "Реквизит",
        "Транспорт",
        "Массовка",
        "Грим/Костюмы",
        "Декорации",
        "Трюки/Пиротехника",
        "Спец. оборудование",
        "Администрация",
        "CG / VFX",
    ]


def _calculate_fill_rate(rows: List[Dict[str, object]], field: str) -> float:
    if not rows:
        return 0.0
    filled = sum(1 for row in rows if row.get(field))
    return filled / len(rows)


def validate_data(rows: List[Dict[str, object]]) -> Tuple[bool, List[str], Dict[str, float]]:
    warnings: List[str] = []
    fill_rates: Dict[str, float] = {}
    if not rows:
        warnings.append("Нет данных для анализа. Загрузите сценарий.")
        return False, warnings, fill_rates

    for field in QUALITY_FIELDS.keys():
        fill_rates[field] = _calculate_fill_rate(rows, field)

    duplicates = set()
    scene_numbers: List[str] = []
    for row in rows:
        scene_id = row.get("Номер сцены", "")
        if scene_id:
            if scene_id in scene_numbers:
                duplicates.add(scene_id)
            scene_numbers.append(scene_id)
            if not re.match(r"^\d+-\d+$", str(scene_id)):
                warnings.append(f"Недопустимый формат номера сцены: {scene_id}")

    for field, threshold in QUALITY_FIELDS.items():
        fill_rate = fill_rates.get(field, 0.0)
        if fill_rate < 1 - threshold:
            warnings.append(
                f"Поле «{field}» заполнено лишь на {fill_rate * 100:.1f}% "
                f"(допустимый минимум {(1 - threshold) * 100:.0f}%)."
            )

    if duplicates:
        warnings.append(f"Обнаружены дублирующиеся номера сцен: {', '.join(sorted(duplicates))}")

    is_valid = not warnings
    if is_valid:
        logger.info("Валидация данных пройдена успешно")
    else:
        for warn in warnings:
            logger.warning("Контроль качества: %s", warn)
    return is_valid, warnings, fill_rates


def summarize_to_kpp_format(
    all_rows: List[Dict[str, object]], mode: str = "default", episode_num: int = 1
) -> Dict[str, object]:
    is_valid, warnings, fill_rates = validate_data(all_rows)
    if mode == "reference":
        rows_to_send = convert_to_reference_format(all_rows, episode_num)
        columns = get_kpp_columns("reference")
    else:
        rows_to_send = all_rows
        columns = get_kpp_columns("default")

    cleaned_rows: List[Dict[str, Any]] = []
    for row in rows_to_send:
        normalized_row: Dict[str, Any] = {}
        for key, value in row.items():
            if hasattr(value, "item"):  # numpy types
                value = value.item()
            if value is None:
                value = ""
            normalized_row[key] = value
        cleaned_rows.append(normalized_row)

    unique_locations = len({r.get("Локация") for r in cleaned_rows if r.get("Локация")})
    unique_shifts = len({r.get("Смена") for r in cleaned_rows if r.get("Смена")})

    stats = {
        "scene_count": len(cleaned_rows),
        "unique_locations": unique_locations,
        "unique_shifts": unique_shifts,
        "fill_rates": {field: round(rate, 4) for field, rate in fill_rates.items()},
    }

    logger.info(
        "Сводка: сцен=%s | уникальных локаций=%s | смен=%s",
        stats["scene_count"],
        stats["unique_locations"],
        stats["unique_shifts"],
    )

    return {
        "columns": columns,
        "rows": cleaned_rows,
        "validation": {
            "is_valid": is_valid,
            "warnings": warnings,
        },
        "metrics": stats,
    }


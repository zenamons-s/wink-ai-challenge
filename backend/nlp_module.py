"""Координация NLP-пайплайна: парсинг сцен, анализ и подготовка КПП."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from .kpp_formatter import get_kpp_columns, summarize_to_kpp_format
from .scene_logic import build_kpp_rows
from .scene_parser import guess_episode_number, split_to_scenes

logger = logging.getLogger(__name__)


def _ensure_text(data: Union[str, bytes]) -> str:
    if isinstance(data, str):
        return data
    return data.decode("utf-8", errors="ignore")


def analyze_script_text(
    text: str,
    filename: Optional[str] = None,
    mode: str = "default",
) -> List[Dict[str, Any]]:
    start_ts = time.perf_counter()
    script_text = (text or "").strip()
    if not script_text:
        logger.warning("Пустой текст сценария: %s", filename)
        return []

    episode = guess_episode_number(filename or "")
    scenes = split_to_scenes(script_text)
    if not scenes:
        logger.warning("Сцены не найдены в файле: %s", filename)
        return []

    rows = build_kpp_rows(scenes, episode_num=episode)
    elapsed = time.perf_counter() - start_ts
    logger.info(
        "Анализ %s завершен: сцен=%s, строк=%s, время=%.2fs",
        filename or "<memory>",
        len(scenes),
        len(rows),
        elapsed,
    )
    return rows


def merge_results(list_of_rows: Sequence[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    for rows in list_of_rows:
        merged.extend(rows)
    logger.info("Объединено строк КПП: %s", len(merged))
    return merged


def analyze_script_files(
    files_payload: Sequence[Tuple[str, Union[str, bytes]]],
    mode: str = "default",
) -> Dict[str, Any]:
    start_ts = time.perf_counter()
    logger.info("Запуск анализа файлов (%s шт.), режим=%s", len(files_payload), mode)

    per_file_rows: List[List[Dict[str, Any]]] = []
    for filename, raw in files_payload:
        text = _ensure_text(raw)
        per_file_rows.append(analyze_script_text(text, filename, mode=mode))

    merged_rows = merge_results(per_file_rows)
    episode_num = guess_episode_number(files_payload[0][0]) if files_payload else 1
    payload = summarize_to_kpp_format(merged_rows, mode=mode, episode_num=episode_num)

    elapsed = time.perf_counter() - start_ts
    logger.info(
        "Пайплайн завершен: строк=%s, время=%.2fs, предупреждений=%s",
        len(payload.get("rows", [])),
        elapsed,
        len(payload.get("validation", {}).get("warnings", [])),
    )
    return payload


__all__ = [
    "analyze_script_text",
    "analyze_script_files",
    "merge_results",
    "summarize_to_kpp_format",
    "get_kpp_columns",
]

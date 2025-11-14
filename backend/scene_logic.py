"""Логика заполнения строк КПП по распарсенным сценам."""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

from .scene_analyzer import (
    create_summary,
    detect_crowd,
    detect_set_decorations,
    detect_stunts_pyro,
    extract_administration,
    extract_cg_vfx,
    extract_characters,
    extract_makeup_costumes,
    extract_props,
    extract_special_equipment,
    extract_vehicles,
)
from .scene_parser import (
    detect_time_of_day,
    expand_int_ext,
    extract_location_from_text,
    extract_object_subobject,
    get_location_code,
    split_locations,
)

logger = logging.getLogger(__name__)


def _pair_int_ext_and_locations(int_ext_values: List[str], locations: List[str]) -> List[Tuple[str, str]]:
    if len(int_ext_values) == len(locations):
        return list(zip(int_ext_values, locations))
    pairs: List[Tuple[str, str]] = []
    for nat_int in int_ext_values:
        for loc in locations:
            pairs.append((nat_int, loc))
    return pairs


def build_kpp_rows(
    scenes: List[Tuple[Dict[str, str], List[str], Optional[int], Optional[int]]],
    episode_num: int,
) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []

    change_no = 1
    last_loc_code = ""
    last_int_ext = ""
    last_tod = ""

    for idx, (header, body, scene_ep, scene_num) in enumerate(scenes, start=1):
        int_ext_raw = header.get("int_ext", "") or ""
        tod_raw = header.get("tod", "") or ""
        location_raw = header.get("loc", "") or ""

        body_text = "\n".join(body)
        context_text = "\n".join(filter(None, [location_raw, tod_raw, body_text]))

        if not location_raw:
            location_raw = extract_location_from_text(body_text)

        int_ext_values = expand_int_ext(int_ext_raw)
        location_values = split_locations(location_raw)

        pairs = _pair_int_ext_and_locations(int_ext_values, location_values)
        if not pairs:
            pairs = [("", location_raw)]

        for nat_int, location_value in pairs:
            tod_eff = tod_raw or detect_time_of_day(context_text, nat_int)
            object_name, subobject_name = extract_object_subobject(location_value)
            location_code = get_location_code(location_value)

            if scene_ep and scene_num:
                scene_number = f"{scene_ep}-{scene_num}"
            else:
                scene_number = f"{episode_num}-{idx}"

            # Логика смен
            should_new_shift = False
            if rows and len(rows) % 5 == 0:
                should_new_shift = True
            if location_code and last_loc_code and location_code != last_loc_code:
                should_new_shift = True
            if nat_int and last_int_ext and nat_int != last_int_ext:
                should_new_shift = True
            if tod_eff and last_tod and tod_eff != last_tod:
                should_new_shift = True
            if should_new_shift:
                change_no += 1

            last_loc_code = location_code or last_loc_code
            last_int_ext = nat_int or last_int_ext
            last_tod = tod_eff or last_tod

            description = create_summary(body_text, max_sentences=2)
            if not description and body:
                description = body[0].strip()

            analysis_text = "\n".join([location_value, body_text])
            characters = ", ".join(extract_characters(analysis_text))
            props = ", ".join(extract_props(analysis_text))
            vehicles = ", ".join(extract_vehicles(analysis_text))
            crowd = "Да" if detect_crowd(analysis_text) else ""
            makeup = ", ".join(extract_makeup_costumes(analysis_text))
            decorations = "Да" if detect_set_decorations(analysis_text) else ""
            stunts = ", ".join(detect_stunts_pyro(analysis_text))
            special_equipment = ", ".join(extract_special_equipment(analysis_text))
            administration = ", ".join(extract_administration(analysis_text))
            cg = ", ".join(extract_cg_vfx(analysis_text))

            if not tod_eff:
                tod_eff = "День" if nat_int == "ИНТ" else ("Ночь" if nat_int == "НАТ" else "День")

            row = {
                "Смена": int(change_no),
                "Номер сцены": scene_number,
                "НАТ/ИНТ": nat_int,
                "Время суток": tod_eff,
                "Локация": location_code or "",
                "Объект": object_name or "",
                "Подобъект": subobject_name or "",
                "Описание и действие": description or "",
                "Персонажи": characters or "",
                "Реквизит": props or "",
                "Транспорт": vehicles or "",
                "Массовка": crowd,
                "Грим/Костюмы": makeup or "",
                "Декорации": decorations,
                "Трюки/Пиротехника": stunts or "",
                "Спец. оборудование": special_equipment or "",
                "Администрация": administration or "",
                "CG / VFX": cg or "",
            }

            logger.info(
                "[SCENE] %s | %s | %s | локация='%s' (код=%s) | tod=%s",
                scene_number,
                nat_int,
                object_name,
                location_value,
                location_code,
                tod_eff,
            )
            rows.append(row)

    logger.info("Сформировано строк КПП: %s", len(rows))
    return rows

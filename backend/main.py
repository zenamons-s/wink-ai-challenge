# -*- coding: utf-8 -*-
"""
FastAPI backend:
- /health
- /analyze (multipart/form-data, files=[])
Возвращает:
{ "columns": [...], "rows": [ { ... }, ... ] }
"""
import logging
from typing import List, Dict, Any
from fastapi import FastAPI, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .file_reader import read_file
from .nlp_module import analyze_script_text, summarize_to_kpp_format

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wink AI Backend", version="1.0.0")

# CORS для фронта Streamlit
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeResponse(BaseModel):
    columns: List[str]
    rows: List[Dict[str, Any]]


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze/", response_model=AnalyzeResponse)
async def analyze(
    files: List[UploadFile] = File(None, description="Сценарии DOCX/TXT/PDF"),
    mode: str = Query("default", enum=["default", "reference"])
) -> AnalyzeResponse:
    """
    Принимает несколько файлов сценария и возвращает агрегированную таблицу КПП.
    
    Args:
        files: Список загруженных файлов сценариев
        mode: Режим форматирования ("default" - универсальный, "reference" - студийный формат)
    """
    logger.info(f"[INFO] Получен запрос на анализ {len(files) if files else 0} файлов, режим: {mode}")
    all_rows: List[Dict[str, Any]] = []
    
    # Определяем номер эпизода из первого файла
    episode_num = 1
    if files:
        from .scene_parser import guess_episode_number
        episode_num = guess_episode_number(files[0].filename)

    for f in files:
        logger.info(f"[INFO] Обработка файла: {f.filename}")
        raw = await f.read()
        text = read_file(f.filename, raw)
        logger.info(f"[INFO] Прочитано символов из {f.filename}: {len(text)}")
        rows = analyze_script_text(text, f.filename, mode=mode)
        logger.info(f"[INFO] Извлечено строк из {f.filename}: {len(rows)}")
        all_rows.extend(rows)

    # Сортировка по эпизоду и локальному номеру (если удастся распарсить)
    def _scene_key(r: Dict[str, Any]):
        sn = str(r.get("Номер сцены", "1-1"))
        ep, num = 1, 1
        if "-" in sn:
            left, right = sn.split("-", 1)
            try:
                ep = int(left)
            except Exception:
                ep = 1
            try:
                num = int(right)
            except Exception:
                num = 1
        return (ep, num)

    all_rows.sort(key=_scene_key)
    logger.info(f"[INFO] Всего строк после объединения: {len(all_rows)}")

    payload = summarize_to_kpp_format(all_rows, mode=mode, episode_num=episode_num)
    logger.info(f"[INFO] Формирование ответа с {len(payload.get('columns', []))} колонками")
    
    # Убираем validation из ответа для совместимости с Pydantic
    response_data = {
        "columns": payload.get("columns", []),
        "rows": payload.get("rows", [])
    }
    
    return AnalyzeResponse(**response_data)

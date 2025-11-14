# WINK — Сервис автоматической генерации препродакшн-таблиц по сценарию

WINK — это профессиональный инструмент для автоматического анализа сценариев и построения полной препродакшн-таблицы (КПП).
Система разработана для форматов российских сериалов и кино, поддерживает реальные рабочие сценарии в формате `.docx`, определяет сцены, типы локаций, время суток, INT/EXT (ИНТ/НАТ), а также извлекает ключевые элементы для подготовки съёмочного процесса.

## Возможности

- Автоматическое распознавание заголовков сцен.
- Поддержка индустриального формата:  
  `3-1.    НАТ. СТРОЯЩИЙСЯ ДОМ (чердак) – НОЧЬ`.
- Анализ сценариев `.docx`.
- Определение:
  - типа сцены (ИНТ/НАТ),
  - времени суток,
  - локации, объекта, подобъекта,
  - номера серии и сцены.
- Построение таблицы КПП.
- Веб-интерфейс (Streamlit).
- REST API (FastAPI).
- Полная контейнеризация (Docker).
- Работа на Windows / macOS / Linux без настройки Python.

## Архитектура проекта

```
root/
 ├── backend/
 │    ├── main.py
 │    ├── scene_parser.py
 │    ├── scene_logic.py
 │    ├── nlp_module.py
 │    └── file_reader.py
 ├── frontend/
 │    └── streamlit_app.py
 ├── run.sh
 ├── docker-compose.yml
 ├── Dockerfile
 └── README.md
```

## Требования

- Docker Desktop  
- Git  
- bash (встроен в macOS и Linux; в Windows используется Git Bash или WSL)

Python не требуется — проект работает полностью внутри контейнеров.

## Установка

Клонирование репозитория:

```bash
git clone https://github.com/<your-repo>/wink.git
cd wink
```

## Запуск

```bash
./run.sh start
```

Для Windows PowerShell:

```bash
bash ./run.sh start
```

## Интерфейсы

Frontend (Streamlit):
http://localhost:8501

Backend API (FastAPI Swagger UI):
http://localhost:8000/docs

Health check:
http://localhost:8000/health

## Пересборка

```bash
./run.sh rebuild
./run.sh start
```

## Полная очистка

```bash
./run.sh clean
./run.sh start
```

## Поддерживаемые сценарии

```
3-1.    НАТ. СТРОЯЩИЙСЯ ДОМ – НОЧЬ
2-2.    ИНТ. КАФЕ (подвал) – УТРО
НАТ. УЛИЦА – ДЕНЬ
```

## API Backend

### POST /analyze
Загрузка `.docx` файла и получение структурированных данных КПП.

### GET /docs
Swagger-документация.

### GET /health
Статус сервиса.



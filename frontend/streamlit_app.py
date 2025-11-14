import os
import io
import time

import pandas as pd
import requests
import streamlit as st


# -------------------------
# БАЗОВЫЕ НАСТРОЙКИ
# -------------------------
st.set_page_config(
    page_title="КПП Анализатор сценариев",
    page_icon="🎬",
    layout="wide"
)

BACKEND_URL = os.getenv("BACKEND_URL", "http://wink-backend:8000")


# -------------------------
# CSS (custom.css)
# -------------------------
def load_local_css():
    css_path = os.path.join(os.path.dirname(__file__), "custom.css")
    if os.path.exists(css_path):
        try:
            with open(css_path, "r", encoding="utf-8") as f:
                css = f.read()
            st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
        except Exception as e:
            st.sidebar.warning(f"Не удалось прочитать custom.css: {e}")
    else:
        st.sidebar.info("Файл custom.css не найден. Используется стандартная тема.")


load_local_css()


# -------------------------
# ИНИЦИАЛИЗАЦИЯ СОСТОЯНИЯ
# -------------------------
if "kpp_df" not in st.session_state:
    st.session_state["kpp_df"] = None
if "kpp_columns" not in st.session_state:
    st.session_state["kpp_columns"] = []
if "last_request_seconds" not in st.session_state:
    st.session_state["last_request_seconds"] = None
if "last_files" not in st.session_state:
    st.session_state["last_files"] = []


# -------------------------
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# -------------------------
def check_backend() -> bool:
    """Проверка, жив ли бэкенд."""
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=3)
        return resp.status_code == 200
    except Exception:
        return False


def call_backend_analyze(files, mode: str = "full"):
    """
    Вызывает /analyze/ на бэкенде.
    Ожидаемый ответ:
    {
        "columns": [...],
        "rows": [ {...}, {...} ]
    }
    """
    to_send = []
    for f in files:
        to_send.append(
            (
                "files",
                (f.name, f.read(), f.type or "application/octet-stream")
            )
        )

    response = requests.post(
        f"{BACKEND_URL}/analyze/",
        files=to_send,
        params={"mode": mode},
        timeout=600,
    )
    response.raise_for_status()
    return response.json()


def export_to_excel(df: pd.DataFrame) -> bytes:
    """Экспорт таблицы КПП в Excel с простым оформлением."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "КПП"

    # Заголовок
    for col_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=str(col_name))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F81BD")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Данные
    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    # Автоширина
    for col_idx, col_name in enumerate(df.columns, start=1):
        column_letter = get_column_letter(col_idx)
        values = [str(col_name)]
        values += [str(v) for v in df.iloc[:, col_idx - 1] if pd.notna(v)]
        max_len = max((len(v) for v in values), default=0)
        ws.column_dimensions[column_letter].width = min(max_len + 2, 60)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def show_summary(df: pd.DataFrame):
    """Небольшая сводка по таблице КПП."""
    st.subheader("📊 Сводка")

    total_scenes = len(df)

    # Имена колонок могут отличаться в разных КПП.
    # Аккуратно читаем, если есть.
    def col(name_variants):
        for n in name_variants:
            if n in df.columns:
                return n
        return None

    col_series = col(["СЕРИЯ", "Серия", "серия"])
    col_location = col(["ЛОКАЦИЯ", "Локация", "локация"])
    col_object = col(["ОБЪЕКТ", "Объект", "объект"])
    col_subobject = col(["ПОДОБЪЕКТ", "Подобъект", "подобъект"])

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.metric("Всего сцен", total_scenes)

    if col_series:
        with c2:
            st.metric("Кол-во серий", df[col_series].nunique())

    if col_location:
        with c3:
            st.metric("Уникальных локаций", df[col_location].nunique())

    if col_object:
        with c4:
            st.metric("Уникальных объектов", df[col_object].nunique())

    # Немного топов
    if col_location:
        st.markdown("#### Топ локаций по кол-ву сцен")
        top_loc = df[col_location].value_counts().head(10)
        st.dataframe(top_loc.rename("Кол-во сцен"))


# -------------------------
# САЙДБАР
# -------------------------
st.sidebar.title("⚙️ Настройки")

backend_ok = check_backend()
if backend_ok:
    st.sidebar.success("Бэкенд доступен ✅")
else:
    st.sidebar.error("Бэкенд недоступен ❌")
    st.sidebar.info("Проверь, что контейнер wink-backend запущен.")

mode_label = st.sidebar.selectbox(
    "Режим анализа",
    [
        "Подробный (full)",
        "Расширенный (extended)",
        "Базовый (base)",
    ],
    index=0,
)

mode_map = {
    "Подробный (full)": "full",
    "Расширенный (extended)": "extended",
    "Базовый (base)": "base",
}
mode_value = mode_map[mode_label]

if st.session_state["last_request_seconds"] is not None:
    st.sidebar.caption(
        f"⏱ Последний анализ занял: {st.session_state['last_request_seconds']:.1f} сек."
    )

if st.session_state["last_files"]:
    st.sidebar.caption(
        "📂 Последние файлы: " + ", ".join(st.session_state["last_files"])
    )


# -------------------------
# ОСНОВНОЙ ИНТЕРФЕЙС
# -------------------------
st.title("🎬 КПП Анализатор сценариев")
st.caption(
    "Проект для автоматического формирования КПП по сценариям. "
    "Можно использовать с разными сериалами (Отмороженные, Политех и др.)."
)

tab_analyze, tab_table, tab_summary, tab_help = st.tabs(
    ["📁 Анализ сценариев", "📋 Таблица КПП", "📈 Сводка", "❓ Помощь"]
)

# --- Вкладка: Анализ ---
with tab_analyze:
    st.header("📁 Загрузка сценариев и запуск анализа")

    st.markdown(
        "Загрузите один или несколько файлов сценария (**.docx**, **.txt**, при необходимости **.pdf**). "
        "После этого нажмите кнопку **«🚀 Запустить анализ»**."
    )

    uploaded_files = st.file_uploader(
        "Файлы сценариев",
        type=["docx", "txt", "pdf"],
        accept_multiple_files=True,
    )

    col_a, col_b = st.columns([1, 2])
    with col_a:
        analyze_clicked = st.button("🚀 Запустить анализ", use_container_width=True)

    with col_b:
        st.write(f"Текущий режим анализа: **{mode_label}**")

    if analyze_clicked:
        if not backend_ok:
            st.error("Бэкенд сейчас недоступен. Сначала запусти контейнер wink-backend.")
        elif not uploaded_files:
            st.warning("Сначала выбери хотя бы один файл сценария.")
        else:
            try:
                t0 = time.time()
                with st.spinner("Анализируем сценарии, подождите..."):
                    result = call_backend_analyze(uploaded_files, mode=mode_value)
                dt = time.time() - t0

                columns = result.get("columns", [])
                rows = result.get("rows", [])

                if not rows:
                    st.warning("Бэкенд вернул пустой результат (rows=[]). Проверь сценарии.")
                else:
                    df = pd.DataFrame(rows)

                    # Сортируем колонки, если пришёл список columns
                    if columns:
                        ordered_cols = [c for c in columns if c in df.columns]
                        other_cols = [c for c in df.columns if c not in ordered_cols]
                        df = df[ordered_cols + other_cols]

                    st.session_state["kpp_df"] = df
                    st.session_state["kpp_columns"] = columns
                    st.session_state["last_request_seconds"] = dt
                    st.session_state["last_files"] = [f.name for f in uploaded_files]

                    st.success(f"Анализ завершён за {dt:.1f} сек.")
                    st.write("Первые строки результата:")
                    st.dataframe(df.head(20), use_container_width=True)

            except requests.exceptions.RequestException as e:
                st.error(f"Ошибка при запросе к бэкенду: {e}")
            except Exception as e:
                st.error(f"Непредвиденная ошибка: {e}")


# --- Вкладка: Таблица КПП ---
with tab_table:
    st.header("📋 Таблица КПП")

    df = st.session_state.get("kpp_df")

    if df is None or df.empty:
        st.info("Пока нет данных. Сначала выполните анализ во вкладке **«📁 Анализ сценариев»**.")
    else:
        # Простые фильтры
        col1, col2 = st.columns(2)

        # Попробуем фильтрацию по серии и локации, если такие колонки есть
        series_col = None
        for c in ["СЕРИЯ", "Серия", "серия"]:
            if c in df.columns:
                series_col = c
                break

        location_col = None
        for c in ["ЛОКАЦИЯ", "Локация", "локация"]:
            if c in df.columns:
                location_col = c
                break

        filtered_df = df.copy()

        with col1:
            if series_col:
                series_values = sorted(filtered_df[series_col].dropna().unique())
                selected_series = st.multiselect(
                    "Фильтр по серии", series_values, default=series_values
                )
                if selected_series:
                    filtered_df = filtered_df[filtered_df[series_col].isin(selected_series)]

        with col2:
            if location_col:
                loc_values = sorted(filtered_df[location_col].dropna().unique())
                selected_locations = st.multiselect(
                    "Фильтр по локации", loc_values, default=loc_values
                )
                if selected_locations:
                    filtered_df = filtered_df[filtered_df[location_col].isin(selected_locations)]

        st.dataframe(
            filtered_df,
            use_container_width=True,
            hide_index=True,
            height=600,
        )

# --- Вкладка: Сводка ---
with tab_summary:
    st.header("📈 Сводка по КПП")

    df = st.session_state.get("kpp_df")
    if df is None or df.empty:
        st.info("Нет данных для сводки. Сначала выполните анализ.")
    else:
        show_summary(df)

        if st.session_state["last_request_seconds"] is not None:
            st.caption(
                f"⏱ Время последнего анализа: {st.session_state['last_request_seconds']:.1f} сек."
            )

# --- Вкладка: Помощь ---
with tab_help:
    st.header("❓ Как пользоваться приложением")

    st.markdown(
        """
1. **Перейди во вкладку «📁 Анализ сценариев».**  
   - Загрузите один или несколько файлов сценариев (`.docx`, `.txt`, по необходимости `.pdf`).  
   - Выберите режим анализа в сайдбаре.  
   - Нажмите кнопку **«🚀 Запустить анализ»**.

2. **После анализа** данные попадут во вкладку **«📋 Таблица КПП»**.  
   Там можно:
   - Смотреть таблицу в структуре КПП (по колонкам, как в шаблонах Кинопоиска / Винк).
   - Фильтровать по **серии** и **локации**.

3. Во вкладке **«📈 Сводка»**:
   - Общее количество сцен, серий, локаций и объектов.
   - Топ локаций по количеству сцен.

4. Экспорт в Excel:  
   - Во вкладке **«📋 Таблица КПП»** нажмите кнопку **«📥 Скачать Excel-файл КПП»** (см. ниже).

Приложение рассчитано на **универсальный анализ** разных сценариев, а не только «Отмороженные» —
логика разбора и названия колонок подхватываются из бэкенда.
"""
    )

    df = st.session_state.get("kpp_df")
    if df is not None and not df.empty:
        st.subheader("📥 Экспорт в Excel")

        if st.button("📥 Скачать Excel-файл КПП"):
            xlsx_bytes = export_to_excel(df)
            st.download_button(
                label="Скачать файл КПП.xlsx",
                data=xlsx_bytes,
                file_name="kpp_export.xlsx",
                mime=(
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                ),
            )
    else:
        st.info("Экспорт станет доступен после первого анализа сценариев.")

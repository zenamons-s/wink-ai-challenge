# ============================
# BASE IMAGE
# ============================
FROM python:3.11-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ============================
# BACKEND
# ============================
FROM base AS backend

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN python -m pip install --upgrade pip && \
    pip install --no-cache-dir -r /app/requirements.txt

COPY backend/ /app/backend/

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ============================
# FRONTEND
# ============================
FROM base AS frontend

WORKDIR /app

RUN python -m pip install --upgrade pip && \
    pip install --no-cache-dir streamlit requests pandas matplotlib xlsxwriter openpyxl

COPY frontend/ /app/frontend/

EXPOSE 8501

CMD ["streamlit", "run", "/app/frontend/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]

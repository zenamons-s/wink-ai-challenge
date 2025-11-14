#!/usr/bin/env bash
set -e

case "$1" in
  clean)
    echo "🧹 Очистка контейнеров и volumes..."
    docker compose down -v || true
    docker network rm wink-network 2>/dev/null || true
    echo "✅ Очистка завершена"
    ;;
  rebuild)
    echo "🔨 Пересборка образов..."
    docker compose build --no-cache
    echo "✅ Пересборка завершена"
    ;;
  start|"")
    echo "🚀 Запуск сервисов..."
    docker compose up -d
    echo ""
    echo "✅ Сервисы запущены:"
    echo "   👉 Frontend: http://localhost:8501"
    echo "   👉 Backend:  http://localhost:8000/docs"
    echo "   👉 Health:   http://localhost:8000/health"
    echo ""
    echo "📋 Просмотр логов: ./run.sh logs"
    ;;
  stop)
    echo "⏹️  Остановка сервисов..."
    docker compose down
    echo "✅ Сервисы остановлены"
    ;;
  logs)
    docker compose logs -f
    ;;
  restart)
    echo "🔄 Перезапуск сервисов..."
    docker compose restart
    echo "✅ Сервисы перезапущены"
    ;;
  *)
    echo "Usage: $0 [clean|rebuild|start|stop|restart|logs]"
    echo ""
    echo "Команды:"
    echo "  start    - Запустить сервисы (по умолчанию)"
    echo "  stop     - Остановить сервисы"
    echo "  restart  - Перезапустить сервисы"
    echo "  rebuild  - Пересобрать образы"
    echo "  clean    - Очистить контейнеры и volumes"
    echo "  logs     - Показать логи"
    exit 1
    ;;
esac

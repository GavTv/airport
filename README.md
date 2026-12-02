# Ямал: мониторинг авиабилетов

Telegram-бот для личных подписок на рейсы Ямала, поиска билетов через публичный booking endpoint WebSky и уведомлений об изменении наличия и цены. Команды и кнопки работают только в личном чате с ботом. Подключён клиент Grok через OpenAI-совместимый API-шлюз; он не является источником цены или наличия.

## Запуск

1. Создать виртуальное окружение и установить зависимости: `python -m pip install -r requirements.txt`.
2. Скопировать `.env.example` в `.env` и указать `TELEGRAM_BOT_TOKEN`. Ключ Grok необязателен: в мониторинге он сейчас не используется.
3. Запустить: `python -m ticketbot`.

База SQLite создаётся автоматически в `data/subscriptions.sqlite3`. Активные подписки проверяются с интервалом 12 минут по умолчанию (`MONITOR_INTERVAL_MINUTES`, допустимо 10–15). Сбой booking endpoint логируется и не считается отсутствием билетов.

## Запуск на Linux-сервере через Docker

1. Установить Docker Engine и Docker Compose plugin на сервере.
2. Передать проект на сервер и перейти в его папку.
3. Создать файл `.env` из шаблона и вписать токен Telegram:

   ```sh
   cp .env.example .env
   nano .env
   ```

4. Собрать и запустить бота в фоне:

   ```sh
   docker compose up -d --build
   ```

5. Проверить логи:

   ```sh
   docker compose logs -f ticketbot
   ```

Данные SQLite хранятся в Docker volume `ticketbot-data`, поэтому пересборка контейнера не удаляет подписки. Для остановки: `docker compose down`; volume с базой при этом сохраняется. Не добавляй `.env` в Git.

## Cloudflare Workers

Облачная версия находится в `cloudflare/`. Она принимает Telegram updates через webhook, хранит подписки и шаги диалога в Cloudflare D1 и проверяет рейсы по расписанию раз в 15 минут. Настройка приведена в [cloudflare/README.md](cloudflare/README.md). Локальный запуск через SQLite остаётся доступен отдельно.

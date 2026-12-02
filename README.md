# Бот «Ямал»

## 1. Запуск

Локально: скопировать `.env.example` в `.env`, указать `TELEGRAM_BOT_TOKEN`, затем выполнить `python -m pip install -r requirements.txt` и `python -m ticketbot`.

Облачная версия: [Cloudflare Worker](https://yamal-ticket-monitor.yamal-ticket-monitor.workers.dev), проверка каждые 15 минут.

## 2. ИИ

Grok 4.7 через OpenAI-совместимый шлюз (`GROK_BASE_URL`). Клиент настроен, но логика бота пока его не вызывает.

## 3. Telegram

Локально бот подключается через aiogram 3 и polling; в Cloudflare — через webhook. Токен хранится в `.env` или Cloudflare Secrets.

## 4. Логика

Пользователь выбирает маршрут, дату и тип отслеживания. Подписки разделены по Telegram ID и хранятся в SQLite локально или D1 в облаке. Бот проверяет сайт Ямала через WebSky и сообщает об изменении цены или наличия; ошибка сайта не считается отсутствием билетов.

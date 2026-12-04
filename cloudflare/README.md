# Размещение в Cloudflare Workers

Worker написан на Python. Он принимает Telegram updates через webhook и хранит подписки в D1. GitHub Actions каждые 15 минут ищет билеты на сайте Ямала и отправляет снимки данных в защищённый endpoint Worker; Worker обновляет D1 и отправляет уведомления.

Текущий Worker: `https://yamal-ticket-monitor.yamal-ticket-monitor.workers.dev`. D1, secrets и webhook уже подключены.

## Структура

- `src/entry.py` — Telegram webhook и защищённые endpoints для внешнего монитора.
- `src/bot/` — обработка Telegram updates, клавиатуры и вызовы Bot API.
- `src/features/subscriptions/` — города, состояние диалога и операции подписок.
- `src/features/monitoring/` — получение маршрутов, сохранение результатов и тексты уведомлений.
- `src/providers/` — запросы к WebSky.
- `src/shared/` — работа с D1 и дата по московскому времени.
- `.github/workflows/monitor.yml` — запуск проверки каждые 15 минут. Ручной запуск требует указать один активный маршрут и дату.

## Первичная настройка

1. Выполнить вход в Wrangler:

   ```sh
   npx wrangler login
   ```

2. Для нового Cloudflare аккаунта создать D1 и скопировать выданный `database_id` в `wrangler.toml`. В текущем аккаунте база уже создана и привязана:

   ```sh
   npx wrangler d1 create yamal-ticket-monitor --config cloudflare/wrangler.toml
   ```

3. Применить схему:

   ```sh
   npx wrangler d1 migrations apply yamal-ticket-monitor --remote --config cloudflare/wrangler.toml
   ```

4. Добавить токен Telegram и секрет webhook как Cloudflare secrets. Используй случайную строку для webhook и сохрани её локально до настройки Telegram:

   ```sh
   npx wrangler secret put TELEGRAM_BOT_TOKEN --config cloudflare/wrangler.toml
   npx wrangler secret put TELEGRAM_WEBHOOK_SECRET --config cloudflare/wrangler.toml
   ```

5. Опубликовать Worker:

   ```sh
   npx wrangler deploy --config cloudflare/wrangler.toml
   ```

6. Зарегистрировать webhook Telegram, подставив URL Worker и те же секретные значения:

   ```sh
   curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" \
     -d "url=https://<WORKER>.workers.dev/telegram" \
     -d "secret_token=<WEBHOOK_SECRET>"
   ```

Не добавляй токен и секрет webhook в Git. Проверка состояния Worker: `https://<WORKER>.workers.dev/health`.

Для GitHub Actions создай один случайный `MONITOR_SHARED_SECRET`: сохрани его в Cloudflare через `npx wrangler secret put MONITOR_SHARED_SECRET --config cloudflare/wrangler.toml`, а затем добавь такое же значение в GitHub Actions secrets репозитория под именем `MONITOR_SHARED_SECRET`. Workflow запустится автоматически каждые 15 минут; ручной запуск на вкладке Actions требует указать коды аэропортов и дату активной подписки.

Локальная версия на `aiogram` и SQLite остаётся самостоятельной. Python runtime Workers и D1 описаны в [документации Cloudflare](https://developers.cloudflare.com/workers/languages/python/).

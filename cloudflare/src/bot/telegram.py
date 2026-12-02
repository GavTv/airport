import json

from workers import fetch


async def telegram(env, method: str, payload: dict) -> dict:
    token = getattr(env, "TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN secret is missing")
    response = await fetch(
        f"https://api.telegram.org/bot{token}/{method}",
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps(payload, ensure_ascii=False),
    )
    result = await response.json()
    if response.status >= 400 or not result.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: HTTP {response.status}")
    return result.get("result") or {}


async def send_message(env, chat_id: int, text: str, markup: dict | None = None):
    payload = {"chat_id": chat_id, "text": text}
    if markup is not None:
        payload["reply_markup"] = markup
    return await telegram(env, "sendMessage", payload)


async def edit_message(env, chat_id: int, message_id: int, text: str, markup: dict):
    return await telegram(env, "editMessageText", {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "reply_markup": markup,
    })


async def answer_callback(env, callback_id: str, text: str | None = None, alert=False):
    payload = {"callback_query_id": callback_id}
    if text:
        payload.update({"text": text, "show_alert": alert})
    return await telegram(env, "answerCallbackQuery", payload)

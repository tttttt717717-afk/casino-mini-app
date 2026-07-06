import logging
import uuid

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

import db
import shop

log = logging.getLogger("casino.bot")

router = Router()

# Mutable holder so the web app URL can be set after the HTTPS tunnel is up,
# before polling starts.
state = {"public_url": None}


@router.message(CommandStart())
async def cmd_start(message: Message):
    url = state["public_url"]
    if not url:
        await message.answer("Мини-апп сейчас недоступен, попробуйте чуть позже.")
        return
    db.get_or_create_user(message.from_user.id, message.from_user.username)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎰 Играть", web_app=WebAppInfo(url=url))
    ]])
    await message.answer(
        "Добро пожаловать в казино!\n\n"
        "Здесь только виртуальные монеты — без реальных ставок и выплат. "
        "Каждый новый игрок получает стартовый баланс и ежедневный бонус.",
        reply_markup=kb,
    )


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery):
    invoice = db.pop_invoice(query.invoice_payload)
    if invoice is None:
        await query.answer(ok=False, error_message="Счёт устарел, откройте магазин заново.")
        return
    # put it back so the successful_payment handler can still look it up
    db.record_invoice(query.invoice_payload, invoice["tg_id"], invoice["item_id"], invoice["stars_amount"])
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_payment(message: Message):
    payment = message.successful_payment
    invoice = db.pop_invoice(payment.invoice_payload)
    if invoice is None:
        log.warning("successful_payment with unknown payload: %s", payment.invoice_payload)
        return
    item = shop.get_item(invoice["item_id"])
    if item is None:
        log.warning("successful_payment for unknown item: %s", invoice["item_id"])
        return
    db.apply_purchase(
        tg_id=invoice["tg_id"],
        item_id=invoice["item_id"],
        stars_amount=invoice["stars_amount"],
        charge_id=payment.telegram_payment_charge_id,
        skin_field=item["field"],
        skin_value=item["value"],
    )
    await message.answer(f"Готово! «{item['title']}» применено ✨")


async def create_invoice_link(bot: Bot, tg_id: int, item_id: str) -> str:
    item = shop.get_item(item_id)
    if item is None:
        raise ValueError("unknown item")
    payload = f"{tg_id}:{item_id}:{uuid.uuid4().hex}"
    db.record_invoice(payload, tg_id, item_id, item["stars"])
    link = await bot.create_invoice_link(
        title=item["title"],
        description=item["description"],
        payload=payload,
        provider_token="",  # empty for Telegram Stars
        currency="XTR",
        prices=[LabeledPrice(label=item["title"], amount=item["stars"])],
    )
    return link


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(router)
    return dp

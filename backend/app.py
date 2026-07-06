import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aiogram import Bot
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import bot as bot_module
import db
import games
import shop
import telegram_auth

load_dotenv(Path(__file__).parent / ".env")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("casino.app")

BOT_TOKEN = os.environ["BOT_TOKEN"]

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

_bot = Bot(token=BOT_TOKEN)
_dp = bot_module.build_dispatcher()
_polling_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    global _polling_task
    bot_module.state["public_url"] = os.environ.get("PUBLIC_URL")
    _polling_task = asyncio.create_task(_dp.start_polling(_bot))
    log.info("Bot polling started, public_url=%s", bot_module.state["public_url"])
    try:
        yield
    finally:
        await _dp.stop_polling()
        if _polling_task:
            _polling_task.cancel()
        await _bot.session.close()


app = FastAPI(lifespan=lifespan)


def get_current_user(x_telegram_init_data: str = Header(default="")):
    try:
        data = telegram_auth.validate_init_data(x_telegram_init_data, BOT_TOKEN)
    except telegram_auth.InvalidInitData as e:
        raise HTTPException(status_code=401, detail=f"invalid init data: {e}")
    user = data.get("user")
    if not user or "id" not in user:
        raise HTTPException(status_code=401, detail="no user in init data")
    tg_id = int(user["id"])
    db.get_or_create_user(tg_id, user.get("username"))
    return {"tg_id": tg_id, "username": user.get("username")}


def user_state_payload(tg_id: int) -> dict:
    balance = db.get_balance(tg_id)
    cosmetics = db.get_cosmetics(tg_id)
    owned = db.get_owned_items(tg_id)
    last_claim = db.get_last_bonus_claim(tg_id)
    can_claim = True
    next_claim_at = None
    if last_claim:
        last_dt = datetime.fromisoformat(last_claim)
        next_dt = last_dt + timedelta(hours=24)
        now = datetime.now(timezone.utc)
        if last_dt.tzinfo is None:
            now = now.replace(tzinfo=None)
        if now < next_dt:
            can_claim = False
            next_claim_at = next_dt.isoformat()
    return {
        "tg_id": tg_id,
        "balance": balance,
        "table_skin": cosmetics.get("table_skin", "default"),
        "chip_skin": cosmetics.get("chip_skin", "default"),
        "owned_items": owned,
        "can_claim_bonus": can_claim,
        "next_claim_at": next_claim_at,
        "daily_bonus_amount": db.DAILY_BONUS,
    }


@app.get("/api/me")
def get_me(user=Depends(get_current_user)):
    return user_state_payload(user["tg_id"])


@app.post("/api/bonus/claim")
def claim_bonus(user=Depends(get_current_user)):
    tg_id = user["tg_id"]
    last_claim = db.get_last_bonus_claim(tg_id)
    now = datetime.now(timezone.utc)
    if last_claim:
        last_dt = datetime.fromisoformat(last_claim)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        if now - last_dt < timedelta(hours=24):
            raise HTTPException(status_code=400, detail="bonus already claimed")
    db.adjust_balance(tg_id, db.DAILY_BONUS)
    db.set_last_bonus_claim(tg_id, now.isoformat())
    return user_state_payload(tg_id)


class BetBody(BaseModel):
    bet: int


class DiceBody(BetBody):
    guess: int


class CoinflipBody(BetBody):
    choice: str


def _validate_bet(tg_id: int, bet: int):
    if bet <= 0:
        raise HTTPException(status_code=400, detail="bet must be positive")
    if bet > db.get_balance(tg_id):
        raise HTTPException(status_code=400, detail="insufficient balance")


@app.post("/api/game/slots")
def play_slots(body: BetBody, user=Depends(get_current_user)):
    tg_id = user["tg_id"]
    _validate_bet(tg_id, body.bet)
    db.adjust_balance(tg_id, -body.bet)
    reels, multiplier = games.spin_slots()
    payout = round(body.bet * multiplier)
    if payout:
        db.adjust_balance(tg_id, payout)
    return {
        "reels": reels,
        "multiplier": multiplier,
        "payout": payout,
        "balance": db.get_balance(tg_id),
    }


@app.post("/api/game/dice")
def play_dice(body: DiceBody, user=Depends(get_current_user)):
    tg_id = user["tg_id"]
    _validate_bet(tg_id, body.bet)
    if body.guess not in range(1, 7):
        raise HTTPException(status_code=400, detail="guess must be 1-6")
    db.adjust_balance(tg_id, -body.bet)
    result, multiplier = games.roll_dice(body.guess)
    payout = round(body.bet * multiplier)
    if payout:
        db.adjust_balance(tg_id, payout)
    return {
        "result": result,
        "multiplier": multiplier,
        "payout": payout,
        "balance": db.get_balance(tg_id),
    }


@app.post("/api/game/coinflip")
def play_coinflip(body: CoinflipBody, user=Depends(get_current_user)):
    tg_id = user["tg_id"]
    _validate_bet(tg_id, body.bet)
    if body.choice not in ("heads", "tails"):
        raise HTTPException(status_code=400, detail="choice must be heads or tails")
    db.adjust_balance(tg_id, -body.bet)
    result, multiplier = games.flip_coin(body.choice)
    payout = round(body.bet * multiplier)
    if payout:
        db.adjust_balance(tg_id, payout)
    return {
        "result": result,
        "multiplier": multiplier,
        "payout": payout,
        "balance": db.get_balance(tg_id),
    }


@app.get("/api/shop")
def get_shop(user=Depends(get_current_user)):
    owned = set(db.get_owned_items(user["tg_id"]))
    return [
        {"id": item_id, **item, "owned": item_id in owned}
        for item_id, item in shop.SHOP_ITEMS.items()
    ]


class BuyBody(BaseModel):
    item_id: str


@app.post("/api/shop/buy")
async def buy_item(body: BuyBody, user=Depends(get_current_user)):
    item = shop.get_item(body.item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="unknown item")
    if body.item_id in db.get_owned_items(user["tg_id"]):
        raise HTTPException(status_code=400, detail="already owned")
    link = await bot_module.create_invoice_link(_bot, user["tg_id"], body.item_id)
    return {"link": link}


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

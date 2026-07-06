import secrets

_RNG = secrets.SystemRandom()

# ---- Slots ----------------------------------------------------------------

SLOT_SYMBOLS = ["cherry", "lemon", "bell", "star", "diamond", "seven"]
SLOT_WEIGHTS = [30, 25, 20, 15, 7, 3]
SLOT_PAYOUTS = {
    "cherry": 2,
    "lemon": 3,
    "bell": 5,
    "star": 10,
    "diamond": 25,
    "seven": 50,
}


def spin_slots() -> tuple[list[str], float]:
    reels = _RNG.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3)
    if reels[0] == reels[1] == reels[2]:
        return reels, float(SLOT_PAYOUTS[reels[0]])
    if reels.count("cherry") == 2:
        return reels, 1.0
    return reels, 0.0


# ---- Dice -------------------------------------------------------------------

DICE_MULTIPLIER = 5.0


def roll_dice(guess: int) -> tuple[int, float]:
    if guess not in range(1, 7):
        raise ValueError("guess must be between 1 and 6")
    result = _RNG.randint(1, 6)
    return result, (DICE_MULTIPLIER if result == guess else 0.0)


# ---- Coinflip ---------------------------------------------------------------

COINFLIP_MULTIPLIER = 1.9


def flip_coin(choice: str) -> tuple[str, float]:
    if choice not in ("heads", "tails"):
        raise ValueError("choice must be 'heads' or 'tails'")
    result = _RNG.choice(["heads", "tails"])
    return result, (COINFLIP_MULTIPLIER if result == choice else 0.0)

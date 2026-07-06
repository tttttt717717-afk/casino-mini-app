SHOP_ITEMS = {
    "table_red": {
        "title": "Красный стол",
        "description": "Красное сукно для игрового стола",
        "field": "table_skin",
        "value": "red",
        "stars": 50,
    },
    "table_blue": {
        "title": "Синий стол",
        "description": "Синее сукно для игрового стола",
        "field": "table_skin",
        "value": "blue",
        "stars": 50,
    },
    "table_gold": {
        "title": "Золотой стол",
        "description": "Премиальное золотое сукно",
        "field": "table_skin",
        "value": "gold",
        "stars": 150,
    },
    "chip_neon": {
        "title": "Неоновые фишки",
        "description": "Светящиеся фишки для ставок",
        "field": "chip_skin",
        "value": "neon",
        "stars": 50,
    },
    "chip_diamond": {
        "title": "Алмазные фишки",
        "description": "Фишки с алмазной огранкой",
        "field": "chip_skin",
        "value": "diamond",
        "stars": 100,
    },
}


def get_item(item_id: str) -> dict | None:
    return SHOP_ITEMS.get(item_id)

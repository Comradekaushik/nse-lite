# from db import db
from db_config import Stocks

LIMIT_PERCENT = 20


def get_limits(stock_id):
    stock = Stocks.find_one({"stock_id": stock_id})
    if stock is None:
        return None
    base = stock.get("prev_close", stock["current_market_price"])
    lower = base * (100 - LIMIT_PERCENT) / 100
    upper = base * (100 + LIMIT_PERCENT) / 100
    return lower, upper


def price_within_limits(stock_id, price):
    limits = get_limits(stock_id)
    if limits is None:
        return False, "Stock not found."
    lower, upper = limits
    if price < lower or price > upper:
        return False, f"Price must be between {lower:.2f} and {upper:.2f}."
    return True, "OK"
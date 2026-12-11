from db_config import Stocks

Stocks.drop()

# type : ignore
stocks = [
    {"stock_id": 1, "stock_ticker": "TCS", "current_market_price": 250, "prev_close": 245},
    {"stock_id": 2, "stock_ticker": "INFY", "current_market_price": 180, "prev_close": 178},
    {"stock_id": 3, "stock_ticker": "RELI", "current_market_price": 300, "prev_close": 295},
    {"stock_id": 4, "stock_ticker": "HDFCBANK", "current_market_price": 165, "prev_close": 162},
    {"stock_id": 5, "stock_ticker": "ICICIBANK", "current_market_price": 220, "prev_close": 215},
    {"stock_id": 6, "stock_ticker": "SBIN", "current_market_price": 190, "prev_close": 188},
    {"stock_id": 7, "stock_ticker": "WIPRO", "current_market_price": 150, "prev_close": 148},
    {"stock_id": 8, "stock_ticker": "ITC", "current_market_price": 140, "prev_close": 138},
    {"stock_id": 9, "stock_ticker": "LT", "current_market_price": 280, "prev_close": 275},
    {"stock_id": 10, "stock_ticker": "AXISBANK", "current_market_price": 210, "prev_close": 205},
    {"stock_id": 11, "stock_ticker": "BHARTIARTL", "current_market_price": 320, "prev_close": 315},
    {"stock_id": 12, "stock_ticker": "HINDUNILVR", "current_market_price": 260, "prev_close": 255},
    {"stock_id": 13, "stock_ticker": "MARUTI", "current_market_price": 350, "prev_close": 345},
    {"stock_id": 14, "stock_ticker": "TATAMOTORS", "current_market_price": 175, "prev_close": 170},
    {"stock_id": 15, "stock_ticker": "SUNPHARMA", "current_market_price": 230, "prev_close": 225},
    {"stock_id": 16, "stock_ticker": "TATASTEEL", "current_market_price": 125, "prev_close": 122},
    {"stock_id": 17, "stock_ticker": "BAJFINANCE", "current_market_price": 290, "prev_close": 285},
    {"stock_id": 18, "stock_ticker": "ONGC", "current_market_price": 160, "prev_close": 157},
    {"stock_id": 19, "stock_ticker": "NTPC", "current_market_price": 195, "prev_close": 192},
    {"stock_id": 20, "stock_ticker": "ADANIENT", "current_market_price": 310, "prev_close": 305},
    {"stock_id": 21, "stock_ticker": "PELATRO", "current_market_price": 100, "prev_close": 98},
    {"stock_id": 22, "stock_ticker": "ZOMATO", "current_market_price": 220, "prev_close": 215},
    {"stock_id": 23, "stock_ticker": "PAYTM", "current_market_price": 180, "prev_close": 175},
    {"stock_id": 24, "stock_ticker": "BEL", "current_market_price": 250, "prev_close": 245},
    {"stock_id": 25, "stock_ticker": "IRCTC", "current_market_price": 300, "prev_close": 295},
]

for s in stocks:
    Stocks.update_one(
        {"stock_id": s["stock_id"]},
        {"$setOnInsert": s},
        upsert=True,
    )

print("Stocks in database:")
for s in Stocks.find({}, {"_id": 0}):
    print(s)
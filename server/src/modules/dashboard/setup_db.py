from db import db

db.users.create_index("user_name", unique=True)
db.users.create_index("user_id", unique=True)
db.orders.create_index("order_id", unique=True)
db.wallet.create_index("user_id", unique=True)
db.stocks.create_index("stock_id", unique=True)
db.portfolio.create_index([("user_id", 1), ("stock_id", 1)], unique=True)
db.transaction_sucess.create_index("transaction_id", unique=True)

# counter used to generate user_id 1, 2, 3...
db.counters.update_one({"_id": "user_id"}, {"$setOnInsert": {"seq": 0}}, upsert=True)
db.counters.update_one({"_id": "order_id"}, {"$setOnInsert": {"seq": 0}}, upsert=True)

print("Setup done. Collections:", db.list_collection_names())
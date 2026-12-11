import sys
from db import db

names = sys.argv[1:] or ["users", "wallet", "stocks", "portfolio", "orders", "transaction_sucess"]

for name in names:
    print(f"\n--- {name} ---")
    docs = list(db[name].find({}, {"_id": 0}))
    if not docs:
        print("(empty)")
    for d in docs:
        print(d)
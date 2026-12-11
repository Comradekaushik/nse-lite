import json
from pathlib import Path
from pymongo import MongoClient


def load_config(config_path: str | Path = "config.json") -> dict:
    with Path(config_path).open("r", encoding="utf-8") as f:
        return json.load(f)

def get_collection(name: str, config_path: str | Path = "config.json", ensure_collection: bool = False):
    cfg = load_config(config_path)["mongodb"]
    client = MongoClient(
        cfg["uri"],
        serverSelectionTimeoutMS=cfg.get("serverSelectionTimeoutMS", cfg.get("server_selection_timeout_ms", 5000)),
    )
    db = client[cfg["database"]]
    collection_name = name
    if ensure_collection and collection_name not in db.list_collection_names():
        db.create_collection(collection_name)
    return db[collection_name]

Users=get_collection("users", ensure_collection=True)
Wallet=get_collection("wallet", ensure_collection=True)
Counters=get_collection("counters", ensure_collection=True)
Stocks=get_collection("stocks", ensure_collection=True)
Orders=get_collection("orders", ensure_collection=True)
Portfolio=get_collection("portfolio", ensure_collection=True)
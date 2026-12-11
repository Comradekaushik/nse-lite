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

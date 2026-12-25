import json
import os


def load_config(path):
    if not os.path.exists(path):
        return {"llm": {}, "mock": True, "max_iter": 8, "verify_cmd": None}
    with open(path, encoding="utf-8") as f:
        return json.load(f)

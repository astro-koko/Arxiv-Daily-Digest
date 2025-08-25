import pandas as pd
from utils import ensure_dir
from datetime import datetime


def write_csv(rows: list[dict], out_dir: str, day: str, category_name: str) -> str:
    ensure_dir(out_dir)
    df = pd.DataFrame(rows)
    path = f"{out_dir}/arxiv_{category_name}_{day}.csv"
    df.to_csv(path, index=False, encoding="utf-8")
    return path


def read_csv(path: str) -> list[dict]:
    df = pd.read_csv(path)
    return df.to_dict(orient="records") 
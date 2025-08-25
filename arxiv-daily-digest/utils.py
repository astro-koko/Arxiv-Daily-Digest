from datetime import datetime
import re
import json
import os
from tenacity import retry, wait_exponential, stop_after_attempt


def local_today_str() -> str:
    """获取当前UTC日期字符串"""
    return datetime.utcnow().strftime("%Y-%m-%d")


# 兼容 arXiv "new listings for Fri, 22 Aug 2025"/"Friday, 22 August 2025"
ARXIV_DATE_PAT = re.compile(
    r"new listings for\s+([A-Za-z]{3,9}),?\s+(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})",
    re.IGNORECASE
)

MONTHS = {
    'Jan': '01', 'January': '01', 'Feb': '02', 'February': '02', 'Mar': '03', 'March': '03',
    'Apr': '04', 'April': '04', 'May': '05', 'Jun': '06', 'June': '06', 'Jul': '07', 'July': '07',
    'Aug': '08', 'August': '08', 'Sep': '09', 'September': '09', 'Oct': '10', 'October': '10',
    'Nov': '11', 'November': '11', 'Dec': '12', 'December': '12'
}


def parse_arxiv_header_date(text: str) -> str | None:
    m = ARXIV_DATE_PAT.search(text)
    if not m:
        return None
    _, day, mon, year = m.groups()
    mon2 = MONTHS.get(mon, None)
    if not mon2:
        return None
    return f"{year}-{mon2}-{int(day):02d}"


def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def load_state(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(path: str, data: dict):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2) 
import requests
from bs4 import BeautifulSoup
from tenacity import retry, wait_exponential, stop_after_attempt
from utils import parse_arxiv_header_date

HEADERS = {"User-Agent": "arxiv-daily-digest (+respect robots; email=you@example.com)"}


@retry(wait=wait_exponential(min=1, max=10), stop=stop_after_attempt(5))
def fetch_new_page(url: str) -> str:
    r = requests.get(url, timeout=20, headers=HEADERS)
    r.raise_for_status()
    return r.text


def extract_header_date_and_ids(html: str):
    soup = BeautifulSoup(html, "html.parser")
    # 取页面日期文本（在 h3 标签中）
    h3 = soup.find("h3")
    header_text = h3.get_text(" ", strip=True) if h3 else ""
    date_str = parse_arxiv_header_date(header_text)

    # 查找 "New submissions" 和 "Cross submissions" 部分
    new_submissions_section = None
    cross_submissions_section = None
    
    for h3_tag in soup.find_all("h3"):
        h3_text = h3_tag.get_text().lower()
        if "new submissions" in h3_text:
            new_submissions_section = h3_tag
        elif "cross submissions" in h3_text:
            cross_submissions_section = h3_tag
    
    if not new_submissions_section:
        print("  ⚠ 未找到 'New submissions' 部分")
        return date_str, []
    
    # 获取 New submissions 的论文
    ids = []
    
    # 从 "New submissions" 部分获取
    current_element = new_submissions_section.find_next_sibling()
    while current_element and current_element.name != "h3":
        if current_element.name == "dt":
            a = current_element.find("a", title="Abstract")
            if a:
                href = a.get("href", "")
                if "/abs/" in href:
                    paper_id = href.strip("/").split("/")[-1]
                    ids.append(paper_id)
        current_element = current_element.find_next_sibling()
    
    # 从 "Cross submissions" 部分获取（如果存在）
    if cross_submissions_section:
        current_element = cross_submissions_section.find_next_sibling()
        while current_element and current_element.name != "h3":
            if current_element.name == "dt":
                a = current_element.find("a", title="Abstract")
                if a:
                    href = a.get("href", "")
                    if "/abs/" in href:
                        paper_id = href.strip("/").split("/")[-1]
                        ids.append(paper_id)
            current_element = current_element.find_next_sibling()
    
    # 去重，保持顺序
    seen, uniq = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            uniq.append(i)
    
    new_count = len([s for s in soup.find_all("h3") if "new submissions" in s.get_text().lower()])
    cross_count = len([s for s in soup.find_all("h3") if "cross submissions" in s.get_text().lower()])
    
    print(f"  📊 获取到 {len(uniq)} 条论文（New submissions + Cross submissions，排除 replacements）")
    return date_str, uniq 
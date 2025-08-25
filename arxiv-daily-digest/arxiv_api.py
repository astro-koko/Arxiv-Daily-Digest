import time
import requests
from tenacity import retry, wait_exponential, stop_after_attempt

# 使用 arXiv API 的 Atom feed：一次最多 200 条，必要时分批
API_URL = "https://export.arxiv.org/api/query"


def chunks(arr, n):
    for i in range(0, len(arr), n):
        yield arr[i:i+n]


@retry(wait=wait_exponential(min=1, max=10), stop=stop_after_attempt(5))
def query_api(id_list: list[str]) -> str:
    ids = ",".join(id_list)
    params = {"id_list": ids, "sortBy": "submittedDate", "sortOrder": "descending"}
    r = requests.get(API_URL, params=params, timeout=30)
    r.raise_for_status()
    return r.text


def parse_atom(atom_xml: str) -> list[dict]:
    # 为简洁，用极轻量级解析（也可以用 feedparser）
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(atom_xml)
    rows = []
    for entry in root.findall("a:entry", ns):
        aid = entry.findtext("a:id", default="", namespaces=ns)
        title = entry.findtext("a:title", default="", namespaces=ns).strip().replace("\n", " ")
        summary = entry.findtext("a:summary", default="", namespaces=ns).strip()
        published = entry.findtext("a:published", default="", namespaces=ns)
        updated = entry.findtext("a:updated", default="", namespaces=ns)
        authors = [a.findtext("a:name", default="", namespaces=ns) for a in entry.findall("a:author", ns)]
        pdf = ""
        for l in entry.findall("a:link", ns):
            if l.get("type") == "application/pdf":
                pdf = l.get("href")
        primary_cat = entry.find("arxiv:primary_category", ns)
        primary = primary_cat.get("term") if primary_cat is not None else ""
        all_cats = [c.get("term") for c in entry.findall("a:category", ns) if c.get("term")]

        # 从 a:id 里抽 arXiv 短 ID
        short_id = aid.rsplit("/", 1)[-1]
        rows.append({
            "arxiv_id": short_id,
            "title": title,
            "authors": "; ".join(authors),
            "summary": summary,
            "published": published,
            "updated": updated,
            "pdf_url": pdf,
            "primary_category": primary,
            "all_categories": ";".join(all_cats),
            "abs_url": f"https://arxiv.org/abs/{short_id}",
        })
    return rows


def fetch_details_for_ids(ids: list[str], batch=10, sleep=2) -> list[dict]:
    out = []
    total_batches = (len(ids) + batch - 1) // batch
    
    print(f"  📊 处理 {len(ids)} 个 ID，分 {total_batches} 批，每批最多 {batch} 个")
    
    for i, grp in enumerate(chunks(ids, batch), 1):
        print(f"  🔄 处理第 {i}/{total_batches} 批 ({len(grp)} 个 ID)")
        
        try:
            xml = query_api(grp)
            batch_results = parse_atom(xml)
            out.extend(batch_results)
            print(f"    ✅ 第 {i} 批成功获取 {len(batch_results)} 条论文")
            
            if batch_results:
                print(f"    示例: {batch_results[0]['arxiv_id']}: {batch_results[0]['title'][:50]}...")
            else:
                print(f"    ⚠ 第 {i} 批没有返回论文")
                
        except Exception as e:
            print(f"    ❌ 第 {i} 批处理失败: {e}")
            # 继续处理下一批，不中断整个流程
            
        time.sleep(sleep)  # 尊重 arXiv 频率
    
    print(f"  📈 总共获取 {len(out)} 条论文详情")
    return out 
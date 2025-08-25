import yaml
import re
import math
from openai import OpenAI

def generate_ai_summary_for_paper(paper_info, topic_id, settings):
    """
    为单篇论文生成AI摘要
    使用新的标准化格式
    """
    client = OpenAI(base_url=str(settings.ai_api_base), api_key=settings.ai_api_key)
    
    # 使用统一的prompt格式
    def get_brief_prompt():
        section_headers = """
- **Background**
- **Method**
- **Results**
- **Conclusion**
"""
        
        return f"""You are an expert in astrophysics and academic writing. 
Rewrite the following Abstract in a structured format with clear section headers: 
{section_headers}

IMPORTANT: You MUST include ALL FOUR sections (Background, Method, Results, Conclusion) in your response, even if some information seems to overlap.

Each section should be one short paragraph (2–3 sentences), concise and academic. 
Do not add extra information beyond the original Abstract. 
Keep the length balanced: about 80–150 words in total.

Please generate a JSON object containing fields: arxiv_id, brief. The brief field should be a single string that combines all five sections into one coherent paragraph."""
    
    # 获取论文信息
    title = paper_info.get('title', '')
    summary = paper_info.get('summary', '')
    authors = paper_info.get('authors', '')
    arxiv_id = paper_info.get('arxiv_id', '')
    
    # 处理常见的LaTeX转义序列，避免SyntaxWarning
    import re
    def clean_latex_escapes(text):
            """清理LaTeX转义序列，避免SyntaxWarning"""
            # 处理常见的LaTeX转义序列
            replacements = {
                r'\L': r'\\L',  # 修复 \L
                r'\p': r'\\p',  # 修复 \p
                r'\l': r'\\l',  # 修复 \l
                r'\P': r'\\P',  # 修复 \P
                r'\S': r'\\S',  # 修复 \S
                r'\s': r'\\s',  # 修复 \s
                r'\c': r'\\c',  # 修复 \c
                r'\C': r'\\C',  # 修复 \C
                r'\d': r'\\d',  # 修复 \d
                r'\D': r'\\D',  # 修复 \D
                r'\e': r'\\e',  # 修复 \e
                r'\E': r'\\E',  # 修复 \E
                r'\f': r'\\f',  # 修复 \f
                r'\F': r'\\F',  # 修复 \F
                r'\g': r'\\g',  # 修复 \g
                r'\G': r'\\G',  # 修复 \G
                r'\h': r'\\h',  # 修复 \h
                r'\H': r'\\H',  # 修复 \H
                r'\i': r'\\i',  # 修复 \i
                r'\I': r'\\I',  # 修复 \I
                r'\j': r'\\j',  # 修复 \j
                r'\J': r'\\J',  # 修复 \J
                r'\k': r'\\k',  # 修复 \k
                r'\K': r'\\K',  # 修复 \K
                r'\m': r'\\m',  # 修复 \m
                r'\M': r'\\M',  # 修复 \M
                r'\n': r'\\n',  # 修复 \n
                r'\N': r'\\N',  # 修复 \N
                r'\o': r'\\o',  # 修复 \o
                r'\O': r'\\O',  # 修复 \O
                r'\q': r'\\q',  # 修复 \q
                r'\Q': r'\\Q',  # 修复 \Q
                r'\r': r'\\r',  # 修复 \r
                r'\R': r'\\R',  # 修复 \R
                r'\t': r'\\t',  # 修复 \t
                r'\T': r'\\T',  # 修复 \T
                r'\u': r'\\u',  # 修复 \u
                r'\U': r'\\U',  # 修复 \U
                r'\v': r'\\v',  # 修复 \v
                r'\V': r'\\V',  # 修复 \V
                r'\w': r'\\w',  # 修复 \w
                r'\W': r'\\W',  # 修复 \W
                r'\x': r'\\x',  # 修复 \x
                r'\X': r'\\X',  # 修复 \X
                r'\y': r'\\y',  # 修复 \y
                r'\Y': r'\\Y',  # 修复 \Y
                r'\z': r'\\z',  # 修复 \z
                r'\Z': r'\\Z',  # 修复 \Z
            }
            for old, new in replacements.items():
                text = text.replace(old, new)
            return text
    
    # 清理标题和摘要中的LaTeX转义
    title_cleaned = clean_latex_escapes(title)
    summary_cleaned = clean_latex_escapes(summary)
    
    try:
        # 构建论文信息文本
        paper_text = f"Title: {title_cleaned}\nAuthors: {authors}\nAbstract: {summary_cleaned}"
        
        # 获取统一的prompt
        brief_prompt = get_brief_prompt()
        
        # 调用AI生成摘要
        completion = client.chat.completions.create(
            model=settings.ai_model,
            messages=[
                {"role": "system", "content": "You are a helpful research assistant. Output ONLY valid JSON."},
                {"role": "user", "content": f"{brief_prompt}\n\nPaper Information:\n{paper_text}"}
            ],
            temperature=0.3,
            timeout=60  # 60秒超时
        )
        
        txt = completion.choices[0].message.content.strip()
        
        # 清理JSON - 完全按照generate_brief_for_papers的逻辑
        import json
        cleaned_txt = txt.strip()
        if cleaned_txt.startswith('```json'):
            cleaned_txt = cleaned_txt[7:]
        if cleaned_txt.startswith('```'):
            cleaned_txt = cleaned_txt[3:]
        if cleaned_txt.endswith('```'):
            cleaned_txt = cleaned_txt[:-3]
        cleaned_txt = cleaned_txt.strip()
        
        # 注意：不要过度转义，让ast.literal_eval有机会成功解析
        # 只在JSON解析失败时才进行转义处理
        
        # 尝试多种JSON解析方法
        brief_data = None
        json_parse_success = False
        
        # 方法1: 直接解析
        try:
            brief_data = json.loads(cleaned_txt)
            json_parse_success = True
        except json.JSONDecodeError:
            pass
        
        # 方法2: 如果失败，尝试更宽松的解析
        if not json_parse_success:
            try:
                # 使用更宽松的JSON解析
                import ast
                # 尝试将字符串转换为Python字典
                brief_data = ast.literal_eval(cleaned_txt)
                json_parse_success = True
            except:
                pass
        
        # 方法3: 如果还是失败，尝试手动解析
        if not json_parse_success:
            try:
                # 手动提取brief内容
                if '"brief"' in cleaned_txt:
                    # 尝试多种模式匹配
                    patterns = [
                        r'"brief":\s*"([^"]*)"',
                        r'"brief":\s*\{([^}]*)\}',
                        r'brief["\s]*:["\s]*([^,}]+)'
                    ]
                    
                    for pattern in patterns:
                        match = re.search(pattern, cleaned_txt, re.DOTALL)
                        if match:
                            brief_text = match.group(1).strip()
                            # 清理提取的文本
                            brief_text = brief_text.replace('\\"', '"').replace('\\\\', '\\')
                            brief_data = {'brief': brief_text}
                            json_parse_success = True
                            print(f"    ✅ 手动解析成功 {arxiv_id}")
                            break
            except Exception as manual_err:
                print(f"    ⚠ 手动解析失败: {manual_err}")
        
        # 处理解析结果
        if json_parse_success and brief_data and isinstance(brief_data, dict) and 'brief' in brief_data:
            return brief_data['brief']
        else:
            # 如果JSON解析失败，尝试直接使用AI返回的文本
            print(f"    ⚠ {arxiv_id} JSON解析失败，尝试直接使用AI返回内容")
            
            # 清理AI返回的文本，移除可能的JSON标记
            cleaned_content = cleaned_txt.strip()
            
            # 如果内容看起来像是有效的摘要（不是JSON格式），直接使用
            if (len(cleaned_content) > 50 and 
                not cleaned_content.startswith('{') and 
                not cleaned_content.startswith('[') and
                not '"brief"' in cleaned_content.lower()):
                
                # 检查是否包含我们期望的标签
                if any(tag in cleaned_content for tag in ['Background:', 'Method:', 'Results:', 'Conclusion:']):
                    print(f"    ✅ 直接使用AI返回的结构化内容")
                    return cleaned_content
                else:
                    # 如果内容很长但没有标签，可能是连续的摘要，也使用它
                    if len(cleaned_content) > 100:
                        print(f"    ✅ 直接使用AI返回的长摘要内容")
                        return cleaned_content
            
            # 如果所有方法都失败，使用默认内容
            print(f"    ⚠ 使用默认内容")
            return f"This paper discusses {title[:50]}... Various observational and theoretical methods are employed. The study presents findings related to the research topic. The results contribute to our understanding of the field."
            
    except Exception as e:
        print(f"    ❌ 生成 {arxiv_id} brief失败: {e}")
        # 如果所有方法都失败，创建一个默认的brief（字符串格式）
        return f"This paper discusses {title[:50]}... Various observational and theoretical methods are employed. The study presents findings related to the research topic. The results contribute to our understanding of the field."


def load_prompts(path: str) -> dict:
    """
    加载配置文件，支持分离的用户配置和系统配置
    """
    # 加载系统配置文件
    with open(path, "r", encoding="utf-8") as f:
        system_cfg = yaml.safe_load(f)
    
    # 尝试加载用户配置文件
    user_prompts_path = path.replace('project_prompts.yml', 'user_prompts.yml')
    try:
        with open(user_prompts_path, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f)
    except FileNotFoundError:
        print(f"  ⚠ 未找到用户配置文件 {user_prompts_path}，使用默认配置")
        return system_cfg
    
    # 合并配置：用户问题 + 系统格式
    merged_cfg = {
        "questions": [],
        "ai_output": system_cfg.get("ai_output", {})
    }
    
    # 处理用户问题，添加系统格式和约束
    for user_q in user_cfg.get("user_questions", []):
        # 构建完整的prompt
        full_prompt = (
            f"{user_q['ask']}\n\n"
            f"{system_cfg.get('system_output_format', '')}\n\n"
            f"{system_cfg.get('system_constraints', '')}"
        )
        
        merged_cfg["questions"].append({
            "id": user_q["id"],
            "ask": full_prompt
        })
    
    return merged_cfg


def keyword_filter(rows: list[dict], include: list[str], exclude_hard: list[str], exclude_soft: list[str]) -> list[dict]:
    def hit(text: str, keys: list[str]) -> bool:
        t = text.lower()
        return any(k.lower() in t for k in keys)
    
    out = []
    for r in rows:
        blob = f"{r.get('title','')} {r.get('summary','')} {r.get('all_categories','')}"
        
        # 必须包含关键词（如果有指定）
        if include and not hit(blob, include):
            continue
            
        # 硬排除：包含这些关键词的论文直接排除
        if exclude_hard and hit(blob, exclude_hard):
            continue
            
        # 软排除：包含这些关键词的论文会被标记，但不直接排除
        # 这里可以根据需要调整策略
        if exclude_soft and hit(blob, exclude_soft):
            # 可以选择跳过，或者添加标记
            # 目前策略：如果同时包含include和exclude_soft，则保留
            # 如果只包含exclude_soft，则跳过
            if not include:
                continue
        
        out.append(r)
    return out


def chunk_rows_as_markdown(rows: list[dict], max_chars=10000) -> list[str]:
    pages, cur, n = [], "", 0
    for r in rows:
        item = (
            f"- {r['arxiv_id']}: {r['title']}\n"
            f"  Authors: {r['authors']}\n"
            f"  Categories: {r['all_categories']}\n"
            f"  Abstract: {r['summary']}\n\n"
        )
        if len(cur) + len(item) > max_chars and cur:
            pages.append(cur)
            cur = ""
        cur += item
        n += 1
    if cur:
        pages.append(cur)
    return pages


def ai_select(settings, rows: list[dict], prompts_path: str) -> dict[str, list[dict]]:
    cfg = load_prompts(prompts_path)
    inc = cfg.get("keyword_filters", {}).get("include", [])
    exclude_hard = cfg.get("keyword_filters", {}).get("exclude_hard", [])
    exclude_soft = cfg.get("keyword_filters", {}).get("exclude_soft", [])
    
    print(f"  📊 开始AI筛选流程...")
    print(f"  📋 总论文数: {len(rows)} 篇")
    
    # 关键词预筛选
    first_pass = keyword_filter(rows, inc, exclude_hard, exclude_soft) if (inc or exclude_hard or exclude_soft) else rows
    print(f"  🔍 关键词预筛选: {len(rows)} -> {len(first_pass)} 篇论文")
    
    if len(first_pass) == 0:
        print(f"  ⚠ 关键词预筛选后无相关论文，跳过AI筛选")
        return {}

    client = OpenAI(base_url=str(settings.ai_api_base), api_key=settings.ai_api_key)

    result = {}
    for q in cfg.get("questions", []):
        print(f"  🤖 处理问题: {q['id']}")
        pages = chunk_rows_as_markdown(first_pass, max_chars=12000)
        print(f"  📄 将 {len(first_pass)} 篇论文分成 {len(pages)} 个页面处理")
        picks = []
        for i, page in enumerate(pages, 1):
            print(f"    📄 处理第 {i}/{len(pages)} 页...")
            try:
                completion = client.chat.completions.create(
                    model=settings.ai_model,
                    messages=[
                        {"role": "system", "content": (
                            "You are a helpful research assistant. "
                            "Given arXiv rows, output ONLY valid JSON array as requested."
                        )},
                        {"role": "user", "content": (
                            f"Here are arXiv rows (page {i}/{len(pages)}):\n{page}\n\n"
                            f"Task: {q['ask']}"
                        )}
                    ],
                    temperature=0.2
                )
                
                # 检查返回格式
                if hasattr(completion, 'choices') and completion.choices:
                    txt = completion.choices[0].message.content.strip()
                elif isinstance(completion, str):
                    txt = completion.strip()
                else:
                    print(f"  ⚠ 未知的 API 返回格式: {type(completion)}")
                    continue
                    
            except Exception as api_error:
                print(f"  ⚠ API 调用失败: {api_error}")
                continue
            # 尝试解析 JSON 数组
            import json
            import re
            try:
                print(f"    🔍 AI 返回内容: {txt[:200]}...")
                
                # 清理可能的代码块标记
                cleaned_txt = txt.strip()
                if cleaned_txt.startswith('```json'):
                    cleaned_txt = cleaned_txt[7:]
                if cleaned_txt.startswith('```'):
                    cleaned_txt = cleaned_txt[3:]
                if cleaned_txt.endswith('```'):
                    cleaned_txt = cleaned_txt[:-3]
                cleaned_txt = cleaned_txt.strip()
                
                arr = json.loads(cleaned_txt)
                if isinstance(arr, list):
                    picks.extend(arr)
                    if len(arr) > 0:
                        print(f"    ✅ 成功解析 {len(arr)} 条相关论文")
                    else:
                        print(f"    ⚪ 该页面无相关论文")
                else:
                    print(f"    ⚠ AI 返回的不是数组: {type(arr)}")
            except Exception as json_error:
                print(f"    ❌ JSON 解析失败: {json_error}")
                print(f"    📄 AI 原始返回: {txt}")
                # 容错：忽略本页
                pass
        # 去重 + 截断 + 补充完整信息
        seen, uniq = set(), []
        for p in picks:
            aid = p.get("arxiv_id") or p.get("id")
            if not aid or aid in seen:
                continue
            seen.add(aid)
            
            # 从原始数据中找到完整的论文信息
            full_paper_info = None
            for row in rows:
                if (row.get('arxiv_id', '') == aid or 
                    row.get('arxiv_id', '').startswith(aid + 'v') or 
                    aid.startswith(row.get('arxiv_id', '').replace('v1', '').replace('v2', '').replace('v3', ''))):
                    full_paper_info = row
                    break
            
            # 合并AI筛选结果和完整论文信息
            if full_paper_info:
                enhanced_pick = {
                    **full_paper_info,  # 包含所有原始字段：arxiv_id, title, authors, summary, etc.
                    **p  # AI添加的字段：relevance_score, tags, reasons
                }
                uniq.append(enhanced_pick)
            else:
                # 如果找不到完整信息，使用AI返回的基本信息
                uniq.append(p)
        
        top_k = cfg.get("ai_output", {}).get("top_k", 30)
        # 如果 top_k 为 0，表示无限制
        if top_k == 0:
            result[q["id"]] = uniq
            print(f"    📊 无限制模式：返回所有 {len(uniq)} 条相关论文")
        else:
            result[q["id"]] = uniq[:top_k]
            print(f"    📊 限制模式：返回前 {min(top_k, len(uniq))} 条论文")
        
        print(f"  ✅ 问题 '{q['id']}' 处理完成")
    
    # 为筛选结果生成AI摘要
    total_papers = sum(len(picks) for picks in result.values())
    if total_papers > 0:
        print(f"  📝 为 {total_papers} 篇筛选论文生成AI摘要...")
        result_with_summaries = {}
        for qid, picks in result.items():
            result_with_summaries[qid] = []
            for i, pick in enumerate(picks, 1):
                print(f"    📄 生成第 {i}/{len(picks)} 篇论文摘要: {pick.get('arxiv_id', 'Unknown')}")
                # 生成AI摘要
                ai_summary = generate_ai_summary_for_paper(pick, qid, settings)
                enhanced_pick = {
                    **pick,
                    'ai_summary': ai_summary
                }
                result_with_summaries[qid].append(enhanced_pick)
        print(f"  ✅ AI摘要生成完成")
    else:
        print(f"  ⚠ 无筛选论文，跳过AI摘要生成")
        result_with_summaries = result
    
    return result_with_summaries 
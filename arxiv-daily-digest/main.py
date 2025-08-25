import os
import sys
from datetime import datetime, timezone
from config import load_settings
from utils import local_today_str
from arxiv_fetch import fetch_new_page, extract_header_date_and_ids
from arxiv_api import fetch_details_for_ids
from csv_io import write_csv, read_csv
from ai_rank import ai_select
from mailer import send_mail
import yaml
from openai import OpenAI

# 强制刷新输出缓冲
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)


# generate_brief_for_papers函数已移至ai_rank.py中，不再需要




def main():
    settings = load_settings()
    # 移除状态文件相关代码，因为没什么用
    # state = load_state(settings.state_db)

    html = fetch_new_page(settings.arxiv_new_url)
    header_day, ids = extract_header_date_and_ids(html)

    # 如果今天还没更新，就提示并退出
    today = local_today_str()
    if header_day != today:
        print(f"[info] 页面日期={header_day}，本地今天={today}。今天还没有'new listings'。")
        # 可选:发送一封"今日未更新"的邮件，或直接退出
        return

    if not ids:
        print("[warn] 没抓到任何 arXiv ID。")
        return

    # 去重 & 限流
    ids = ids[:settings.max_ids]
    print(f"[ok] 抓到 {len(ids)} 条 ID，当天日期确认:{header_day}")

    # 调 API 拉完整元数据
    rows = fetch_details_for_ids(ids)
    print(f"[ok] 获取到 {len(rows)} 条论文详情")

    # 写入 CSV 文件
    print(f"💾 写入 CSV 文件")
    try:
        csv_path = write_csv(rows, settings.csv_dir, header_day, settings.category_name)
        print(f"  ✅ CSV 写入成功: {csv_path}")
    except Exception as e:
        print(f"  ❌ CSV 写入失败: {e}")
        return False

    # 结合 project_prompts.yml 问 AI
    import os
    prompts_path = os.path.join(os.path.dirname(__file__), "project_prompts.yml")
    ai_res = ai_select(settings, rows, prompts_path)

    # 根据配置决定是否翻译AI摘要
    if settings.translate_to_chinese:
        print("🌐 开始翻译AI摘要为中文...")
        try:
            from openai import OpenAI
            client = OpenAI(base_url=str(settings.ai_api_base), api_key=settings.ai_api_key)
            
            for qid, picks in ai_res.items():
                for p in picks:
                    ai_summary = p.get('ai_summary', '')
                    if ai_summary:
                        translation_prompt = f"""请将以下英文学术摘要翻译为中文，保持学术性和专业性，并使用以下结构化格式:

{ai_summary}

请严格按照以下格式翻译，不要改变标签名称:
**背景**:[背景内容]
**目的**:[目的内容]  
**方法**:[方法内容]
**结果**:[结果内容]
**结论**:[结论内容]

重要:请确保使用中文标签（背景、目的、方法、结果、结论），不要使用英文标签（Background、Objective等）。
请确保翻译准确、流畅，保持学术论文的正式语调，并严格按照上述格式输出。"""
                        
                        completion = client.chat.completions.create(
                            model=settings.ai_model,
                            messages=[
                                {"role": "system", "content": "You are a professional academic translator specializing in astrophysics and scientific papers."},
                                {"role": "user", "content": translation_prompt}
                            ],
                            temperature=0.3,
                            timeout=30
                        )
                        
                        translated_summary = completion.choices[0].message.content.strip()
                        p['ai_summary'] = translated_summary
                        print(f"    ✅ 已翻译 {p.get('arxiv_id', '')} 的摘要")
                        
        except Exception as e:
            print(f"    ⚠ 翻译过程中出现错误: {e}")

    # 保存 AI 筛选结果（包含翻译后的内容）
    print("💾 保存 AI 筛选结果")
    try:
        import json
        from datetime import datetime
        os.makedirs(settings.csv_dir, exist_ok=True)
        ai_result_file = os.path.join(settings.csv_dir, f"ai_filter_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(ai_result_file, "w", encoding="utf-8") as f:
            json.dump(ai_res, f, ensure_ascii=False, indent=2)
        print(f"  ✅ AI 筛选结果已保存到: {ai_result_file}")
    except Exception as e:
        print(f"  ❌ AI 筛选结果保存失败: {e}")

    # 直接使用AI筛选结果（现在包含完整信息）
    print("[info] 使用AI筛选结果生成邮件...")
    papers_with_brief = ai_res

    # 组织 HTML 邮件内容
    blocks = []
    
    # AI 筛选结果部分（包含brief）
    for qid, picks in papers_with_brief.items():
        items = []
        for p in picks:
            # 从rows中找到对应的论文信息
            arxiv_id = p.get('arxiv_id', '')
            original_paper = None
            for paper in rows:
                paper_id = paper.get('arxiv_id', '')
                if (paper_id == arxiv_id or 
                    paper_id.startswith(arxiv_id + 'v') or 
                    arxiv_id.startswith(paper_id.replace('v1', '').replace('v2', '').replace('v3', ''))):
                    original_paper = paper
                    break
            
            # 获取AI生成的摘要并格式化
            ai_summary = p.get('ai_summary', 'AI Summary generation failed')
            
            # 格式化AI摘要，将标签加粗并分段
            formatted_summary = ai_summary
            
            # 检查是否包含结构化标签
            if settings.translate_to_chinese:
                # 中文模式:检查中文标签（包括全角和半角冒号）
                structure_tags = ['背景:', '背景:', '**背景**:', '**背景**:', '方法:', '方法:', '**方法**:', '**方法**:', '结果:', '结果:', '**结果**:', '**结果**:', '结论:', '结论:', '**结论**:', '**结论**:']
            else:
                # 英文模式:检查英文标签
                structure_tags = ['Background:', '**Background**:', 'Method:', '**Method**:', 'Results:', '**Results**:', 'Conclusion:', '**Conclusion**:']
            
            has_structure = any(tag in formatted_summary for tag in structure_tags)
            
            # 如果包含"摘要:"前缀，移除它
            if settings.translate_to_chinese and '摘要:' in formatted_summary:
                formatted_summary = formatted_summary.replace('摘要:', '').strip()
            
            if has_structure:
                # 导入正则表达式模块
                import re
                
                if settings.translate_to_chinese:
                    # 中文模式:使用正则表达式处理所有标签格式
                    
                    # 先清理已存在的HTML标签和Markdown标记，然后重新格式化
                    formatted_summary = re.sub(r'<[^>]*>', '', formatted_summary)  # 移除所有HTML标签
                    formatted_summary = re.sub(r'\*\*', '', formatted_summary)  # 移除所有Markdown标记
                    
                    # 处理所有标签格式（包括全角和半角冒号）
                    # 第一个标签（背景）不添加换行，其他标签添加换行
                    formatted_summary = re.sub(r'\s*背景[::]', r'<strong>背景:</strong>', formatted_summary)
                    formatted_summary = re.sub(r'\s*方法[::]', r'<br><strong>方法:</strong>', formatted_summary)
                    formatted_summary = re.sub(r'\s*结果[::]', r'<br><strong>结果:</strong>', formatted_summary)
                    formatted_summary = re.sub(r'\s*结论[::]', r'<br><strong>结论:</strong>', formatted_summary)
                else:
                    # 英文模式:使用正则表达式处理所有标签格式
                    
                    # 先清理已存在的HTML标签和Markdown标记，然后重新格式化
                    formatted_summary = re.sub(r'<[^>]*>', '', formatted_summary)  # 移除所有HTML标签
                    formatted_summary = re.sub(r'\*\*', '', formatted_summary)  # 移除所有Markdown标记
                    
                    # 处理所有标签格式
                    # 第一个标签（Background）不添加换行，其他标签添加换行
                    formatted_summary = re.sub(r'\s*Background:', r'<strong>Background:</strong>', formatted_summary)
                    formatted_summary = re.sub(r'\s*Method:', r'<br><strong>Method:</strong>', formatted_summary)
                    formatted_summary = re.sub(r'\s*Results:', r'<br><strong>Results:</strong>', formatted_summary)
                    formatted_summary = re.sub(r'\s*Conclusion:', r'<br><strong>Conclusion:</strong>', formatted_summary)
                
                # 移除开头的<br>标签
                if formatted_summary.startswith('<br>'):
                    formatted_summary = formatted_summary[4:]
            else:
                # 如果没有结构化标签，手动添加结构
                    # 尝试根据内容长度和关键词来分段
                    sentences = formatted_summary.split('. ')
                    if len(sentences) >= 4:
                        # 假设前1-2句是背景，第3句是方法，第4句是结果，最后是结论
                        background = '. '.join(sentences[:2]) + '.'
                        method = sentences[2] + '.'
                        results = sentences[3] + '.'
                        conclusion = '. '.join(sentences[4:]) if len(sentences) > 4 else ''
                        
                        if settings.translate_to_chinese:
                            formatted_summary = f"<strong>背景:</strong> {background}<br><strong>方法:</strong> {method}<br><strong>结果:</strong> {results}"
                            if conclusion:
                                formatted_summary += f"<br><strong>结论:</strong> {conclusion}"
                        else:
                            formatted_summary = f"<strong>Background:</strong> {background}<br><strong>Method:</strong> {method}<br><strong>Results:</strong> {results}"
                            if conclusion:
                                formatted_summary += f"<br><strong>Conclusion:</strong> {conclusion}"
                    else:
                        # 如果句子太少，保持原样
                        if settings.translate_to_chinese:
                            formatted_summary = f"<strong>摘要:</strong> {formatted_summary}"
                        else:
                            formatted_summary = f"<strong>Summary:</strong> {formatted_summary}"
            
            # 根据翻译设置选择标签
            summary_label = "AI摘要:" if settings.translate_to_chinese else "AI Summary:"
            
            item_html = f"""<li><b><a href='https://arxiv.org/abs/{p.get("arxiv_id", "")}' target='_blank'>{p.get('arxiv_id','')}</a></b>: {p.get('title','')}<br/>
<div style='margin-top: 10px; padding: 10px; background: #f0f8ff; border-left: 3px solid #0066cc;'>
<strong>{summary_label}</strong><br/>{formatted_summary}</div></li>"""
            items.append(item_html)
        
        if not items:
            items = ["<li><i>No matches</i></li>"]
        
        blocks.append(f"<ul>{''.join(items)}</ul>")

    html = f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            h2 {{ color: #0066cc; border-bottom: 2px solid #0066cc; padding-bottom: 10px; }}
            h3 {{ color: #333; margin-top: 30px; }}
            ul {{ list-style-type: none; padding-left: 0; }}
            li {{ margin-bottom: 15px; padding: 10px; background: #f9f9f9; border-radius: 5px; }}
            a {{ color: #0066cc; text-decoration: none; }}
            a:hover {{ text-decoration: underline; }}
        </style>
    </head>
    <body>
        <h2>arXiv Daily Digest — {settings.category_name} — {header_day}</h2>
        <p>{"此邮件来自GitHub仓库:arxiv-daily-digest, 每天为您推送感兴趣的论文。" if settings.translate_to_chinese else "This email is from the GitHub repository: arxiv-daily-digest, which brings you papers of interest every day."}</p>
        
        {''.join(blocks)}
        
        <hr style="margin: 30px 0; border: none; border-top: 1px solid #ddd;">
        <p style="color: #666; font-size: 12px;">
            {"邮件生成时间:" if settings.translate_to_chinese else "Email generated at:"} {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC+0')}<br>
            {"推荐论文:" if settings.translate_to_chinese else "Recommended papers:"} {sum(len(picks) for picks in papers_with_brief.values())} {"篇" if settings.translate_to_chinese else "papers"}
        </p>
    </body>
    </html>
    """

    subject = f"[arXiv Daily] {settings.category_name} — {header_day}"

    send_mail(
        smtp_host=settings.smtp_host, smtp_port=settings.smtp_port,
        user=settings.smtp_user, password=settings.smtp_pass,
        mail_from=settings.mail_from, mail_to=settings.mail_to,
        subject=subject, html=html, attachments=[]  # 移除CSV附件
    )
    print("[ok] 邮件已发送")

    # 移除状态文件更新，因为没什么用
    # state["last_sent_day"] = header_day
    # state["last_count"] = len(rows)
    # save_state(settings.state_db, state)


if __name__ == "__main__":
    main() 
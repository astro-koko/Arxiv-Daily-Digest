# arXiv Daily Digest

一个智能的arXiv论文筛选和摘要系统，自动将天体物理学研究推荐发送到您的邮箱。

## 🚀 功能特性

- **AI论文筛选**: 使用OpenAI API智能筛选相关论文
- **自动摘要生成**: 生成结构化的4部分论文摘要
- **邮件推送**: 自动发送格式化的邮件报告
- **后台监控**: 自动化的后台运行和监控系统

## 🛠️ 快速开始

### 1. 安装环境

```bash
# 克隆项目
git clone <repository-url>
cd ArxivAgent

# 使用conda安装（推荐）
conda env create -f environment.yml
conda activate arxivdaily

# 或使用pip安装
pip install -r requirements.txt
```

### 2. 配置

编辑 `.env` 文件，配置您的API密钥和邮件设置
编辑 `user_prompts.yml` 文件，设置您感兴趣的论文主题

### 3. 运行

```bash
cd arxiv-daily-digest

# 执行后台监控脚本
./start_monitor_background.sh start
# 查看帮助
./start_monitor_background.sh help
```

## 📁 项目结构

```
arxiv-daily-digest/
├── main.py              # 主程序
├── arxiv_monitor.py     # 后台监控
├── ai_rank.py           # AI筛选
├── prompts.yml          # AI筛选配置
├── .env                 # 环境配置
├── data/                # 爬取的arXiv数据文件
└── logs/                # 日志文件
```

## 📊 输出示例

生成的邮件包含：
- 筛选出的相关论文
- 结构化的AI摘要（背景/方法/结果/结论）
- 论文链接和元数据

## 📞 联系方式

- 邮箱: clxu@nao.cas.cn
- 提交Issue获取帮助

## 🔮 未来计划

我们计划将系统打包成Docker容器并部署为公共服务，允许用户提供邮箱和研究兴趣来接收个性化的论文推荐。

---

[English Version](README.md) | [中文版本](README_CN.md) 
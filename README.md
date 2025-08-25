# arXiv Daily Digest

An intelligent arXiv paper filtering and summarization system that automatically delivers astrophysics research recommendations to your email

[English Version](README.md) | [中文版本](README_CN.md)

## 🚀 Features

- **AI-Powered Paper Filtering**: Intelligent relevance assessment and filtering using OpenAI API
- **Automated Summary Generation**: Structured paper abstracts with 4-part format
- **Email Delivery**: Automated formatted email reports
- **Background Monitoring**: Automated background monitoring system

## 🛠️ Quick Start

### 1. Install Environment

```bash
# Clone the repository
git clone <repository-url>
cd ArxivAgent

# Install using conda (recommended)
conda env create -f environment.yml
conda activate arxivdaily

# Or install using pip
pip install -r requirements.txt
```

### 2. Configuration

Edit `.env` file with your API keys and email settings
Edit `user_prompts.yml` with your interested paper topics


### 3. Run

```bash
cd scripts

# Execute background monitoring script
./start_monitor_background.sh start
# View help
./start_monitor_background.sh help
```

## 📁 Project Structure

```
arxiv-daily-digest/
├── main.py              # Main program
├── arxiv_monitor.py     # Background monitoring
├── ai_rank.py           # AI filtering
├── prompts.yml          # AI filtering configuration
├── .env                 # Environment configuration
├── data/                # Scraped arXiv data files
└── logs/                # Log files
```

## 📊 Output Example

Generated emails include:
- Filtered relevant papers
- Structured AI summaries (Background/Methods/Results/Conclusions)
- Paper links and metadata

## 📞 Contact

- Email: clxu@nao.cas.cn
- Submit Issues for help 


## 🔮 Future Plans
We plan to package the system into a Docker container and deploy a public service, allowing users to provide their email and research interests to receive personalized paper recommendations.

---


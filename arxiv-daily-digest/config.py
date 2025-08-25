from pydantic import BaseModel, Field, HttpUrl
from dotenv import load_dotenv
import os


class Settings(BaseModel):
    # 移除时区设置，使用系统默认时区
    arxiv_new_url: HttpUrl = Field(alias="ARXIV_NEW_URL")
    category_name: str = Field(default="astro-ph", alias="CATEGORY_NAME")

    ai_api_base: HttpUrl = Field(alias="AI_API_BASE")
    ai_api_key: str = Field(alias="AI_API_KEY")
    ai_model: str = Field(alias="AI_MODEL")

    smtp_host: str = Field(alias="SMTP_HOST")
    smtp_port: int = Field(alias="SMTP_PORT")
    smtp_user: str = Field(alias="SMTP_USER")
    smtp_pass: str = Field(alias="SMTP_PASS")
    mail_from: str = Field(alias="MAIL_FROM")
    mail_to: str = Field(alias="MAIL_TO")

    max_ids: int = Field(default=500, alias="MAX_IDS")
    csv_dir: str = Field(default="./data", alias="CSV_DIR")
    state_db: str = Field(default="./data/state.json", alias="STATE_DB")
    translate_to_chinese: bool = Field(default=True, alias="TRANSLATE_TO_CHINESE")


def load_settings() -> Settings:
    load_dotenv(override=True)  # 添加override=True，让.env文件覆盖系统环境变量
    return Settings(
        **{k: v for k, v in os.environ.items() if k}
    ) 
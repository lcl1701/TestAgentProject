"""
应用配置模块
支持通过 .env 文件或环境变量配置
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """应用全局配置"""

    # 基础配置
    APP_NAME: str = "软件测试AI智能体"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # 服务配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # 大模型配置 - OpenAI
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    # 大模型配置 - 智谱AI (GLM)
    ZHIPU_API_KEY: Optional[str] = None
    ZHIPU_MODEL: str = "glm-4-flash"

    # 大模型配置 - 通义千问
    DASHSCOPE_API_KEY: Optional[str] = None
    DASHSCOPE_MODEL: str = "qwen-turbo"

    # 大模型配置 - DeepSeek
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_BASE_URL: Optional[str] = None
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # 大模型配置 - Ollama (本地部署)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"

    # 默认模型提供商
    DEFAULT_PROVIDER: str = "openai"  # openai / zhipu / dashscope / deepseek / ollama

    # Embedding 配置
    EMBEDDING_PROVIDER: str = "local"  # local / openai / dashscope
    EMBEDDING_MODEL: str = "shibing624/text2vec-base-chinese"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    DASHSCOPE_EMBEDDING_MODEL: str = "text-embedding-v3"

    # HuggingFace 镜像（国内访问加速）
    HF_ENDPOINT: Optional[str] = None

    # 向量数据库配置
    CHROMA_PERSIST_DIR: str = "./data/chroma_db"
    CHROMA_COLLECTION_NAME: str = "testing_knowledge_base"

    # RAG 配置
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K: int = 5

    # JWT 认证配置
    JWT_SECRET_KEY: str = "please-change-this-to-a-random-secret-key-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24小时

    # SQLite 数据库配置
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/app.db"

    # 文件上传配置
    UPLOAD_DIR: str = "./data/uploads"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: list = [".pdf", ".docx", ".doc", ".txt", ".md", ".xlsx", ".csv"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# 全局配置实例
settings = Settings()

# 设置 HuggingFace 镜像环境变量（需在模型加载前生效）
if settings.HF_ENDPOINT:
    os.environ["HF_ENDPOINT"] = settings.HF_ENDPOINT

# 确保必要目录存在
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.CHROMA_PERSIST_DIR).mkdir(parents=True, exist_ok=True)
Path("./data").mkdir(parents=True, exist_ok=True)

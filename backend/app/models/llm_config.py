"""
LLM 配置模型
支持前端动态切换模型提供商、URL 和令牌
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.models.database import Base


class LLMConfig(Base):
    """LLM 提供商配置表"""
    __tablename__ = "llm_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String(50), nullable=False, unique=True, comment="提供商标识: openai/zhipu/dashscope/deepseek/ollama")
    display_name = Column(String(100), nullable=False, comment="显示名称")
    base_url = Column(String(500), default="", comment="API Base URL")
    api_key = Column(String(500), default="", comment="API Key")
    model_name = Column(String(200), default="", comment="模型名称")
    is_active = Column(Boolean, default=False, comment="是否为当前激活的提供商")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

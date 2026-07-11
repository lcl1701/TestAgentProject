"""
知识库文档管理 ORM 模型
追踪已入库文档的元信息，支持去重和管理
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


class KnowledgeDocument(Base):
    """知识库文档记录"""
    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    collection_name: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True, default="testing_knowledge_base"
    )
    source: Mapped[str] = mapped_column(String(500), nullable=False)  # 文件名
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 扩展名
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    file_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)  # MD5
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    file_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 字节
    uploaded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

"""
AI 生成记录 ORM 模型
测试用例生成记录、缺陷分析记录、测试报告记录
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


class TestCaseRecord(Base):
    """测试用例生成记录"""
    __tablename__ = "test_case_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    requirement: Mapped[str] = mapped_column(Text, nullable=False)
    test_type: Mapped[str] = mapped_column(String(50), nullable=False, default="functional")
    module: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    count: Mapped[int] = mapped_column(Integer, default=5)
    total_generated: Mapped[int] = mapped_column(Integer, default=0)
    result_json: Mapped[str] = mapped_column(Text, default="[]")  # JSON 数组，存储生成的用例
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )


class DefectAnalysisRecord(Base):
    """缺陷分析记录"""
    __tablename__ = "defect_analysis_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    defect_description: Mapped[str] = mapped_column(Text, nullable=False)
    logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    environment: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    analysis_type: Mapped[str] = mapped_column(String(50), default="root_cause")
    result_json: Mapped[str] = mapped_column(Text, default="{}")  # JSON 对象，存储分析结果
    severity: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )


class ReportRecord(Base):
    """测试报告记录"""
    __tablename__ = "report_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    project_name: Mapped[str] = mapped_column(String(100), nullable=False)
    report_type: Mapped[str] = mapped_column(String(50), default="summary")
    report_content: Mapped[str] = mapped_column(Text, default="")  # Markdown 报告正文
    report_data_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON 结构化数据
    executive_summary: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    quality_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

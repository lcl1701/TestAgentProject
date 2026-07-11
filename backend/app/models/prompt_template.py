"""
提示词模板模型
支持前端可视化编辑各测试模块的提示词
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.models.database import Base
from app.prompts.testing_prompts import PROMPT_TEMPLATE_MAP, PROMPT_VARS_MAP


# 默认提示词模块类型（覆盖全部测试 + 缺陷分析 + 报告生成）
DEFAULT_MODULE_TYPES = [
    {
        "module_type": "functional",
        "display_name": "功能测试",
        "description": "验证软件功能是否符合需求规格说明，覆盖正向/反向/边界场景",
        "prompt_vars": PROMPT_VARS_MAP["functional"],
    },
    {
        "module_type": "api",
        "display_name": "接口测试",
        "description": "验证 API 接口的请求参数、响应状态码、数据一致性、安全权限等",
        "prompt_vars": PROMPT_VARS_MAP["api"],
    },
    {
        "module_type": "api_automation",
        "display_name": "接口自动化",
        "description": "生成基于 pytest + requests 的可执行接口自动化测试脚本",
        "prompt_vars": PROMPT_VARS_MAP["api_automation"],
    },
    {
        "module_type": "ui_automation",
        "display_name": "UI自动化",
        "description": "生成基于 pytest + Playwright 的可执行 UI 自动化测试脚本（POM 模式）",
        "prompt_vars": PROMPT_VARS_MAP["ui_automation"],
    },
    {
        "module_type": "performance",
        "display_name": "性能测试",
        "description": "设计负载/压力/稳定性/峰值/并发等性能测试方案，含监控指标和通过标准",
        "prompt_vars": PROMPT_VARS_MAP["performance"],
    },
    {
        "module_type": "security",
        "display_name": "安全测试",
        "description": "基于 OWASP Top 10 检测注入、XSS、CSRF、越权访问等安全漏洞",
        "prompt_vars": PROMPT_VARS_MAP["security"],
    },
    {
        "module_type": "compatibility",
        "display_name": "兼容性测试",
        "description": "验证软件在不同浏览器、设备、操作系统、分辨率下的兼容性表现",
        "prompt_vars": PROMPT_VARS_MAP["compatibility"],
    },
    {
        "module_type": "defect_analysis",
        "display_name": "缺陷分析",
        "description": "对缺陷进行根因分析、影响评估和修复建议，支持多维度深度分析",
        "prompt_vars": PROMPT_VARS_MAP["defect_analysis"],
    },
    {
        "module_type": "report_generation",
        "display_name": "报告生成",
        "description": "基于测试数据生成专业测试报告，支持总结/日报/周报/终报多种类型",
        "prompt_vars": PROMPT_VARS_MAP["report_generation"],
    },
]


class PromptTemplate(Base):
    """提示词模板表"""
    __tablename__ = "prompt_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    module_type = Column(String(50), nullable=False, unique=True, comment="模块类型: functional/api/api_automation/ui_automation/performance/security/compatibility/defect_analysis/report_generation")
    display_name = Column(String(100), nullable=False, comment="显示名称")
    description = Column(Text, default="", comment="模块描述")
    prompt_content = Column(Text, nullable=False, comment="提示词模板内容")
    prompt_vars = Column(Text, default="", comment="可用变量列表，JSON数组格式")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

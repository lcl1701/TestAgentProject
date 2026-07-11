"""
Pydantic 数据模型定义
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum
from datetime import datetime


class ProviderEnum(str, Enum):
    """模型提供商枚举"""
    OPENAI = "openai"
    ZHIPU = "zhipu"
    DASHSCOPE = "dashscope"
    DEEPSEEK = "deepseek"
    OLLAMA = "ollama"


# ========== 对话相关 ==========

class ChatRequest(BaseModel):
    """对话请求"""
    message: str = Field(..., description="用户消息", min_length=1)
    provider: Optional[ProviderEnum] = Field(None, description="模型提供商")
    session_id: Optional[str] = Field(None, description="会话ID")
    use_rag: bool = Field(True, description="是否启用RAG知识库检索")
    collection_name: Optional[str] = Field(None, description="目标向量集合")
    search_mode: str = Field("similarity", description="检索模式: similarity/mmr")


class ChatResponse(BaseModel):
    """对话响应"""
    response: str
    sources: Optional[List[str]] = None
    session_id: str


# ========== 测试用例相关 ==========

class TestCaseRequest(BaseModel):
    """测试用例生成请求"""
    requirement: str = Field(..., description="需求描述或功能点", min_length=1)
    test_type: str = Field("functional", description="测试类型: functional/api/performance/security")
    priority: str = Field("medium", description="优先级: high/medium/low")
    module: Optional[str] = Field(None, description="所属模块名称")
    provider: Optional[ProviderEnum] = None
    count: int = Field(5, description="生成用例数量", ge=1, le=200)


class TestCaseItem(BaseModel):
    """单条测试用例"""
    id: str
    title: str
    precondition: str
    steps: List[str]
    expected_result: str
    priority: str
    test_type: str

    model_config = {"extra": "allow"}


class TestCaseResponse(BaseModel):
    """测试用例生成响应"""
    test_cases: List[TestCaseItem]
    total: int
    module: Optional[str] = None


# ========== 缺陷分析相关 ==========

class DefectAnalysisRequest(BaseModel):
    """缺陷分析请求"""
    defect_description: str = Field(..., description="缺陷描述", min_length=1)
    logs: Optional[str] = Field(None, description="相关日志信息")
    environment: Optional[str] = Field(None, description="测试环境信息")
    analysis_type: str = Field("root_cause", description="分析类型: root_cause/impact/suggestion")
    provider: Optional[ProviderEnum] = None


class DefectAnalysisResponse(BaseModel):
    """缺陷分析响应"""
    analysis: str
    root_cause: Optional[str] = None
    severity: Optional[str] = None
    confidence: Optional[str] = None
    impact_scope: Optional[str] = None
    suggestions: List[str] = []
    prevention_measures: Optional[List[str]] = None
    related_cases: Optional[List[str]] = None
    similar_defect_patterns: Optional[str] = None

    model_config = {"extra": "allow"}


# ========== 测试报告相关 ==========

class ReportRequest(BaseModel):
    """测试报告生成请求"""
    project_name: str = Field(..., description="项目名称")
    test_summary: str = Field(..., description="测试概要/执行数据")
    report_type: str = Field("summary", description="报告类型: summary/daily/weekly/final")
    metrics: Optional[dict] = Field(None, description="测试指标数据")
    provider: Optional[ProviderEnum] = None


class ReportResponse(BaseModel):
    """测试报告响应"""
    report_content: str
    report_type: str
    generated_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    report_data: Optional[dict] = None

    model_config = {"extra": "allow"}


# ========== 知识库相关 ==========

class KnowledgeUploadResponse(BaseModel):
    """知识库上传响应"""
    filename: str
    chunks: int
    status: str
    message: str


class KnowledgeSearchRequest(BaseModel):
    """知识库检索请求"""
    query: str = Field(..., description="检索内容", min_length=1)
    top_k: int = Field(5, description="返回结果数量", ge=1, le=20)
    collection: Optional[str] = Field(None, description="目标集合名称")
    search_mode: str = Field("similarity", description="检索模式: similarity/mmr")
    filter_metadata: Optional[dict] = Field(None, description="元数据过滤条件")
    relevance_threshold: Optional[float] = Field(None, description="相关度阈值 (0-1)", ge=0, le=1)


class KnowledgeSearchResult(BaseModel):
    """知识库检索结果"""
    content: str
    source: str
    score: float
    metadata: Optional[dict] = None


# ========== LLM 配置相关 ==========

class LLMConfigItem(BaseModel):
    """LLM 提供商配置项"""
    id: Optional[int] = None
    provider: str
    display_name: str
    base_url: str = ""
    api_key: str = ""
    model_name: str = ""
    is_active: bool = False

    class Config:
        from_attributes = True


class LLMConfigListResponse(BaseModel):
    """LLM 配置列表响应"""
    configs: List[LLMConfigItem]
    active_provider: Optional[str] = None


class LLMConfigUpdate(BaseModel):
    """LLM 配置更新请求"""
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    model_name: Optional[str] = None


class LLMActivateRequest(BaseModel):
    """激活 LLM 提供商请求"""
    provider: str


# ========== 提示词模板相关 ==========

class PromptTemplateItem(BaseModel):
    """提示词模板项"""
    id: Optional[int] = None
    module_type: str
    display_name: str
    description: str = ""
    prompt_content: str
    prompt_vars: Optional[List[str]] = None
    is_active: bool = True

    class Config:
        from_attributes = True


class PromptTemplateListResponse(BaseModel):
    """提示词模板列表响应"""
    templates: List[PromptTemplateItem]


class PromptTemplateUpdate(BaseModel):
    """提示词模板更新请求"""
    display_name: Optional[str] = None
    description: Optional[str] = None
    prompt_content: Optional[str] = None
    is_active: Optional[bool] = None


class PromptTemplateCreate(BaseModel):
    """创建提示词模板请求"""
    module_type: str
    display_name: str
    description: str = ""
    prompt_content: str


# ========== 测试用例导出相关 ==========

class TestCaseExportRequest(BaseModel):
    """测试用例导出请求"""
    test_cases: List[dict]
    format: str = Field("json", description="导出格式: json/csv/excel")
    module: Optional[str] = None

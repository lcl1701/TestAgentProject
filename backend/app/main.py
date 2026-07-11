"""
FastAPI 应用主入口
"""
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from loguru import logger
from pathlib import Path

from app.config import settings
from app.models.database import init_db, close_db
from app.auth import get_current_user
from app.routers import chat, testcase, defect, report, knowledge, auth, llm_config, prompt


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")
    logger.info(f"📦 当前模型提供商: {settings.DEFAULT_PROVIDER}")
    await init_db()
    yield
    await close_db()
    logger.info("👋 应用正在关闭...")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="基于 LangChain + RAG 的软件测试领域 AI 智能体",
    lifespan=lifespan,
)

# CORS 配置 - 允许前端访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router, prefix="/api/auth", tags=["用户认证"])
app.include_router(chat.router, prefix="/api/chat", tags=["智能对话"],
                    dependencies=[Depends(get_current_user)])
app.include_router(testcase.router, prefix="/api/testcase", tags=["用例设计"],
                    dependencies=[Depends(get_current_user)])
app.include_router(defect.router, prefix="/api/defect", tags=["缺陷分析"],
                    dependencies=[Depends(get_current_user)])
app.include_router(report.router, prefix="/api/report", tags=["测试报告"],
                    dependencies=[Depends(get_current_user)])
app.include_router(knowledge.router, prefix="/api/knowledge", tags=["知识库管理"],
                    dependencies=[Depends(get_current_user)])
app.include_router(llm_config.router, prefix="/api/llm-config", tags=["LLM配置"],
                    dependencies=[Depends(get_current_user)])
app.include_router(prompt.router, prefix="/api/prompts", tags=["提示词管理"],
                    dependencies=[Depends(get_current_user)])


@app.get("/api/health")
async def health_check():
    """健康检查接口"""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "provider": settings.DEFAULT_PROVIDER,
    }


@app.get("/api/config/providers")
async def get_providers():
    """获取支持的模型提供商列表"""
    providers = []
    if settings.OPENAI_API_KEY:
        providers.append({"id": "openai", "name": "OpenAI", "model": settings.OPENAI_MODEL})
    if settings.ZHIPU_API_KEY:
        providers.append({"id": "zhipu", "name": "智谱AI", "model": settings.ZHIPU_MODEL})
    if settings.DASHSCOPE_API_KEY:
        providers.append({"id": "dashscope", "name": "通义千问", "model": settings.DASHSCOPE_MODEL})
    if settings.DEEPSEEK_API_KEY:
        providers.append({"id": "deepseek", "name": "DeepSeek", "model": settings.DEEPSEEK_MODEL})
    providers.append({"id": "ollama", "name": "Ollama (本地)", "model": settings.OLLAMA_MODEL})
    return {"providers": providers, "default": settings.DEFAULT_PROVIDER}

"""
LLM 配置管理路由
支持前端动态切换模型提供商、修改 URL 和令牌
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from loguru import logger

from app.models.database import get_db
from app.models.llm_config import LLMConfig
from app.models.schemas import (
    LLMConfigItem,
    LLMConfigListResponse,
    LLMConfigUpdate,
    LLMActivateRequest,
)
from app.config import settings

router = APIRouter()


@router.get("", response_model=LLMConfigListResponse)
async def list_llm_configs(db: AsyncSession = Depends(get_db)):
    """获取所有 LLM 提供商配置"""
    result = await db.execute(select(LLMConfig).order_by(LLMConfig.id))
    configs = result.scalars().all()

    # 如果数据库为空，从 .env 配置初始化
    if not configs:
        configs = await _init_from_env(db)

    config_items = [LLMConfigItem.model_validate(c) for c in configs]
    active = next((c.provider for c in configs if c.is_active), None)

    return LLMConfigListResponse(configs=config_items, active_provider=active)


@router.put("/{provider}", response_model=LLMConfigItem)
async def update_llm_config(
    provider: str,
    data: LLMConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新指定提供商的配置（URL、API Key、模型名称）"""
    result = await db.execute(select(LLMConfig).where(LLMConfig.provider == provider))
    config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail=f"提供商 {provider} 不存在")

    if data.base_url is not None:
        config.base_url = data.base_url
    if data.api_key is not None:
        config.api_key = data.api_key
    if data.model_name is not None:
        config.model_name = data.model_name

    await db.flush()
    await db.refresh(config)
    logger.info(f"LLM 配置已更新: {provider}")

    return LLMConfigItem.model_validate(config)


@router.post("/activate")
async def activate_provider(
    data: LLMActivateRequest,
    db: AsyncSession = Depends(get_db),
):
    """激活指定的模型提供商"""
    result = await db.execute(select(LLMConfig).where(LLMConfig.provider == data.provider))
    config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail=f"提供商 {data.provider} 不存在")

    # 先将所有提供商设为非激活
    await db.execute(update(LLMConfig).values(is_active=False))
    # 激活目标提供商
    config.is_active = True

    await db.flush()
    logger.info(f"已激活模型提供商: {data.provider}")

    return {"message": f"已激活 {config.display_name}", "provider": data.provider}


async def _init_from_env(db: AsyncSession):
    """从 .env 配置初始化 LLM 配置到数据库"""
    defaults = [
        {
            "provider": "openai",
            "display_name": "OpenAI",
            "base_url": settings.OPENAI_BASE_URL or "https://api.openai.com/v1",
            "api_key": settings.OPENAI_API_KEY or "",
            "model_name": settings.OPENAI_MODEL,
            "is_active": settings.DEFAULT_PROVIDER == "openai",
        },
        {
            "provider": "zhipu",
            "display_name": "智谱AI",
            "base_url": "https://open.bigmodel.cn/api/paas/v4/",
            "api_key": settings.ZHIPU_API_KEY or "",
            "model_name": settings.ZHIPU_MODEL,
            "is_active": settings.DEFAULT_PROVIDER == "zhipu",
        },
        {
            "provider": "dashscope",
            "display_name": "通义千问",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": settings.DASHSCOPE_API_KEY or "",
            "model_name": settings.DASHSCOPE_MODEL,
            "is_active": settings.DEFAULT_PROVIDER == "dashscope",
        },
        {
            "provider": "deepseek",
            "display_name": "DeepSeek",
            "base_url": settings.DEEPSEEK_BASE_URL or "https://api.deepseek.com",
            "api_key": settings.DEEPSEEK_API_KEY or "",
            "model_name": settings.DEEPSEEK_MODEL,
            "is_active": settings.DEFAULT_PROVIDER == "deepseek",
        },
        {
            "provider": "ollama",
            "display_name": "Ollama (本地)",
            "base_url": settings.OLLAMA_BASE_URL,
            "api_key": "",
            "model_name": settings.OLLAMA_MODEL,
            "is_active": settings.DEFAULT_PROVIDER == "ollama",
        },
    ]

    configs = []
    for d in defaults:
        config = LLMConfig(**d)
        db.add(config)
        configs.append(config)

    await db.flush()
    for c in configs:
        await db.refresh(c)

    logger.info(f"已从 .env 初始化 {len(configs)} 条 LLM 配置到数据库")
    return configs

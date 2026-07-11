"""
提示词模板管理路由
支持前端可视化编辑各测试模块的提示词
"""
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from app.models.database import get_db
from app.models.prompt_template import PromptTemplate, DEFAULT_MODULE_TYPES
from app.models.schemas import (
    PromptTemplateItem,
    PromptTemplateListResponse,
    PromptTemplateUpdate,
    PromptTemplateCreate,
)
from app.prompts.testing_prompts import (
    PROMPT_TEMPLATE_MAP,
    PROMPT_VARS_MAP,
    TESTCASE_GENERATION_PROMPT,
)

router = APIRouter()


def _get_default_prompt(module_type: str) -> str:
    """获取指定模块类型的默认提示词"""
    return PROMPT_TEMPLATE_MAP.get(module_type, TESTCASE_GENERATION_PROMPT)


def _get_default_vars(module_type: str) -> list:
    """获取指定模块类型的默认变量列表"""
    return PROMPT_VARS_MAP.get(module_type, PROMPT_VARS_MAP["functional"])


def _serialize_template(template: PromptTemplate) -> PromptTemplateItem:
    """将数据库模型序列化为响应模型，自动填充 prompt_vars"""
    # 预处理 prompt_vars：数据库中存储为 JSON 字符串，可能为空
    raw_vars = template.prompt_vars
    parsed_vars = None
    if raw_vars and raw_vars.strip():
        try:
            parsed_vars = json.loads(raw_vars)
        except (json.JSONDecodeError, TypeError):
            parsed_vars = None

    # 如果解析失败或为空，使用默认变量列表
    if parsed_vars is None:
        parsed_vars = _get_default_vars(template.module_type)

    # 先清空 prompt_vars 避免 Pydantic 校验失败，再手动赋值
    item = PromptTemplateItem.model_validate({
        "id": template.id,
        "module_type": template.module_type,
        "display_name": template.display_name,
        "description": template.description or "",
        "prompt_content": template.prompt_content,
        "prompt_vars": parsed_vars,
        "is_active": template.is_active,
    })
    return item


@router.get("", response_model=PromptTemplateListResponse)
async def list_prompt_templates(db: AsyncSession = Depends(get_db)):
    """获取所有提示词模板"""
    result = await db.execute(select(PromptTemplate).order_by(PromptTemplate.id))
    templates = result.scalars().all()

    # 如果数据库为空，初始化全部默认模板
    if not templates:
        templates = await _init_defaults(db)
    else:
        # 检查是否有新增的模块类型需要补种（如从旧版本升级）
        templates = await _seed_missing_modules(db, templates)

    items = [_serialize_template(t) for t in templates]
    return PromptTemplateListResponse(templates=items)


@router.get("/{module_type}", response_model=PromptTemplateItem)
async def get_prompt_template(
    module_type: str,
    db: AsyncSession = Depends(get_db),
):
    """获取指定模块的提示词模板"""
    result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.module_type == module_type)
    )
    template = result.scalar_one_or_none()

    if not template:
        raise HTTPException(status_code=404, detail=f"模块 {module_type} 的提示词模板不存在")

    return _serialize_template(template)


@router.put("/{module_type}", response_model=PromptTemplateItem)
async def update_prompt_template(
    module_type: str,
    data: PromptTemplateUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新指定模块的提示词模板"""
    result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.module_type == module_type)
    )
    template = result.scalar_one_or_none()

    if not template:
        raise HTTPException(status_code=404, detail=f"模块 {module_type} 的提示词模板不存在")

    if data.display_name is not None:
        template.display_name = data.display_name
    if data.description is not None:
        template.description = data.description
    if data.prompt_content is not None:
        template.prompt_content = data.prompt_content
    if data.is_active is not None:
        template.is_active = data.is_active

    await db.flush()
    await db.refresh(template)
    logger.info(f"提示词模板已更新: {module_type}")

    return _serialize_template(template)


@router.post("", response_model=PromptTemplateItem, status_code=201)
async def create_prompt_template(
    data: PromptTemplateCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建新的提示词模板"""
    # 检查是否已存在
    existing = await db.execute(
        select(PromptTemplate).where(PromptTemplate.module_type == data.module_type)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail=f"模块 {data.module_type} 的提示词模板已存在，请使用 PUT 更新",
        )

    # 设置默认变量
    default_vars = _get_default_vars(data.module_type)

    template = PromptTemplate(
        module_type=data.module_type,
        display_name=data.display_name,
        description=data.description,
        prompt_content=data.prompt_content,
        prompt_vars=json.dumps(default_vars),
    )
    db.add(template)
    await db.flush()
    await db.refresh(template)
    logger.info(f"提示词模板已创建: {data.module_type}")

    return _serialize_template(template)


@router.delete("/{module_type}")
async def delete_prompt_template(
    module_type: str,
    db: AsyncSession = Depends(get_db),
):
    """删除指定的提示词模板"""
    result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.module_type == module_type)
    )
    template = result.scalar_one_or_none()

    if not template:
        raise HTTPException(status_code=404, detail=f"模块 {module_type} 的提示词模板不存在")

    await db.delete(template)
    await db.flush()
    logger.info(f"提示词模板已删除: {module_type}")

    return {"message": f"已删除 {module_type} 的提示词模板"}


@router.post("/reset/{module_type}", response_model=PromptTemplateItem)
async def reset_prompt_template(
    module_type: str,
    db: AsyncSession = Depends(get_db),
):
    """重置指定模块的提示词为默认值"""
    result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.module_type == module_type)
    )
    template = result.scalar_one_or_none()

    if not template:
        raise HTTPException(status_code=404, detail=f"模块 {module_type} 的提示词模板不存在")

    template.prompt_content = _get_default_prompt(module_type)
    template.prompt_vars = json.dumps(_get_default_vars(module_type))

    await db.flush()
    await db.refresh(template)
    logger.info(f"提示词模板已重置为默认: {module_type}")

    return _serialize_template(template)


async def _init_defaults(db: AsyncSession):
    """初始化默认提示词模板"""
    templates = []
    for module in DEFAULT_MODULE_TYPES:
        mt = module["module_type"]
        prompt_content = _get_default_prompt(mt)
        prompt_vars = json.dumps(module.get("prompt_vars", _get_default_vars(mt)))

        template = PromptTemplate(
            module_type=mt,
            display_name=module["display_name"],
            description=module["description"],
            prompt_content=prompt_content,
            prompt_vars=prompt_vars,
            is_active=True,
        )
        db.add(template)
        templates.append(template)

    await db.flush()
    for t in templates:
        await db.refresh(t)

    logger.info(f"已初始化 {len(templates)} 条默认提示词模板")
    return templates


async def _seed_missing_modules(db: AsyncSession, existing_templates: list):
    """补种数据库中缺失的模块类型（用于版本升级时新增的模块）"""
    existing_types = {t.module_type for t in existing_templates}
    missing = [m for m in DEFAULT_MODULE_TYPES if m["module_type"] not in existing_types]

    if not missing:
        return existing_templates

    added = []
    for module in missing:
        mt = module["module_type"]
        prompt_content = _get_default_prompt(mt)
        prompt_vars = json.dumps(module.get("prompt_vars", _get_default_vars(mt)))

        template = PromptTemplate(
            module_type=mt,
            display_name=module["display_name"],
            description=module["description"],
            prompt_content=prompt_content,
            prompt_vars=prompt_vars,
            is_active=True,
        )
        db.add(template)
        added.append(template)

    await db.flush()
    for t in added:
        await db.refresh(t)

    logger.info(f"已补种 {len(added)} 条缺失的提示词模板: {[t.module_type for t in added]}")
    return list(existing_templates) + added

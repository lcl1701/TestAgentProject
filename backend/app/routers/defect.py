"""
缺陷分析路由
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from loguru import logger
import json

from app.models.database import get_db
from app.models.llm_config import LLMConfig
from app.models.prompt_template import PromptTemplate
from app.models.schemas import DefectAnalysisRequest, DefectAnalysisResponse
from app.models.records import DefectAnalysisRecord
from app.models.llm import LLMProvider
from app.auth import get_current_user_optional
from app.models.user import User
from app.agents.defect_agent import DefectAgent

router = APIRouter()


async def _get_llm_and_prompt(db: AsyncSession, streaming: bool = False):
    """从数据库获取激活的 LLM 配置和缺陷分析提示词模板"""
    llm = None
    prompt_template = None

    # 获取激活的 LLM 配置
    result = await db.execute(select(LLMConfig).where(LLMConfig.is_active == True))
    active_config = result.scalar_one_or_none()

    if active_config:
        try:
            llm = LLMProvider.create_with_config(
                provider=active_config.provider,
                base_url=active_config.base_url,
                api_key=active_config.api_key,
                model_name=active_config.model_name,
                temperature=0.3,
                streaming=streaming,
            )
        except Exception as e:
            logger.warning(f"从数据库创建 LLM 失败，回退到默认配置: {e}")
            llm = None

    # 获取缺陷分析模块的提示词模板
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.module_type == "defect_analysis",
            PromptTemplate.is_active == True,
        )
    )
    prompt_record = result.scalar_one_or_none()
    if prompt_record:
        prompt_template = prompt_record.prompt_content

    return llm, prompt_template


@router.post("/analyze", response_model=DefectAnalysisResponse)
async def analyze_defect(
    request: DefectAnalysisRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    缺陷智能分析
    支持根因分析、影响评估和修复建议，自动保存分析记录
    """
    provider = request.provider.value if request.provider else None
    logger.info(f"缺陷分析请求 - 类型: {request.analysis_type}")

    # 从数据库获取 LLM 和提示词
    llm, prompt_template = await _get_llm_and_prompt(db)

    try:
        result = DefectAgent.analyze(
            defect_description=request.defect_description,
            logs=request.logs,
            environment=request.environment,
            analysis_type=request.analysis_type,
            provider=provider,
            prompt_template=prompt_template,
            llm=llm,
        )
    except Exception as e:
        logger.error(f"缺陷分析失败: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"LLM 调用失败，请检查模型配置: {e}",
        )

    # 保存分析记录
    record_id = None
    try:
        record = DefectAnalysisRecord(
            user_id=current_user.id if current_user else None,
            defect_description=request.defect_description,
            logs=request.logs,
            environment=request.environment,
            analysis_type=request.analysis_type,
            result_json=json.dumps(result, ensure_ascii=False),
            severity=result.get("severity"),
            root_cause=result.get("root_cause"),
            provider=provider,
        )
        db.add(record)
        await db.flush()
        record_id = record.id
        logger.info(f"缺陷分析记录已保存: ID={record_id}")
    except Exception as e:
        logger.warning(f"保存缺陷分析记录失败: {e}")

    # 双库联动：将缺陷分析结果向量化存入 ChromaDB
    try:
        from app.rag.dual_db import save_defect_to_vector
        save_defect_to_vector(
            defect_description=request.defect_description,
            analysis=result.get("analysis", ""),
            root_cause=result.get("root_cause", ""),
            severity=result.get("severity", ""),
            analysis_type=request.analysis_type,
            record_id=record_id,
        )
    except Exception as e:
        logger.warning(f"缺陷分析向量化失败: {e}")

    # 双库联动：搜索历史相似缺陷，注入到结果中
    try:
        from app.rag.dual_db import search_similar_defects
        similar = search_similar_defects(
            defect_description=request.defect_description,
            top_k=2,
        )
        if similar:
            similar_text = "\n\n".join([
                f"- 历史缺陷: {s['defect_description'][:100]} | 根因: {s['root_cause'][:80]}"
                for s in similar
            ])
            # 如果 result 中没有 similar_defect_patterns 字段，则注入
            if not result.get("similar_defect_patterns"):
                result["similar_defect_patterns"] = similar_text
    except Exception as e:
        logger.warning(f"搜索历史相似缺陷失败: {e}")

    return DefectAnalysisResponse(**result)


@router.get("/history")
async def get_defect_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    analysis_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """查询缺陷分析历史"""
    query = select(DefectAnalysisRecord)
    count_query = select(func.count(DefectAnalysisRecord.id))

    if current_user:
        query = query.where(DefectAnalysisRecord.user_id == current_user.id)
        count_query = count_query.where(DefectAnalysisRecord.user_id == current_user.id)

    if analysis_type:
        query = query.where(DefectAnalysisRecord.analysis_type == analysis_type)
        count_query = count_query.where(DefectAnalysisRecord.analysis_type == analysis_type)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(desc(DefectAnalysisRecord.created_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    records = result.scalars().all()

    return {
        "records": [
            {
                "id": r.id,
                "defect_description": r.defect_description[:150],
                "analysis_type": r.analysis_type,
                "severity": r.severity,
                "root_cause": r.root_cause[:100] if r.root_cause else None,
                "provider": r.provider,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/history/search")
async def search_defect_history(
    query: str = Query(..., description="搜索关键词/缺陷描述"),
    severity: Optional[str] = Query(None),
    top_k: int = Query(5, ge=1, le=20),
):
    """
    语义搜索历史缺陷模式
    通过向量相似度查找历史中相似的缺陷及其分析
    """
    try:
        from app.rag.dual_db import search_similar_defects
        results = search_similar_defects(
            defect_description=query,
            severity=severity or "",
            top_k=top_k,
        )
        return {"results": results, "total": len(results)}
    except Exception as e:
        logger.warning(f"历史缺陷语义搜索失败: {e}")
        return {"results": [], "total": 0}


@router.get("/history/{record_id}")
async def get_defect_record(
    record_id: int,
    db: AsyncSession = Depends(get_db),
):
    """获取单条缺陷分析记录详情"""
    result = await db.execute(
        select(DefectAnalysisRecord).where(DefectAnalysisRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        return {"error": "记录不存在"}

    try:
        analysis_result = json.loads(record.result_json) if record.result_json else {}
    except json.JSONDecodeError:
        analysis_result = {}

    return {
        "id": record.id,
        "defect_description": record.defect_description,
        "logs": record.logs,
        "environment": record.environment,
        "analysis_type": record.analysis_type,
        "result": analysis_result,
        "severity": record.severity,
        "root_cause": record.root_cause,
        "provider": record.provider,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.post("/analyze/stream")
async def analyze_defect_stream(request: DefectAnalysisRequest, db: AsyncSession = Depends(get_db)):
    """流式缺陷分析 (SSE)"""
    provider = request.provider.value if request.provider else None

    # 从数据库获取 LLM（streaming=True）和提示词
    llm, prompt_template = await _get_llm_and_prompt(db, streaming=True)

    async def event_generator():
        async for chunk in DefectAgent.analyze_stream(
            defect_description=request.defect_description,
            logs=request.logs,
            environment=request.environment,
            analysis_type=request.analysis_type,
            provider=provider,
            prompt_template=prompt_template,
            llm=llm,
        ):
            yield f"data: {json.dumps({'type': 'chunk', 'content': chunk}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )

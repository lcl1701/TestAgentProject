"""
测试报告生成路由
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
from app.models.schemas import ReportRequest, ReportResponse
from app.models.records import ReportRecord
from app.models.llm import LLMProvider
from app.auth import get_current_user_optional
from app.models.user import User
from app.agents.report_agent import ReportAgent

router = APIRouter()


async def _get_llm_and_prompt(db: AsyncSession, streaming: bool = False):
    """从数据库获取激活的 LLM 配置和报告生成提示词模板"""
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
                temperature=0.5,
                streaming=streaming,
            )
        except Exception as e:
            logger.warning(f"从数据库创建 LLM 失败，回退到默认配置: {e}")
            llm = None

    # 获取报告生成模块的提示词模板
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.module_type == "report_generation",
            PromptTemplate.is_active == True,
        )
    )
    prompt_record = result.scalar_one_or_none()
    if prompt_record:
        prompt_template = prompt_record.prompt_content

    return llm, prompt_template


@router.post("/generate", response_model=ReportResponse)
async def generate_report(
    request: ReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    生成测试报告
    支持测试总结、日报、周报、终报等多种类型，自动保存报告记录
    """
    provider = request.provider.value if request.provider else None
    logger.info(f"报告生成请求 - 项目: {request.project_name}, 类型: {request.report_type}")

    # 从数据库获取 LLM 和提示词
    llm, prompt_template = await _get_llm_and_prompt(db)

    try:
        result = ReportAgent.generate(
            project_name=request.project_name,
            test_summary=request.test_summary,
            report_type=request.report_type,
            metrics=request.metrics,
            provider=provider,
            prompt_template=prompt_template,
            llm=llm,
        )
    except Exception as e:
        logger.error(f"报告生成失败: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"LLM 调用失败，请检查模型配置: {e}",
        )

    # 保存报告记录
    try:
        report_data = result.get("report_data")
        quality_score = None
        executive_summary = None
        if report_data and isinstance(report_data, dict):
            qa = report_data.get("quality_assessment", {})
            quality_score = qa.get("score") if isinstance(qa, dict) else None
            executive_summary = report_data.get("executive_summary")

        record = ReportRecord(
            user_id=current_user.id if current_user else None,
            project_name=request.project_name,
            report_type=request.report_type,
            report_content=result.get("report_content", ""),
            report_data_json=json.dumps(report_data, ensure_ascii=False) if report_data else None,
            executive_summary=executive_summary,
            quality_score=quality_score,
            provider=provider,
        )
        db.add(record)
        logger.info(f"报告记录已保存: ID={record.id}, 项目={request.project_name}")
    except Exception as e:
        logger.warning(f"保存报告记录失败: {e}")

    return ReportResponse(**result)


@router.get("/history")
async def get_report_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    report_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """查询测试报告历史"""
    query = select(ReportRecord)
    count_query = select(func.count(ReportRecord.id))

    if current_user:
        query = query.where(ReportRecord.user_id == current_user.id)
        count_query = count_query.where(ReportRecord.user_id == current_user.id)

    if report_type:
        query = query.where(ReportRecord.report_type == report_type)
        count_query = count_query.where(ReportRecord.report_type == report_type)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(desc(ReportRecord.created_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    records = result.scalars().all()

    return {
        "records": [
            {
                "id": r.id,
                "project_name": r.project_name,
                "report_type": r.report_type,
                "executive_summary": r.executive_summary,
                "quality_score": r.quality_score,
                "provider": r.provider,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/history/{record_id}")
async def get_report_record(
    record_id: int,
    db: AsyncSession = Depends(get_db),
):
    """获取单条报告记录详情（含完整报告内容和结构化数据）"""
    result = await db.execute(
        select(ReportRecord).where(ReportRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        return {"error": "记录不存在"}

    report_data = None
    if record.report_data_json:
        try:
            report_data = json.loads(record.report_data_json)
        except json.JSONDecodeError:
            pass

    return {
        "id": record.id,
        "project_name": record.project_name,
        "report_type": record.report_type,
        "report_content": record.report_content,
        "report_data": report_data,
        "executive_summary": record.executive_summary,
        "quality_score": record.quality_score,
        "provider": record.provider,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.post("/generate/stream")
async def generate_report_stream(request: ReportRequest, db: AsyncSession = Depends(get_db)):
    """流式生成测试报告 (SSE)"""
    provider = request.provider.value if request.provider else None

    # 从数据库获取 LLM（streaming=True）和提示词
    llm, prompt_template = await _get_llm_and_prompt(db, streaming=True)

    async def event_generator():
        async for chunk in ReportAgent.generate_stream(
            project_name=request.project_name,
            test_summary=request.test_summary,
            report_type=request.report_type,
            metrics=request.metrics,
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

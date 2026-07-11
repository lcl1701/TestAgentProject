"""
用例设计路由
"""
import os
from typing import Optional
from pathlib import Path
from fastapi import APIRouter, Depends, Query, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from loguru import logger
import json
import csv
import io
from datetime import datetime
from urllib.parse import quote

from app.config import settings
from app.models.database import get_db
from app.models.llm_config import LLMConfig
from app.models.prompt_template import PromptTemplate
from app.models.schemas import TestCaseRequest, TestCaseResponse, TestCaseExportRequest
from app.models.records import TestCaseRecord
from app.models.llm import LLMProvider
from app.auth import get_current_user_optional
from app.models.user import User
from app.agents.testcase_agent import TestCaseAgent
from app.rag.loader import load_document

router = APIRouter()


async def _get_llm_and_prompt(test_type: str, db: AsyncSession, streaming: bool = False):
    """从数据库获取激活的 LLM 配置和对应模块的提示词模板"""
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
                temperature=0.7,
                streaming=streaming,
            )
        except Exception as e:
            logger.warning(f"从数据库创建 LLM 失败，回退到默认配置: {e}")
            llm = None

    # 获取对应模块的提示词模板
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.module_type == test_type,
            PromptTemplate.is_active == True,
        )
    )
    prompt_record = result.scalar_one_or_none()
    if prompt_record:
        prompt_template = prompt_record.prompt_content

    return llm, prompt_template


@router.post("/parse-document")
async def parse_requirement_document(file: UploadFile = File(...)):
    """
    解析上传的需求文档，提取文本内容
    支持 PDF、Word、TXT、Markdown、CSV 格式
    返回提取的纯文本，供用户编辑后作为需求输入
    """
    # 验证文件格式
    ext = Path(file.filename).suffix.lower()
    allowed = {".pdf", ".docx", ".doc", ".txt", ".md", ".csv"}
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {ext}，支持的格式: {', '.join(sorted(allowed))}",
        )

    # 保存文件到临时目录
    upload_path = os.path.join(settings.UPLOAD_DIR, f"_req_tmp_{file.filename}")
    try:
        content_bytes = await file.read()
        if len(content_bytes) > settings.MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail="文件大小超过限制(50MB)")
        with open(upload_path, "wb") as f:
            f.write(content_bytes)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {str(e)}")

    # 解析文档
    try:
        documents = load_document(upload_path)
        extracted_text = "\n\n".join(doc.page_content for doc in documents)
        return {
            "content": extracted_text,
            "filename": file.filename,
            "chunks": len(documents),
            "char_count": len(extracted_text),
        }
    except Exception as e:
        logger.error(f"文档解析失败: {e}")
        raise HTTPException(status_code=500, detail=f"文档解析失败: {str(e)}")
    finally:
        # 清理临时文件
        try:
            if os.path.exists(upload_path):
                os.remove(upload_path)
        except Exception:
            pass


@router.post("/generate", response_model=TestCaseResponse)
async def generate_testcases(
    request: TestCaseRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    生成测试用例
    基于需求描述自动生成专业测试用例，并自动保存历史记录
    """
    provider = request.provider.value if request.provider else None
    logger.info(f"测试用例生成请求 - 模块: {request.module}, 数量: {request.count}")

    # 从数据库获取 LLM 和提示词
    llm, prompt_template = await _get_llm_and_prompt(request.test_type, db)

    try:
        result = TestCaseAgent.generate(
            requirement=request.requirement,
            test_type=request.test_type,
            priority=request.priority,
            module=request.module,
            count=request.count,
            provider=provider,
            prompt_template=prompt_template,
            llm=llm,
        )
    except Exception as e:
        logger.error(f"测试用例生成失败: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"LLM 调用失败，请检查模型配置: {e}",
        )

    # 保存生成记录到数据库
    record_id = None
    try:
        record = TestCaseRecord(
            user_id=current_user.id if current_user else None,
            requirement=request.requirement,
            test_type=request.test_type,
            module=request.module,
            priority=request.priority,
            count=request.count,
            total_generated=result.get("total", 0),
            result_json=json.dumps(result.get("test_cases", []), ensure_ascii=False),
            provider=provider,
        )
        db.add(record)
        await db.flush()  # flush 获取 ID，后续 commit 在 get_db 依赖中
        record_id = record.id
        logger.info(f"测试用例记录已保存: ID={record_id}, 数量={result.get('total', 0)}")
    except Exception as e:
        logger.warning(f"保存测试用例记录失败: {e}")

    # 双库联动：将测试用例向量化存入 ChromaDB
    try:
        from app.rag.dual_db import save_testcase_to_vector
        save_testcase_to_vector(
            requirement=request.requirement,
            test_cases=result.get("test_cases", []),
            test_type=request.test_type,
            module=request.module or "",
            record_id=record_id,
        )
    except Exception as e:
        logger.warning(f"测试用例向量化失败: {e}")

    return TestCaseResponse(**result)


@router.get("/history")
async def get_testcase_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    test_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    查询测试用例生成历史
    支持分页和按测试类型过滤
    """
    query = select(TestCaseRecord)
    count_query = select(func.count(TestCaseRecord.id))

    # 如果已登录，只看自己的；未登录则看全部
    if current_user:
        query = query.where(TestCaseRecord.user_id == current_user.id)
        count_query = count_query.where(TestCaseRecord.user_id == current_user.id)

    # 按测试类型过滤
    if test_type:
        query = query.where(TestCaseRecord.test_type == test_type)
        count_query = count_query.where(TestCaseRecord.test_type == test_type)

    # 总数
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # 分页查询
    offset = (page - 1) * page_size
    query = query.order_by(desc(TestCaseRecord.created_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    records = result.scalars().all()

    return {
        "records": [
            {
                "id": r.id,
                "requirement": r.requirement[:100],
                "test_type": r.test_type,
                "module": r.module,
                "priority": r.priority,
                "count": r.count,
                "total_generated": r.total_generated,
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
async def search_testcase_history(
    query: str = Query(..., description="搜索关键词/需求描述"),
    test_type: Optional[str] = Query(None),
    top_k: int = Query(5, ge=1, le=20),
):
    """
    语义搜索历史测试用例
    通过向量相似度查找历史中相似的需求和用例
    """
    try:
        from app.rag.dual_db import search_similar_testcases
        results = search_similar_testcases(
            requirement=query,
            test_type=test_type or "",
            top_k=top_k,
        )
        return {"results": results, "total": len(results)}
    except Exception as e:
        logger.warning(f"历史用例语义搜索失败: {e}")
        return {"results": [], "total": 0}


@router.get("/history/{record_id}")
async def get_testcase_record(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """获取单条测试用例记录详情（含完整用例数据）"""
    result = await db.execute(
        select(TestCaseRecord).where(TestCaseRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        return {"error": "记录不存在"}

    try:
        test_cases = json.loads(record.result_json) if record.result_json else []
    except json.JSONDecodeError:
        test_cases = []

    return {
        "id": record.id,
        "requirement": record.requirement,
        "test_type": record.test_type,
        "module": record.module,
        "priority": record.priority,
        "count": record.count,
        "total_generated": record.total_generated,
        "test_cases": test_cases,
        "provider": record.provider,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.post("/generate/stream")
async def generate_testcases_stream(request: TestCaseRequest, db: AsyncSession = Depends(get_db)):
    """
    流式生成测试用例 (SSE)
    """
    provider = request.provider.value if request.provider else None

    # 从数据库获取 LLM（streaming=True）和提示词
    llm, prompt_template = await _get_llm_and_prompt(request.test_type, db, streaming=True)

    async def event_generator():
        async for chunk in TestCaseAgent.generate_stream(
            requirement=request.requirement,
            test_type=request.test_type,
            priority=request.priority,
            module=request.module,
            count=request.count,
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


@router.post("/export")
async def export_testcases(request: TestCaseExportRequest):
    """
    导出测试用例为指定格式（JSON/CSV/Excel）
    """
    test_cases = request.test_cases
    module = request.module or "testcases"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename_base = f"testcases_{module}_{timestamp}"

    if request.format == "json":
        return _export_json(test_cases, filename_base)
    elif request.format == "csv":
        return _export_csv(test_cases, filename_base)
    elif request.format == "excel":
        return _export_excel(test_cases, filename_base)
    else:
        return {"error": f"不支持的导出格式: {request.format}"}


def _make_content_disposition(filename: str) -> str:
    """生成支持中文文件名的 Content-Disposition 头值（RFC 5987）"""
    encoded = quote(filename)
    return f"attachment; filename*=UTF-8''{encoded}"


def _export_json(test_cases: list, filename_base: str) -> Response:
    """导出为 JSON 格式"""
    content = json.dumps({"test_cases": test_cases}, ensure_ascii=False, indent=2)
    return Response(
        content=content.encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": _make_content_disposition(f"{filename_base}.json")},
    )


def _export_csv(test_cases: list, filename_base: str) -> Response:
    """导出为 CSV 格式"""
    output = io.StringIO()
    writer = csv.writer(output)

    # 写入表头
    writer.writerow(["用例ID", "标题", "测试类型", "优先级", "前置条件", "测试步骤", "预期结果"])

    # 写入数据
    for tc in test_cases:
        steps = "\n".join(f"{i+1}. {s}" for i, s in enumerate(tc.get("steps", [])))
        writer.writerow([
            tc.get("id", ""),
            tc.get("title", ""),
            tc.get("test_type", ""),
            tc.get("priority", ""),
            tc.get("precondition", ""),
            steps,
            tc.get("expected_result", ""),
        ])

    # 添加 BOM 以支持 Excel 打开中文
    content = "\ufeff" + output.getvalue()
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": _make_content_disposition(f"{filename_base}.csv")},
    )


def _export_excel(test_cases: list, filename_base: str) -> Response:
    """导出为 Excel 格式"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    except ImportError:
        return Response(
            content=json.dumps({"error": "pip install openpyxl"}).encode("utf-8"),
            media_type="application/json",
        )

    wb = Workbook()
    ws = wb.active
    ws.title = "测试用例"

    # 表头样式
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    # 写入表头
    headers = ["用例ID", "标题", "测试类型", "优先级", "前置条件", "测试步骤", "预期结果"]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border

    # 优先级映射
    priority_map = {"high": "高", "medium": "中", "low": "低"}
    test_type_map = {
        "functional": "功能测试",
        "api": "接口测试",
        "api_automation": "接口自动化",
        "ui_automation": "UI自动化",
        "performance": "性能测试",
        "security": "安全测试",
        "compatibility": "兼容性测试",
    }

    # 写入数据
    for row_idx, tc in enumerate(test_cases, 2):
        steps = "\n".join(f"{i+1}. {s}" for i, s in enumerate(tc.get("steps", [])))
        priority = priority_map.get(tc.get("priority", ""), tc.get("priority", ""))
        test_type = test_type_map.get(tc.get("test_type", ""), tc.get("test_type", ""))

        row_data = [
            tc.get("id", ""),
            tc.get("title", ""),
            test_type,
            priority,
            tc.get("precondition", ""),
            steps,
            tc.get("expected_result", ""),
        ]

        for col, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = thin_border

    # 设置列宽
    col_widths = [10, 30, 12, 8, 25, 40, 30]
    for col, width in enumerate(col_widths, 1):
        ws.column_dimensions[chr(64 + col)].width = width

    # 保存到内存
    output = io.BytesIO()
    wb.save(output)

    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _make_content_disposition(f"{filename_base}.xlsx")},
    )

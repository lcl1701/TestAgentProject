"""
知识库管理路由
支持多集合管理、文档上传（含去重）、检索、文档管理等操作
"""
import os
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func as sql_func
from loguru import logger

from app.config import settings
from app.models.database import get_db
from app.models.schemas import (
    KnowledgeUploadResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResult,
)
from app.models.knowledge_doc import KnowledgeDocument
from app.auth import get_current_user_optional
from app.models.user import User
from app.rag.loader import load_document
from app.rag.splitter import split_documents, split_markdown
from app.rag.store import vector_store

router = APIRouter()


# ========== 文档上传（含去重 + 文档记录） ==========


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    collection: Optional[str] = Query(None, description="目标集合名称，默认使用主集合"),
    replace: bool = Query(False, description="是否替换已有同名文档"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    上传文档到知识库
    支持 PDF、Word、TXT、Markdown、CSV 等格式
    上传后自动切分并向量化存储，支持 MD5 去重
    """
    # 验证文件扩展名
    ext = Path(file.filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {ext}，支持的格式: {', '.join(settings.ALLOWED_EXTENSIONS)}",
        )

    collection_name = collection or settings.CHROMA_COLLECTION_NAME

    # 保存文件
    upload_path = os.path.join(settings.UPLOAD_DIR, file.filename)
    try:
        with open(upload_path, "wb") as f:
            content = await file.read()
            if len(content) > settings.MAX_FILE_SIZE:
                raise HTTPException(status_code=400, detail="文件大小超过限制(50MB)")
            f.write(content)
            file_size = len(content)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {str(e)}")

    # 计算 MD5 哈希进行去重检查
    file_hash = vector_store.compute_file_hash(upload_path)
    if vector_store.is_duplicate(file_hash, collection_name) and not replace:
        return KnowledgeUploadResponse(
            filename=file.filename,
            chunks=0,
            status="duplicate",
            message=f"文档 '{file.filename}' 已存在于集合 '{collection_name}' 中（MD5 匹配），如需覆盖请设置 replace=true",
        )

    # 加载和切分文档
    try:
        logger.info(f"处理上传文件: {file.filename} -> 集合: {collection_name}")
        documents = load_document(upload_path)

        # Markdown 文件使用专用切分器
        if ext == ".md":
            chunks = split_markdown(documents)
        else:
            chunks = split_documents(documents)

        # 为所有 chunk 补充 source 元数据
        for chunk in chunks:
            chunk.metadata["source"] = file.filename

        # 存储到向量库（replace=True 会先删除旧版本）
        vector_store.add_documents(
            chunks,
            collection_name=collection_name,
            file_hash=file_hash,
            source=file.filename,
            replace=replace,
        )

        # 保存文档记录到关系型数据库
        doc_record = KnowledgeDocument(
            collection_name=collection_name,
            source=file.filename,
            file_type=ext,
            file_path=upload_path,
            file_hash=file_hash,
            chunk_count=len(chunks),
            file_size=file_size,
            uploaded_by=current_user.id if current_user else None,
        )
        db.add(doc_record)
        try:
            await db.commit()
        except Exception as e:
            logger.warning(f"保存文档记录失败: {e}")
            await db.rollback()

        return KnowledgeUploadResponse(
            filename=file.filename,
            chunks=len(chunks),
            status="success",
            message=f"文档 '{file.filename}' 已成功上传到集合 '{collection_name}'，共生成 {len(chunks)} 个文本片段",
        )
    except Exception as e:
        logger.error(f"文档处理失败: {e}")
        raise HTTPException(status_code=500, detail=f"文档处理失败: {str(e)}")


@router.post("/upload/batch", response_model=List[KnowledgeUploadResponse])
async def upload_documents_batch(
    files: List[UploadFile] = File(...),
    collection: Optional[str] = Query(None, description="目标集合名称"),
    replace: bool = Query(False, description="是否替换已有同名文档"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    批量上传文档
    """
    collection_name = collection or settings.CHROMA_COLLECTION_NAME
    results = []

    for file in files:
        ext = Path(file.filename).suffix.lower()
        if ext not in settings.ALLOWED_EXTENSIONS:
            results.append(KnowledgeUploadResponse(
                filename=file.filename,
                chunks=0,
                status="skipped",
                message=f"不支持的格式: {ext}",
            ))
            continue

        upload_path = os.path.join(settings.UPLOAD_DIR, file.filename)
        try:
            with open(upload_path, "wb") as f:
                content = await file.read()
                f.write(content)
                file_size = len(content)

            file_hash = vector_store.compute_file_hash(upload_path)

            if vector_store.is_duplicate(file_hash, collection_name) and not replace:
                results.append(KnowledgeUploadResponse(
                    filename=file.filename,
                    chunks=0,
                    status="duplicate",
                    message=f"已存在（MD5 匹配），跳过",
                ))
                continue

            documents = load_document(upload_path)
            if ext == ".md":
                chunks = split_markdown(documents)
            else:
                chunks = split_documents(documents)

            for chunk in chunks:
                chunk.metadata["source"] = file.filename

            vector_store.add_documents(
                chunks,
                collection_name=collection_name,
                file_hash=file_hash,
                source=file.filename,
                replace=replace,
            )

            doc_record = KnowledgeDocument(
                collection_name=collection_name,
                source=file.filename,
                file_type=ext,
                file_path=upload_path,
                file_hash=file_hash,
                chunk_count=len(chunks),
                file_size=file_size,
                uploaded_by=current_user.id if current_user else None,
            )
            db.add(doc_record)

            results.append(KnowledgeUploadResponse(
                filename=file.filename,
                chunks=len(chunks),
                status="success",
                message=f"上传成功，共 {len(chunks)} 个片段",
            ))
        except Exception as e:
            results.append(KnowledgeUploadResponse(
                filename=file.filename,
                chunks=0,
                status="error",
                message=f"处理失败: {str(e)}",
            ))

    try:
        await db.commit()
    except Exception as e:
        logger.warning(f"批量上传文档记录提交失败: {e}")
        await db.rollback()

    return results


# ========== 检索 ==========


@router.post("/search", response_model=List[KnowledgeSearchResult])
async def search_knowledge(request: KnowledgeSearchRequest):
    """
    知识库语义检索
    支持指定集合和检索模式（similarity / MMR）
    """
    try:
        collection_name = getattr(request, "collection", None)
        search_mode = getattr(request, "search_mode", "similarity")

        if search_mode == "mmr":
            docs = vector_store.search_mmr(
                query=request.query,
                top_k=request.top_k,
                collection_name=collection_name,
            )
            # MMR 不返回分数，构造伪分数
            results = [(doc, 1.0) for doc in docs]
        else:
            results = vector_store.search_with_score(
                query=request.query,
                top_k=request.top_k,
                collection_name=collection_name,
                filter_metadata=getattr(request, "filter_metadata", None),
                relevance_threshold=getattr(request, "relevance_threshold", None),
            )

        search_results = []
        for doc, score in results:
            search_results.append(KnowledgeSearchResult(
                content=doc.page_content,
                source=doc.metadata.get("source", "未知"),
                score=round(score, 4),
                metadata=doc.metadata,
            ))

        return search_results

    except Exception as e:
        logger.error(f"知识库检索失败: {e}")
        raise HTTPException(status_code=500, detail=f"检索失败: {str(e)}")


# ========== 文档管理 ==========


@router.delete("/document/{filename}")
async def delete_document(
    filename: str,
    collection: Optional[str] = Query(None, description="集合名称"),
    db: AsyncSession = Depends(get_db),
):
    """删除知识库中的指定文档（向量 + 文件 + 数据库记录）"""
    collection_name = collection or settings.CHROMA_COLLECTION_NAME

    try:
        # 先从向量库删除
        vector_store.delete_by_source(filename, collection_name)

        # 删除上传的原始文件
        upload_path = os.path.join(settings.UPLOAD_DIR, filename)
        if os.path.exists(upload_path):
            os.remove(upload_path)

        # 从数据库删除记录
        result = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.source == filename,
                KnowledgeDocument.collection_name == collection_name,
            )
        )
        doc = result.scalar_one_or_none()
        if doc:
            await db.delete(doc)
            await db.commit()

        return {"status": "success", "message": f"文档 '{filename}' 已从集合 '{collection_name}' 中删除"}
    except Exception as e:
        logger.warning(f"删除文档失败: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@router.get("/documents")
async def list_documents(
    collection: Optional[str] = Query(None, description="集合名称，不填则返回所有集合的文档"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """列出已入库的文档信息"""
    query = select(KnowledgeDocument)
    count_query = select(sql_func.count(KnowledgeDocument.id))

    if collection:
        query = query.where(KnowledgeDocument.collection_name == collection)
        count_query = count_query.where(KnowledgeDocument.collection_name == collection)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(desc(KnowledgeDocument.created_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    docs = result.scalars().all()

    return {
        "documents": [
            {
                "id": d.id,
                "collection_name": d.collection_name,
                "source": d.source,
                "file_type": d.file_type,
                "file_hash": d.file_hash,
                "chunk_count": d.chunk_count,
                "file_size": d.file_size,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ========== 集合管理 ==========


@router.get("/collections")
async def list_collections():
    """列出所有向量集合及其统计信息"""
    return {"collections": vector_store.get_collection_stats()}


@router.post("/collections")
async def create_collection(name: str = Query(..., description="集合名称")):
    """创建新的向量集合"""
    if not name or not name.strip():
        raise HTTPException(status_code=400, detail="集合名称不能为空")

    # 验证名称合法性（仅允许字母、数字、下划线、中划线）
    import re
    if not re.match(r"^[a-zA-Z0-9_\-]+$", name):
        raise HTTPException(
            status_code=400,
            detail="集合名称只允许字母、数字、下划线和中划线",
        )

    try:
        vector_store.get_or_create_collection(name)
        return {"status": "success", "message": f"集合 '{name}' 已创建"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建集合失败: {str(e)}")


@router.delete("/collections/{name}")
async def delete_collection(
    name: str,
    db: AsyncSession = Depends(get_db),
):
    """删除指定集合及其所有数据"""
    # 禁止删除默认集合
    if name == settings.CHROMA_COLLECTION_NAME:
        raise HTTPException(status_code=400, detail="不允许删除默认集合")

    try:
        # 删除向量集合
        success = vector_store.delete_collection(name)

        # 删除数据库中的文档记录
        from sqlalchemy import delete as sql_delete
        await db.execute(
            sql_delete(KnowledgeDocument).where(
                KnowledgeDocument.collection_name == name
            )
        )
        await db.commit()

        if success:
            return {"status": "success", "message": f"集合 '{name}' 已删除"}
        else:
            return {"status": "warning", "message": f"集合 '{name}' 可能不存在"}
    except Exception as e:
        logger.warning(f"删除集合失败: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"删除集合失败: {str(e)}")


# ========== 统计 ==========


@router.get("/stats")
async def get_knowledge_stats():
    """获取知识库统计信息（含所有集合和上传文件）"""
    stats = vector_store.get_stats()

    # 列出已上传的文件
    upload_dir = Path(settings.UPLOAD_DIR)
    files = []
    if upload_dir.exists():
        for f in upload_dir.iterdir():
            if f.is_file():
                files.append({
                    "name": f.name,
                    "size": f"{f.stat().st_size / 1024:.1f} KB",
                    "type": f.suffix,
                })

    stats["uploaded_files"] = files
    return stats


@router.delete("/clear")
async def clear_knowledge_base(
    collection: Optional[str] = Query(None, description="指定集合名称，不填则清空所有"),
    db: AsyncSession = Depends(get_db),
):
    """清空知识库"""
    try:
        vector_store.clear_all(collection)

        # 清空上传目录
        if not collection:
            upload_dir = Path(settings.UPLOAD_DIR)
            if upload_dir.exists():
                for f in upload_dir.iterdir():
                    if f.is_file():
                        f.unlink()

        # 清空数据库文档记录
        from sqlalchemy import delete as sql_delete
        if collection:
            await db.execute(
                sql_delete(KnowledgeDocument).where(
                    KnowledgeDocument.collection_name == collection
                )
            )
        else:
            await db.execute(sql_delete(KnowledgeDocument))
        await db.commit()

        return {"status": "success", "message": "知识库已清空"}
    except Exception as e:
        logger.warning(f"清空知识库失败: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"清空失败: {str(e)}")

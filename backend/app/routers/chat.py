"""
智能对话路由
支持 SSE 流式输出、RAG 知识库问答、对话持久化和会话管理
"""
import json
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, update
from loguru import logger

from app.models.database import get_db
from app.models.schemas import ChatRequest, ChatResponse
from app.models.chat import ChatSession, ChatMessage
from app.auth import get_current_user_optional
from app.models.user import User
from app.rag.chain import rag_query, rag_query_stream

router = APIRouter()


async def _ensure_session(
    session_id: str,
    db: AsyncSession,
    user_id: Optional[int] = None,
    first_message: Optional[str] = None,
) -> ChatSession:
    """
    确保会话存在：不存在则自动创建，存在则更新 updated_at
    首次创建时自动从首条消息截取标题
    """
    result = await db.execute(
        select(ChatSession).where(ChatSession.session_id == session_id)
    )
    session = result.scalar_one_or_none()

    if session:
        # 已存在，更新 updated_at（onupdate 会自动触发，但显式 touch 更可靠）
        session.updated_at = func.now()
        return session

    # 新建会话，截取标题
    title = "新对话"
    if first_message:
        title = first_message[:50] + ("..." if len(first_message) > 50 else "")

    session = ChatSession(
        session_id=session_id,
        user_id=user_id,
        title=title,
        message_count=0,
    )
    db.add(session)
    return session


async def _save_message(
    session_id: str,
    role: str,
    content: str,
    db: AsyncSession,
    sources: Optional[list] = None,
    use_rag: bool = True,
):
    """保存一条消息并递增会话消息计数"""
    msg = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        sources_json=json.dumps(sources, ensure_ascii=False) if sources else None,
        use_rag=use_rag,
    )
    db.add(msg)

    # 递增消息计数
    await db.execute(
        update(ChatSession)
        .where(ChatSession.session_id == session_id)
        .values(message_count=ChatSession.message_count + 1)
    )


@router.post("/send", response_model=ChatResponse)
async def chat_send(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    普通对话接口
    支持 RAG 知识库增强的智能问答，自动持久化会话和消息
    """
    session_id = request.session_id or str(uuid.uuid4())
    provider = request.provider.value if request.provider else None

    logger.info(f"对话请求 - 会话: {session_id}, 使用RAG: {request.use_rag}")

    # 确保会话存在
    await _ensure_session(
        session_id, db,
        user_id=current_user.id if current_user else None,
        first_message=request.message,
    )

    # 保存用户消息
    await _save_message(
        session_id=session_id,
        role="user",
        content=request.message,
        db=db,
        use_rag=request.use_rag,
    )

    # 调用 RAG 获取回答
    result = rag_query(
        question=request.message,
        provider=provider,
        use_rag=request.use_rag,
        collection_name=request.collection_name,
        search_mode=request.search_mode,
    )

    response_text = result["response"]
    sources = result.get("sources", [])

    # 保存助手消息
    await _save_message(
        session_id=session_id,
        role="assistant",
        content=response_text,
        db=db,
        sources=sources,
        use_rag=request.use_rag,
    )

    try:
        await db.commit()
    except Exception as e:
        logger.warning(f"对话持久化提交失败: {e}")
        await db.rollback()

    return ChatResponse(
        response=response_text,
        sources=sources,
        session_id=session_id,
    )


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    流式对话接口 (SSE)
    实时输出 AI 回答，流结束后自动持久化会话和消息
    """
    session_id = request.session_id or str(uuid.uuid4())
    provider = request.provider.value if request.provider else None
    user_id = current_user.id if current_user else None

    logger.info(f"流式对话请求 - 会话: {session_id}, 使用RAG: {request.use_rag}")

    # 在流开始前确保会话存在（同步操作数据库）
    await _ensure_session(
        session_id, db,
        user_id=user_id,
        first_message=request.message,
    )
    await _save_message(
        session_id=session_id,
        role="user",
        content=request.message,
        db=db,
        use_rag=request.use_rag,
    )
    try:
        await db.commit()
    except Exception as e:
        logger.warning(f"流式对话 - 用户消息持久化失败: {e}")
        await db.rollback()

    async def event_generator():
        """SSE 事件生成器"""
        # 发送会话ID
        yield f"data: {json.dumps({'type': 'session', 'session_id': session_id}, ensure_ascii=False)}\n\n"

        # 流式输出回答
        full_response = ""
        error_occurred = False
        async for chunk in rag_query_stream(
            question=request.message,
            provider=provider,
            use_rag=request.use_rag,
            collection_name=request.collection_name,
            search_mode=request.search_mode,
        ):
            # 检测 chain.py 传递的错误信号
            if isinstance(chunk, dict) and chunk.get("__error__"):
                error_msg = chunk.get("message", "LLM 调用失败")
                error_type = chunk.get("type", "UnknownError")
                yield f"data: {json.dumps({'type': 'error', 'message': error_msg, 'error_type': error_type}, ensure_ascii=False)}\n\n"
                error_occurred = True
                break

            full_response += chunk
            yield f"data: {json.dumps({'type': 'chunk', 'content': chunk}, ensure_ascii=False)}\n\n"

        # 仅在无错误时发送来源和结束标记
        sources = []
        if not error_occurred:
            # 发送来源信息
            if request.use_rag:
                from app.rag.store import vector_store
                docs = vector_store.search(request.message, top_k=3)
                sources = list(set([doc.metadata.get("source", "") for doc in docs]))

            yield f"data: {json.dumps({'type': 'sources', 'sources': sources}, ensure_ascii=False)}\n\n"

        # 流结束后持久化助手回复（需要新的 db session）
        if full_response:
            try:
                from app.models.database import async_session as async_session_factory
                async with async_session_factory() as new_db:
                    await _save_message(
                        session_id=session_id,
                        role="assistant",
                        content=full_response,
                        db=new_db,
                        sources=sources,
                        use_rag=request.use_rag,
                    )
                    await new_db.commit()
            except Exception as e:
                logger.warning(f"流式对话 - 助手消息持久化失败: {e}")

        # 结束标志
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions")
async def list_sessions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    查询对话会话列表
    已登录用户只返回自己的会话，未登录返回全部
    """
    query = select(ChatSession)
    count_query = select(func.count(ChatSession.id))

    if current_user:
        query = query.where(ChatSession.user_id == current_user.id)
        count_query = count_query.where(ChatSession.user_id == current_user.id)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(desc(ChatSession.updated_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    sessions = result.scalars().all()

    return {
        "sessions": [
            {
                "id": s.id,
                "session_id": s.session_id,
                "title": s.title,
                "message_count": s.message_count,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
            }
            for s in sessions
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/sessions/{session_id}/messages")
async def get_session_messages(
    session_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    获取指定会话的消息列表
    按创建时间正序返回，支持分页
    """
    # 验证会话存在且属于当前用户
    session_result = await db.execute(
        select(ChatSession).where(ChatSession.session_id == session_id)
    )
    session = session_result.scalar_one_or_none()
    if not session:
        return {"error": "会话不存在", "messages": [], "total": 0}

    if current_user and session.user_id and session.user_id != current_user.id:
        return {"error": "无权访问该会话", "messages": [], "total": 0}

    # 查询消息
    count_query = select(func.count(ChatMessage.id)).where(
        ChatMessage.session_id == session_id
    )
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    messages = result.scalars().all()

    return {
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "sources": json.loads(m.sources_json) if m.sources_json else [],
                "use_rag": m.use_rag,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in messages
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "session_title": session.title,
    }


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    删除指定会话及其所有消息
    """
    from sqlalchemy import delete as sql_delete

    session_result = await db.execute(
        select(ChatSession).where(ChatSession.session_id == session_id)
    )
    session = session_result.scalar_one_or_none()
    if not session:
        return {"message": "会话不存在"}

    if current_user and session.user_id and session.user_id != current_user.id:
        return {"message": "无权删除该会话"}

    # 先删除消息，再删除会话
    await db.execute(
        sql_delete(ChatMessage).where(ChatMessage.session_id == session_id)
    )
    await db.execute(
        sql_delete(ChatSession).where(ChatSession.session_id == session_id)
    )

    try:
        await db.commit()
    except Exception as e:
        logger.warning(f"删除会话失败: {e}")
        await db.rollback()
        return {"message": f"删除失败: {e}"}

    return {"message": "会话已删除"}

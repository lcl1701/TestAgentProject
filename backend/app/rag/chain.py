"""
RAG 检索增强生成链
将检索到的知识库内容注入到 LLM 上下文中，支持多集合和 MMR 检索
"""
from typing import List, Optional
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.documents import Document
from loguru import logger

from app.models.llm import LLMProvider
from app.rag.store import vector_store


RAG_SYSTEM_PROMPT = """你是一位拥有15年经验的资深软件测试专家，精通测试理论（ISTQB/CSTQB）、敏捷测试实践和自动化测试技术。
请基于以下知识库中的参考资料来回答用户的问题。

## 参考资料
{context}

## 回答要求
1. **知识优先**：优先使用参考资料中的信息来回答问题，确保有据可依
2. **专业补充**：如果参考资料不足以回答，结合你的专业知识进行补充，但需明确标注"以下为专业补充"
3. **结构化输出**：
   - 概念类问题：先定义，再展开解释，最后举例
   - 实操类问题：按步骤说明，附代码示例或命令
   - 对比类问题：用表格或对比列表清晰呈现差异
4. **测试场景化**：如果涉及测试用例设计，给出具体的用例示例（含前置条件、步骤、预期结果）
5. **缺陷分析**：如果涉及缺陷问题，从根因、影响、修复建议三个维度分析
6. **引用标注**：在回答末尾用"[来源X]"标注引用的参考资料编号
7. **追问引导**：在回答末尾提供 2-3 个相关的追问建议，帮助用户深入探索

## 用户问题
{question}
"""

GENERAL_SYSTEM_PROMPT = """你是一位拥有15年经验的资深软件测试专家，精通以下领域：
- 测试理论与方法论（ISTQB/CSTQB 知识体系）
- 测试设计技术（等价类划分、边界值分析、判定表、状态转换、探索性测试）
- 自动化测试（Selenium、Playwright、pytest、requests、JMeter、k6）
- 性能测试（负载建模、瓶颈分析、容量规划）
- 安全测试（OWASP Top 10、渗透测试基础）
- DevOps/CI/CD 中的测试集成
- 测试管理和质量度量

请专业、准确地回答用户的测试相关问题。

## 回答要求
1. **专业深度**：回答要体现测试专业性，使用准确的测试术语
2. **实操导向**：给出具体的例子、代码片段或实操步骤，而非空泛理论
3. **结构化表达**：使用清晰的层次结构，复杂问题分步骤说明
4. **多视角覆盖**：适当时从功能、性能、安全、用户体验等多角度分析
5. **追问引导**：在回答末尾提供 2-3 个相关的追问建议

## 用户问题
{question}
"""


def format_docs(docs: List[Document]) -> str:
    """将检索到的文档格式化为上下文字符串"""
    formatted = []
    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get("source", "未知来源")
        section = doc.metadata.get("section", "")
        header = f"[来源 {i}: {source}]"
        if section:
            header += f" ({section})"
        formatted.append(f"{header}\n{doc.page_content}")
    return "\n\n---\n\n".join(formatted)


def _retrieve_docs(
    question: str,
    collection_name: str = None,
    search_mode: str = "similarity",
    top_k: int = None,
    relevance_threshold: float = None,
) -> List[Document]:
    """
    统一检索入口
    Args:
        question: 查询文本
        collection_name: 目标集合
        search_mode: 'similarity' 或 'mmr'
        top_k: 返回数量
        relevance_threshold: 相关度阈值（仅 similarity 模式）
    """
    if search_mode == "mmr":
        return vector_store.search_mmr(
            query=question,
            top_k=top_k,
            collection_name=collection_name,
        )
    else:
        return vector_store.search(
            query=question,
            top_k=top_k,
            collection_name=collection_name,
        )


def build_rag_chain(
    provider: str = None,
    collection_name: str = None,
    search_mode: str = "similarity",
):
    """
    构建 RAG 链
    Args:
        provider: 模型提供商
        collection_name: 目标向量集合
        search_mode: 检索模式 (similarity / mmr)
    Returns:
        LangChain Runnable
    """
    llm = LLMProvider.get_llm(provider=provider, temperature=0.3, streaming=False)
    prompt = ChatPromptTemplate.from_template(RAG_SYSTEM_PROMPT)

    def retrieve_and_format(question: str) -> dict:
        docs = _retrieve_docs(question, collection_name, search_mode)
        context = format_docs(docs) if docs else "未找到相关参考资料"
        sources = [doc.metadata.get("source", "") for doc in docs]
        return {"context": context, "question": question, "_sources": sources}

    chain = (
        retrieve_and_format
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain


def build_general_chain(provider: str = None):
    """构建不使用 RAG 的通用问答链"""
    llm = LLMProvider.get_llm(provider=provider, temperature=0.7, streaming=False)
    prompt = ChatPromptTemplate.from_template(GENERAL_SYSTEM_PROMPT)
    chain = prompt | llm | StrOutputParser()
    return chain


def rag_query(
    question: str,
    provider: str = None,
    use_rag: bool = True,
    collection_name: str = None,
    search_mode: str = "similarity",
) -> dict:
    """
    执行 RAG 查询
    Args:
        question: 用户问题
        provider: 模型提供商
        use_rag: 是否使用 RAG
        collection_name: 目标向量集合
        search_mode: 检索模式 (similarity / mmr)
    Returns:
        {"response": str, "sources": List[str]}
    """
    if use_rag:
        docs = _retrieve_docs(question, collection_name, search_mode)
        if docs:
            context = format_docs(docs)
            sources = list(set([doc.metadata.get("source", "") for doc in docs]))
        else:
            context = "未找到相关参考资料"
            sources = []

        llm = LLMProvider.get_llm(provider=provider, temperature=0.3, streaming=False)
        prompt = ChatPromptTemplate.from_template(RAG_SYSTEM_PROMPT)
        chain = prompt | llm | StrOutputParser()
        response = chain.invoke({"context": context, "question": question})
        return {"response": response, "sources": sources}
    else:
        chain = build_general_chain(provider)
        response = chain.invoke({"question": question})
        return {"response": response, "sources": []}


async def rag_query_stream(
    question: str,
    provider: str = None,
    use_rag: bool = True,
    collection_name: str = None,
    search_mode: str = "similarity",
):
    """
    执行 RAG 流式查询
    Args:
        question: 用户问题
        provider: 模型提供商
        use_rag: 是否使用 RAG
        collection_name: 目标向量集合
        search_mode: 检索模式 (similarity / mmr)
    Yields:
        字符串片段
    """
    llm = LLMProvider.get_llm(provider=provider, temperature=0.3 if use_rag else 0.7, streaming=True)

    if use_rag:
        docs = _retrieve_docs(question, collection_name, search_mode)
        context = format_docs(docs) if docs else "未找到相关参考资料"
        prompt = ChatPromptTemplate.from_template(RAG_SYSTEM_PROMPT)
        chain = prompt | llm | StrOutputParser()
        input_data = {"context": context, "question": question}
    else:
        prompt = ChatPromptTemplate.from_template(GENERAL_SYSTEM_PROMPT)
        chain = prompt | llm | StrOutputParser()
        input_data = {"question": question}

    try:
        async for chunk in chain.astream(input_data):
            yield chunk
    except Exception as e:
        logger.error(f"LLM 流式调用失败: {type(e).__name__}: {e}")
        # 向调用方传递错误信号，避免异常穿透导致 ASGI 崩溃
        yield {"__error__": True, "message": str(e), "type": type(e).__name__}

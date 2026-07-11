"""
双库联动模块
关系型数据库 + 向量数据库的协同工作：
- 历史用例语义搜索：生成测试用例时参考历史相似用例
- 缺陷模式匹配：分析缺陷时自动检索历史相似缺陷
"""
import json
from typing import List, Optional
from loguru import logger
from langchain_core.documents import Document

from app.rag.store import vector_store

# 专用集合名称
TEST_CASE_HISTORY_COLLECTION = "test_case_history"
DEFECT_PATTERNS_COLLECTION = "defect_patterns"


# ========== 测试用例历史向量化 ==========


def _build_testcase_summary(requirement: str, test_cases: list) -> str:
    """将测试用例列表压缩为适合向量化的摘要文本"""
    lines = [f"需求: {requirement}"]
    for i, tc in enumerate(test_cases[:20], 1):  # 最多取 20 条，避免文本过长
        title = tc.get("title", "")
        test_type = tc.get("test_type", "")
        priority = tc.get("priority", "")
        expected = tc.get("expected_result", "")
        lines.append(f"{i}. [{test_type}][{priority}] {title} -> {expected}")
    return "\n".join(lines)


def save_testcase_to_vector(
    requirement: str,
    test_cases: list,
    test_type: str = "",
    module: str = "",
    record_id: int = None,
):
    """
    将测试用例生成结果向量化存入 ChromaDB
    Args:
        requirement: 需求描述
        test_cases: 生成的测试用例列表
        test_type: 测试类型
        module: 模块名称
        record_id: 关系型数据库中的记录 ID
    """
    try:
        collection = vector_store.get_or_create_collection(TEST_CASE_HISTORY_COLLECTION)
        summary = _build_testcase_summary(requirement, test_cases)

        doc = Document(
            page_content=summary,
            metadata={
                "source": f"testcase_record_{record_id}" if record_id else "testcase_generated",
                "requirement": requirement[:200],
                "test_type": test_type,
                "module": module or "",
                "total_cases": len(test_cases),
                "record_id": record_id or 0,
            },
        )
        vector_store.add_documents(
            [doc],
            collection_name=TEST_CASE_HISTORY_COLLECTION,
        )
        logger.info(f"测试用例已向量化存入 '{TEST_CASE_HISTORY_COLLECTION}'，需求: {requirement[:50]}")
    except Exception as e:
        logger.warning(f"测试用例向量化失败: {e}")


def search_similar_testcases(
    requirement: str,
    test_type: str = "",
    top_k: int = 3,
) -> List[dict]:
    """
    搜索历史相似测试用例
    Args:
        requirement: 当前需求描述
        test_type: 测试类型（可选过滤）
        top_k: 返回数量
    Returns:
        相似历史用例摘要列表
    """
    try:
        filter_meta = None
        if test_type:
            filter_meta = {"test_type": test_type}

        docs = vector_store.search(
            query=requirement,
            top_k=top_k,
            collection_name=TEST_CASE_HISTORY_COLLECTION,
            filter_metadata=filter_meta,
        )

        results = []
        for doc in docs:
            results.append({
                "content": doc.page_content,
                "requirement": doc.metadata.get("requirement", ""),
                "test_type": doc.metadata.get("test_type", ""),
                "module": doc.metadata.get("module", ""),
                "total_cases": doc.metadata.get("total_cases", 0),
                "record_id": doc.metadata.get("record_id", 0),
            })
        return results
    except Exception as e:
        logger.warning(f"搜索历史测试用例失败: {e}")
        return []


# ========== 缺陷模式匹配 ==========


def _build_defect_summary(
    defect_description: str,
    analysis: str,
    root_cause: str = "",
    severity: str = "",
) -> str:
    """将缺陷分析结果压缩为适合向量化的摘要文本"""
    parts = [f"缺陷描述: {defect_description}"]
    if root_cause:
        parts.append(f"根因: {root_cause}")
    if severity:
        parts.append(f"严重程度: {severity}")
    if analysis:
        parts.append(f"分析结论: {analysis[:500]}")
    return "\n".join(parts)


def save_defect_to_vector(
    defect_description: str,
    analysis: str,
    root_cause: str = "",
    severity: str = "",
    analysis_type: str = "",
    record_id: int = None,
):
    """
    将缺陷分析结果向量化存入 ChromaDB
    Args:
        defect_description: 缺陷描述
        analysis: 分析结论
        root_cause: 根因
        severity: 严重程度
        analysis_type: 分析类型
        record_id: 关系型数据库中的记录 ID
    """
    try:
        collection = vector_store.get_or_create_collection(DEFECT_PATTERNS_COLLECTION)
        summary = _build_defect_summary(defect_description, analysis, root_cause, severity)

        doc = Document(
            page_content=summary,
            metadata={
                "source": f"defect_record_{record_id}" if record_id else "defect_analyzed",
                "defect_description": defect_description[:200],
                "root_cause": root_cause[:200] if root_cause else "",
                "severity": severity or "",
                "analysis_type": analysis_type or "",
                "record_id": record_id or 0,
            },
        )
        vector_store.add_documents(
            [doc],
            collection_name=DEFECT_PATTERNS_COLLECTION,
        )
        logger.info(f"缺陷分析已向量化存入 '{DEFECT_PATTERNS_COLLECTION}'")
    except Exception as e:
        logger.warning(f"缺陷分析向量化失败: {e}")


def search_similar_defects(
    defect_description: str,
    severity: str = "",
    top_k: int = 3,
) -> List[dict]:
    """
    搜索历史相似缺陷模式
    Args:
        defect_description: 当前缺陷描述
        severity: 严重程度（可选过滤）
        top_k: 返回数量
    Returns:
        相似历史缺陷摘要列表
    """
    try:
        filter_meta = None
        if severity:
            filter_meta = {"severity": severity}

        docs = vector_store.search(
            query=defect_description,
            top_k=top_k,
            collection_name=DEFECT_PATTERNS_COLLECTION,
            filter_metadata=filter_meta,
        )

        results = []
        for doc in docs:
            results.append({
                "content": doc.page_content,
                "defect_description": doc.metadata.get("defect_description", ""),
                "root_cause": doc.metadata.get("root_cause", ""),
                "severity": doc.metadata.get("severity", ""),
                "record_id": doc.metadata.get("record_id", 0),
            })
        return results
    except Exception as e:
        logger.warning(f"搜索历史缺陷模式失败: {e}")
        return []

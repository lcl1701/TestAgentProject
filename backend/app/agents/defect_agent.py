"""
缺陷分析 Agent
基于缺陷描述和知识库进行智能缺陷分析
"""
import json
from typing import Optional
from loguru import logger
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.language_models import BaseChatModel

from app.models.llm import LLMProvider
from app.rag.store import vector_store
from app.rag.chain import format_docs
from app.prompts.testing_prompts import DEFECT_ANALYSIS_PROMPT


class DefectAgent:
    """缺陷分析智能体"""

    @staticmethod
    def analyze(
        defect_description: str,
        logs: Optional[str] = None,
        environment: Optional[str] = None,
        analysis_type: str = "root_cause",
        provider: str = None,
        prompt_template: str = None,
        llm: BaseChatModel = None,
    ) -> dict:
        """
        分析缺陷
        Args:
            defect_description: 缺陷描述
            logs: 相关日志
            environment: 测试环境
            analysis_type: 分析类型
            provider: 模型提供商（当 llm 为空时使用）
            prompt_template: 自定义提示词模板（为空时使用默认）
            llm: 预创建的 LLM 实例（为空时从 provider 创建）
        Returns:
            缺陷分析结果
        """
        logger.info(f"缺陷分析 - 描述: {defect_description[:50]}..., 类型: {analysis_type}")

        # RAG 检索相关知识（缺陷库、历史用例等）
        context = "暂无参考资料"
        try:
            docs = vector_store.search(defect_description, top_k=5)
            if docs:
                context = format_docs(docs)
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")

        # 构建 LLM 链
        if llm is None:
            llm = LLMProvider.get_llm(provider=provider, temperature=0.3, streaming=False)
        prompt_text = prompt_template or DEFECT_ANALYSIS_PROMPT
        prompt = ChatPromptTemplate.from_template(prompt_text)
        chain = prompt | llm | StrOutputParser()

        # 执行分析
        response = chain.invoke({
            "defect_description": defect_description,
            "logs": logs or "未提供",
            "environment": environment or "未提供",
            "analysis_type": analysis_type,
            "context": context,
        })

        # 解析结果
        return DefectAgent._parse_response(response)

    @staticmethod
    async def analyze_stream(
        defect_description: str,
        logs: Optional[str] = None,
        environment: Optional[str] = None,
        analysis_type: str = "root_cause",
        provider: str = None,
        prompt_template: str = None,
        llm: BaseChatModel = None,
    ):
        """流式缺陷分析"""
        context = "暂无参考资料"
        try:
            docs = vector_store.search(defect_description, top_k=5)
            if docs:
                context = format_docs(docs)
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")

        if llm is None:
            llm = LLMProvider.get_llm(provider=provider, temperature=0.3, streaming=True)
        prompt_text = prompt_template or DEFECT_ANALYSIS_PROMPT
        prompt = ChatPromptTemplate.from_template(prompt_text)
        chain = prompt | llm | StrOutputParser()

        async for chunk in chain.astream({
            "defect_description": defect_description,
            "logs": logs or "未提供",
            "environment": environment or "未提供",
            "analysis_type": analysis_type,
            "context": context,
        }):
            yield chunk

    @staticmethod
    def _parse_response(response: str) -> dict:
        """解析缺陷分析结果"""
        try:
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0].strip()
            else:
                json_str = response.strip()

            data = json.loads(json_str)
            return {
                "analysis": data.get("analysis", response),
                "root_cause": data.get("root_cause"),
                "severity": data.get("severity", "major"),
                "confidence": data.get("confidence"),
                "impact_scope": data.get("impact_scope"),
                "suggestions": data.get("suggestions", []),
                "prevention_measures": data.get("prevention_measures", []),
                "related_cases": data.get("related_cases", []),
                "similar_defect_patterns": data.get("similar_defect_patterns"),
            }
        except (json.JSONDecodeError, IndexError) as e:
            logger.warning(f"JSON 解析失败: {e}")
            return {
                "analysis": response,
                "root_cause": None,
                "severity": "major",
                "confidence": None,
                "impact_scope": None,
                "suggestions": [],
                "prevention_measures": [],
                "related_cases": [],
                "similar_defect_patterns": None,
            }

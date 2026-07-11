"""
测试报告生成 Agent
基于测试数据和知识库自动生成专业测试报告
采用两步法：第一步生成Markdown报告，第二步提取结构化数据
"""
import json
import re
from typing import Optional
from datetime import datetime
from loguru import logger
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.language_models import BaseChatModel

from app.models.llm import LLMProvider
from app.rag.store import vector_store
from app.rag.chain import format_docs
from app.prompts.testing_prompts import REPORT_GENERATION_PROMPT


# 结构化数据提取提示词
EXTRACTION_PROMPT = """你是一个精确的数据提取工具。从以下测试报告中提取结构化数据。

【严格规则】
1. 只输出 JSON，不要任何其他文字、解释或代码块标记
2. 所有数值必须从报告中提取，不要编造
3. 如果报告中没有某项数据，填 0
4. 字符串字段保持简短，不要包含换行符

## 测试报告

{report}

## 输出 JSON

{{
  "project_name": "项目名称",
  "report_type": "summary或daily或weekly或final",
  "report_period": "报告周期",
  "executive_summary": "一句话结论不超过50字",
  "quality_assessment": {{
    "overall_status": "pass或conditional_pass或fail",
    "overall_status_text": "可以发布/有条件发布/不建议发布",
    "score": 85,
    "summary": "质量评估不超过80字"
  }},
  "metrics": {{
    "total_cases": 0,
    "executed_cases": 0,
    "passed": 0,
    "failed": 0,
    "blocked": 0,
    "not_executed": 0,
    "pass_rate": 0.0,
    "execution_rate": 0.0,
    "total_defects": 0,
    "defects_critical": 0,
    "defects_major": 0,
    "defects_minor": 0,
    "defects_trivial": 0,
    "defects_fixed": 0,
    "defects_open": 0,
    "fix_rate": 0.0
  }},
  "defects_data": {{
    "severity_distribution": {{"critical": 0, "major": 0, "minor": 0, "trivial": 0}},
    "status_distribution": {{"new": 0, "open": 0, "fixed": 0, "verified": 0, "closed": 0}},
    "top_modules": [
      {{"name": "模块名", "defect_count": 0, "critical_count": 0}}
    ],
    "trend_note": "缺陷趋势说明"
  }},
  "risks": [
    {{"description": "风险", "level": "high/medium/low", "impact": "影响", "mitigation": "应对"}}
  ],
  "action_items": [
    {{"action": "行动项", "priority": "high/medium/low", "assignee_role": "角色", "deadline": "时间"}}
  ],
  "conclusion": "结论不超过100字"
}}

只输出 JSON：
"""


class ReportAgent:
    """测试报告生成智能体"""

    @staticmethod
    def generate(
        project_name: str,
        test_summary: str,
        report_type: str = "summary",
        metrics: Optional[dict] = None,
        provider: str = None,
        prompt_template: str = None,
        llm: BaseChatModel = None,
    ) -> dict:
        """
        生成测试报告（两步法）
        Returns:
            {"report_content": str, "report_type": str, "generated_at": str, "report_data": dict|None}
        """
        logger.info(f"生成测试报告 - 项目: {project_name}, 类型: {report_type}")

        # RAG 检索
        context = "暂无参考资料"
        try:
            search_query = f"测试报告 {project_name} {report_type}"
            docs = vector_store.search(search_query, top_k=3)
            if docs:
                context = format_docs(docs)
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")

        # 格式化指标数据
        metrics_str = "未提供"
        if metrics:
            metrics_lines = []
            for key, value in metrics.items():
                metrics_lines.append(f"  - {key}: {value}")
            metrics_str = "\n".join(metrics_lines)

        # ========== 第一步：生成 Markdown 报告 ==========
        logger.info("第一步：生成 Markdown 报告")
        if llm is None:
            llm = LLMProvider.get_llm(provider=provider, temperature=0.5, streaming=False)
        
        # 使用简化提示词，让 LLM 自由生成报告
        simple_prompt = f"""你是一位资深的软件测试经理。请根据以下信息生成一份专业的测试报告。

项目名称: {project_name}
测试概要: {test_summary}
报告类型: {report_type}
测试指标: {metrics_str}

参考资料: {context}

请生成完整的 Markdown 格式报告，包含：执行概要、质量评估、测试统计、缺陷分析、风险与建议、结论等章节。使用表格展示关键数据。"""

        prompt = ChatPromptTemplate.from_template("{input}")
        chain = prompt | llm | StrOutputParser()
        markdown_report = chain.invoke({"input": simple_prompt})

        # ========== 第二步：提取结构化数据 ==========
        logger.info("第二步：提取结构化数据")
        report_data = ReportAgent._extract_structured_data(markdown_report, llm)

        # 如果提取失败，使用原始 Markdown 作为报告内容
        if report_data:
            logger.info("结构化数据提取成功")
            # 用用户提供的真实指标覆盖 LLM 提取的值，确保数据准确
            if metrics:
                ReportAgent._apply_user_metrics(report_data, metrics)
            # 用程序化生成的执行概要覆盖 LLM 生成的，确保数字准确
            computed_summary = ReportAgent._build_executive_summary(report_data)
            if computed_summary:
                report_data["executive_summary"] = computed_summary
            report_content = markdown_report
        else:
            logger.warning("结构化数据提取失败，使用原始报告")
            report_content = markdown_report

        return {
            "report_content": report_content,
            "report_type": report_type,
            "generated_at": datetime.now().isoformat(),
            "report_data": report_data,
        }

    @staticmethod
    def _apply_user_metrics(report_data: dict, user_metrics: dict):
        """将用户提供的真实指标数据覆盖到报告结构中"""
        if "metrics" not in report_data:
            report_data["metrics"] = {}
        m = report_data["metrics"]

        # 直接映射的字段
        field_map = {
            "total_cases": "total_cases",
            "executed_cases": "executed_cases",
            "passed": "passed",
            "failed": "failed",
            "blocked": "blocked",
            "not_executed": "not_executed",
            "pass_rate": "pass_rate",
            "execution_rate": "execution_rate",
            "total_defects": "total_defects",
            "defects_critical": "defects_critical",
            "defects_major": "defects_major",
            "defects_minor": "defects_minor",
            "defects_trivial": "defects_trivial",
            "defects_fixed": "defects_fixed",
            "defects_open": "defects_open",
            "fix_rate": "fix_rate",
        }
        for user_key, data_key in field_map.items():
            if user_key in user_metrics:
                m[data_key] = user_metrics[user_key]

        # 自动计算衍生指标
        total = m.get("total_cases", 0)
        passed = m.get("passed", 0)
        executed = m.get("executed_cases", 0)
        if total > 0 and "pass_rate" not in user_metrics and passed > 0:
            m["pass_rate"] = round(passed / total * 100, 1)
        if total > 0 and "execution_rate" not in user_metrics and executed > 0:
            m["execution_rate"] = round(executed / total * 100, 1)

        total_defects = m.get("total_defects", 0)
        fixed = m.get("defects_fixed", 0)
        if total_defects > 0 and "fix_rate" not in user_metrics and fixed > 0:
            m["fix_rate"] = round(fixed / total_defects * 100, 1)

        # 同步更新 defects_data.severity_distribution
        if "defects_data" not in report_data:
            report_data["defects_data"] = {}
        dd = report_data["defects_data"]
        if any(k in user_metrics for k in ["defects_critical", "defects_major", "defects_minor", "defects_trivial"]):
            if "severity_distribution" not in dd:
                dd["severity_distribution"] = {}
            sd = dd["severity_distribution"]
            if "defects_critical" in user_metrics:
                sd["critical"] = user_metrics["defects_critical"]
            if "defects_major" in user_metrics:
                sd["major"] = user_metrics["defects_major"]
            if "defects_minor" in user_metrics:
                sd["minor"] = user_metrics["defects_minor"]
            if "defects_trivial" in user_metrics:
                sd["trivial"] = user_metrics["defects_trivial"]

        logger.info(f"已应用用户提供的指标数据: {list(user_metrics.keys())}")

    @staticmethod
    def _build_executive_summary(report_data: dict) -> str:
        """从实际指标数据程序化生成执行概要，避免 LLM 编造数字"""
        m = report_data.get("metrics", {})
        total_defects = m.get("total_defects", 0)
        defects_fixed = m.get("defects_fixed", 0)
        defects_open = m.get("defects_open", 0)
        defects_critical = m.get("defects_critical", 0)
        defects_major = m.get("defects_major", 0)
        defects_minor = m.get("defects_minor", 0)
        defects_trivial = m.get("defects_trivial", 0)
        pass_rate = m.get("pass_rate", 0)
        total_cases = m.get("total_cases", 0)
        executed_cases = m.get("executed_cases", 0)

        parts = []

        # 用例执行情况
        if total_cases > 0:
            parts.append(f"共 {total_cases} 条用例，已执行 {executed_cases} 条，通过率 {pass_rate}%")

        # 缺陷概况
        if total_defects > 0:
            defect_parts = [f"共发现 {total_defects} 个缺陷"]
            severity_detail = []
            if defects_critical > 0:
                severity_detail.append(f"致命 {defects_critical}")
            if defects_major > 0:
                severity_detail.append(f"严重 {defects_major}")
            if defects_minor > 0:
                severity_detail.append(f"一般 {defects_minor}")
            if defects_trivial > 0:
                severity_detail.append(f"轻微 {defects_trivial}")
            if severity_detail:
                defect_parts.append(f"（{'、'.join(severity_detail)}）")
            defect_parts.append(f"已修复 {defects_fixed} 个")
            remaining = total_defects - defects_fixed
            if remaining > 0:
                defect_parts.append(f"遗留 {remaining} 个待修复")
            else:
                defect_parts.append("全部已修复")
            parts.append("，".join(defect_parts))

        if not parts:
            return ""

        return "。".join(parts) + "。"

    @staticmethod
    def _extract_structured_data(report: str, llm: BaseChatModel) -> Optional[dict]:
        """从 Markdown 报告中提取结构化数据"""
        
        def try_parse(json_str: str) -> Optional[dict]:
            try:
                data = json.loads(json_str)
                if isinstance(data, dict) and ("metrics" in data or "quality_assessment" in data):
                    return data
                return None
            except (json.JSONDecodeError, ValueError):
                return None

        try:
            # 调用 LLM 提取数据
            prompt = ChatPromptTemplate.from_template(EXTRACTION_PROMPT)
            chain = prompt | llm | StrOutputParser()
            response = chain.invoke({"report": report[:8000]})  # 限制长度避免超出上下文

            # 尝试多种提取方法
            # 方法1: 正则提取代码块
            matches = re.findall(r'```(?:json)?\s*\n?(.*?)\n?```', response, re.DOTALL)
            for match in matches:
                result = try_parse(match.strip())
                if result:
                    return result

            # 方法2: 直接解析
            result = try_parse(response.strip())
            if result:
                return result

            # 方法3: 查找大括号
            first_brace = response.find('{')
            last_brace = response.rfind('}')
            if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
                json_candidate = response[first_brace:last_brace + 1]
                result = try_parse(json_candidate)
                if result:
                    return result

            logger.warning(f"结构化数据提取失败。响应前200字符: {response[:200]}")
            return None

        except Exception as e:
            logger.warning(f"结构化数据提取异常: {e}")
            return None

    @staticmethod
    async def generate_stream(
        project_name: str,
        test_summary: str,
        report_type: str = "summary",
        metrics: Optional[dict] = None,
        provider: str = None,
        prompt_template: str = None,
        llm: BaseChatModel = None,
    ):
        """流式生成测试报告（仅流式输出 Markdown，不提取结构化数据）"""
        context = "暂无参考资料"
        try:
            search_query = f"测试报告 {project_name} {report_type}"
            docs = vector_store.search(search_query, top_k=3)
            if docs:
                context = format_docs(docs)
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")

        metrics_str = "未提供"
        if metrics:
            metrics_lines = [f"  - {k}: {v}" for k, v in metrics.items()]
            metrics_str = "\n".join(metrics_lines)

        if llm is None:
            llm = LLMProvider.get_llm(provider=provider, temperature=0.5, streaming=True)

        simple_prompt = f"""你是一位资深的软件测试经理。请根据以下信息生成一份专业的测试报告。

项目名称: {project_name}
测试概要: {test_summary}
报告类型: {report_type}
测试指标: {metrics_str}

参考资料: {context}

请生成完整的 Markdown 格式报告，包含：执行概要、质量评估、测试统计、缺陷分析、风险与建议、结论等章节。使用表格展示关键数据。"""

        prompt = ChatPromptTemplate.from_template("{input}")
        chain = prompt | llm | StrOutputParser()

        async for chunk in chain.astream({"input": simple_prompt}):
            yield chunk

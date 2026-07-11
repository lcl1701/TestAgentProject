"""
用例设计 Agent
基于需求描述和知识库自动设计测试用例
支持大批量生成：自动分批调用 LLM，合并去重后返回
"""
import json
import math
from typing import Optional
from loguru import logger
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.language_models import BaseChatModel

from app.models.llm import LLMProvider
from app.rag.store import vector_store
from app.rag.chain import format_docs
from app.prompts.testing_prompts import TESTCASE_GENERATION_PROMPT

# 单次 LLM 调用的最大生成数量（受限于输出 token 上限）
BATCH_SIZE = 25

# 分批生成时按测试类型划分的场景维度（避免跨类型污染）
BATCH_DIMENSIONS_BY_TYPE = {
    "functional": [
        "正向流程验证（标准操作路径、核心业务流程、主要功能的正确使用）",
        "表单与输入验证（必填项校验、格式校验、长度限制、特殊字符处理、空值处理）",
        "反向异常验证（非法操作、越权访问、无效数据提交、重复操作、取消/撤回操作）",
        "边界值与临界条件（最小值、最大值、零值、负数、超长文本、空列表）",
        "状态流转与业务规则（订单状态变化、审批流程、权限控制、角色切换、数据关联）",
        "页面交互与显示（列表分页/排序/搜索、弹窗/抽屉、文件上传下载、批量操作）",
        "数据一致性与关联（增删改查联动、多模块数据同步、缓存更新、历史记录）",
        "异常流程与容错（网络中断恢复、超时处理、并发操作、部分失败回滚）",
    ],
    "api": [
        "请求参数校验（必填缺失、类型错误、格式不合法、边界值、特殊字符）",
        "响应验证（状态码、响应体结构、字段类型、分页参数、空数据响应）",
        "业务逻辑验证（幂等性、依赖链、数据一致性、缓存、事务处理）",
        "鉴权与权限（Token缺失/过期、越权访问、角色权限、接口白名单）",
        "并发与竞态（同时请求、资源锁定、重复提交、乐观锁/悲观锁）",
        "异常处理（服务端错误、超时、限流、熔断降级、参数冲突）",
        "CRUD完整覆盖（创建、查询、更新、删除、批量操作的各场景）",
        "数据关联与一致性（外键约束、级联操作、跨接口数据同步）",
    ],
    "performance": [
        "基准性能测试（单接口/单场景的性能基线建立）",
        "负载测试（逐步增加并发用户至预期峰值，观察TPS和响应时间变化）",
        "压力测试（超出设计容量，找到系统瓶颈和崩溃点）",
        "稳定性/耐久测试（长时间持续运行，检测内存泄漏和连接池问题）",
        "峰值/突增测试（流量突增场景如秒杀/抢购，验证弹性扩容和限流）",
        "并发竞争测试（多用户同时操作同一资源，数据库锁和死锁检测）",
        "资源监控与调优（CPU/内存/磁盘IO/网络带宽的瓶颈分析）",
        "降级与恢复测试（系统过载后的降级策略和负载恢复能力）",
    ],
    "security": [
        "注入攻击（SQL注入、NoSQL注入、命令注入、LDAP注入、SSTI模板注入）",
        "跨站攻击（存储型XSS、反射型XSS、DOM型XSS、CSRF跨站请求伪造）",
        "身份认证（暴力破解、会话固定、会话劫持、JWT安全、多因素认证绕过）",
        "权限控制（水平越权、垂直越权、IDOR不安全直接对象引用、未授权访问）",
        "敏感数据保护（传输加密、响应泄露、日志脱敏、目录遍历、文件包含）",
        "安全配置（安全响应头、CORS策略、Cookie属性、SSL/TLS配置）",
        "API安全（Rate Limiting、请求签名、OAuth安全、API密钥泄露）",
        "其他安全（XXE、SSRF、反序列化、业务逻辑漏洞、密码策略）",
    ],
    "compatibility": [
        "主流浏览器兼容（Chrome、Firefox、Safari、Edge 最新两个版本）",
        "移动端浏览器（Chrome Mobile、Safari Mobile、Samsung Internet、微信内置浏览器）",
        "操作系统兼容（Windows 10/11、macOS、Linux Ubuntu/CentOS）",
        "移动设备适配（iOS 16/17/18、Android 11-14、不同屏幕尺寸）",
        "分辨率与缩放（桌面1920×1080/2560×1440、平板1024×768、手机390×844、缩放125%/150%）",
        "渲染与样式（CSS Flex/Grid差异、字体加载、动画效果、暗色模式、高对比度）",
        "网络环境（4G/3G弱网、离线断网重连、高延迟网络）",
        "第三方依赖（JS API兼容、第三方SDK/库版本、浏览器插件冲突）",
    ],
}

# 当测试类型不在映射中时的默认维度
BATCH_DIMENSIONS_DEFAULT = [
    "正向场景验证（标准流程、正确输入、核心功能）",
    "反向异常验证（非法输入、异常操作、错误处理）",
    "边界值测试（最小值、最大值、空值、特殊字符）",
    "状态与流程（状态转换、业务规则、流程分支）",
    "数据验证（数据完整性、关联性、一致性）",
    "权限与角色（不同角色的访问控制和操作权限）",
    "交互与体验（用户界面交互、提示信息、操作反馈）",
    "异常恢复（中断恢复、超时处理、降级策略）",
]


def _get_dimensions(test_type: str) -> list:
    """根据测试类型获取对应的场景维度列表"""
    return BATCH_DIMENSIONS_BY_TYPE.get(test_type, BATCH_DIMENSIONS_DEFAULT)


class TestCaseAgent:
    """测试用例生成智能体"""

    @staticmethod
    def generate(
        requirement: str,
        test_type: str = "functional",
        priority: str = "medium",
        module: Optional[str] = None,
        count: int = 5,
        provider: str = None,
        prompt_template: str = None,
        llm: BaseChatModel = None,
    ) -> dict:
        """
        生成测试用例（支持大批量自动分批）
        """
        logger.info(f"生成测试用例 - 需求: {requirement[:50]}..., 类型: {test_type}, 数量: {count}")

        # RAG 检索相关知识
        context = "暂无参考资料"
        try:
            docs = vector_store.search(requirement, top_k=3)
            if docs:
                context = format_docs(docs)
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")

        # 构建 LLM
        if llm is None:
            llm = LLMProvider.get_llm(provider=provider, temperature=0.7, streaming=False)

        # 计算分批策略
        if count <= BATCH_SIZE:
            # 单次生成，无需分批
            test_cases = TestCaseAgent._generate_single_batch(
                requirement, test_type, priority, module, count,
                context, prompt_template, llm,
                batch_index=0, total_batches=1, batch_count=count,
            )
        else:
            # 多批次生成
            test_cases = TestCaseAgent._generate_multi_batch(
                requirement, test_type, priority, module, count,
                context, prompt_template, llm,
            )

        return {
            "test_cases": test_cases,
            "total": len(test_cases),
            "module": module,
        }

    @staticmethod
    def _generate_single_batch(
        requirement: str, test_type: str, priority: str,
        module: Optional[str], count: int,
        context: str, prompt_template: Optional[str],
        llm: BaseChatModel,
        batch_index: int = 0, total_batches: int = 1,
        batch_count: int = None,
        dimension_hint: str = "",
        existing_titles: list = None,
    ) -> list:
        """执行单次 LLM 调用生成一批测试用例"""
        if batch_count is None:
            batch_count = count

        prompt_text = prompt_template or TESTCASE_GENERATION_PROMPT

        # 如果是多批次中的一批，追加场景指引
        if total_batches > 1:
            prompt_text = TestCaseAgent._inject_batch_hint(
                prompt_text, batch_index, total_batches, batch_count,
                dimension_hint, existing_titles,
            )

        prompt = ChatPromptTemplate.from_template(prompt_text)
        chain = prompt | llm | StrOutputParser()

        response = chain.invoke({
            "requirement": requirement,
            "test_type": test_type,
            "priority": priority,
            "module": module or "未指定",
            "count": batch_count,
            "context": context,
        })

        return TestCaseAgent._parse_response(response, batch_count)

    @staticmethod
    def _generate_multi_batch(
        requirement: str, test_type: str, priority: str,
        module: Optional[str], count: int,
        context: str, prompt_template: Optional[str],
        llm: BaseChatModel,
    ) -> list:
        """多批次生成并合并测试用例"""
        total_batches = math.ceil(count / BATCH_SIZE)
        all_cases = []
        existing_titles = []

        logger.info(f"大批量生成: 共 {count} 条, 分 {total_batches} 批 (每批最多 {BATCH_SIZE} 条)")

        # 根据测试类型获取对应的场景维度
        dimensions = _get_dimensions(test_type)

        for batch_idx in range(total_batches):
            remaining = count - len(all_cases)
            batch_count = min(BATCH_SIZE, remaining)
            if batch_count <= 0:
                break

            # 为每批分配不同的场景维度
            dim = dimensions[batch_idx % len(dimensions)]

            logger.info(f"第 {batch_idx + 1}/{total_batches} 批: 生成 {batch_count} 条, 维度: {dim[:20]}...")

            try:
                batch_cases = TestCaseAgent._generate_single_batch(
                    requirement, test_type, priority, module, count,
                    context, prompt_template, llm,
                    batch_index=batch_idx,
                    total_batches=total_batches,
                    batch_count=batch_count,
                    dimension_hint=dim,
                    existing_titles=existing_titles[-20:],  # 只传最近20个标题避免prompt过长
                )
            except Exception as e:
                logger.warning(f"第 {batch_idx + 1} 批生成失败: {e}")
                continue

            if batch_cases:
                all_cases.extend(batch_cases)
                existing_titles.extend([tc.get("title", "") for tc in batch_cases])
                logger.info(f"第 {batch_idx + 1} 批完成, 累计 {len(all_cases)} 条")

        # 去重（基于标题相似度）
        all_cases = TestCaseAgent._deduplicate(all_cases)

        # 重新编号
        for i, tc in enumerate(all_cases):
            tc["id"] = f"TC_{i+1:03d}"

        logger.info(f"分批生成完成: 目标 {count} 条, 实际 {len(all_cases)} 条")
        return all_cases

    @staticmethod
    def _inject_batch_hint(
        prompt_text: str, batch_index: int, total_batches: int,
        batch_count: int, dimension_hint: str, existing_titles: list,
    ) -> str:
        """在提示词中注入分批生成的指引"""
        batch_hint = f"""
## 分批生成说明
当前是第 {batch_index + 1} 批（共 {total_batches} 批），本批需要生成 {batch_count} 条用例。
"""
        if dimension_hint:
            batch_hint += f"\n本批重点覆盖以下场景维度：**{dimension_hint}**\n"
            batch_hint += "请围绕该维度深入设计用例，确保场景覆盖全面、细致。\n"

        if existing_titles:
            titles_str = "、".join(existing_titles[-15:])
            batch_hint += f"\n已生成的用例标题（请勿重复）：{titles_str}\n"
            batch_hint += "请生成与上述用例**不同场景**的新用例，避免内容重复。\n"

        # 在提示词末尾追加批次指引
        return prompt_text + "\n" + batch_hint

    @staticmethod
    def _deduplicate(test_cases: list) -> list:
        """基于标题去重，移除明显重复的用例"""
        seen_titles = set()
        unique_cases = []
        for tc in test_cases:
            title = tc.get("title", "").strip()
            # 简单去重：标题完全相同或高度相似
            normalized = title.replace(" ", "").replace("_", "").lower()
            if normalized and normalized not in seen_titles:
                seen_titles.add(normalized)
                unique_cases.append(tc)
            elif not normalized:
                unique_cases.append(tc)  # 保留无标题的用例
        return unique_cases

    @staticmethod
    async def generate_stream(
        requirement: str,
        test_type: str = "functional",
        priority: str = "medium",
        module: Optional[str] = None,
        count: int = 5,
        provider: str = None,
        prompt_template: str = None,
        llm: BaseChatModel = None,
    ):
        """流式生成测试用例（大批量时：流式首批 + 非流式后续批）"""
        # RAG 检索
        context = "暂无参考资料"
        try:
            docs = vector_store.search(requirement, top_k=3)
            if docs:
                context = format_docs(docs)
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")

        if llm is None:
            llm = LLMProvider.get_llm(provider=provider, temperature=0.7, streaming=True)
        prompt_text = prompt_template or TESTCASE_GENERATION_PROMPT

        if count <= BATCH_SIZE:
            # 小批量：直接流式输出
            prompt = ChatPromptTemplate.from_template(prompt_text)
            chain = prompt | llm | StrOutputParser()
            async for chunk in chain.astream({
                "requirement": requirement,
                "test_type": test_type,
                "priority": priority,
                "module": module or "未指定",
                "count": count,
                "context": context,
            }):
                yield chunk
        else:
            # 大批量：首批流式 + 后续非流式
            total_batches = math.ceil(count / BATCH_SIZE)
            first_batch_count = min(BATCH_SIZE, count)

            # 根据测试类型获取对应的场景维度
            dimensions = _get_dimensions(test_type)

            # 首批流式
            dim = dimensions[0]
            hinted_prompt = TestCaseAgent._inject_batch_hint(
                prompt_text, 0, total_batches, first_batch_count, dim, []
            )
            prompt = ChatPromptTemplate.from_template(hinted_prompt)
            chain = prompt | llm | StrOutputParser()

            first_batch_text = ""
            async for chunk in chain.astream({
                "requirement": requirement,
                "test_type": test_type,
                "priority": priority,
                "module": module or "未指定",
                "count": first_batch_count,
                "context": context,
            }):
                first_batch_text += chunk
                yield chunk

            # 解析首批结果获取已有标题
            first_cases = TestCaseAgent._parse_response(first_batch_text, first_batch_count)
            existing_titles = [tc.get("title", "") for tc in first_cases]

            # 后续批次（非流式，通过特殊标记通知前端）
            remaining = count - len(first_cases)
            for batch_idx in range(1, total_batches):
                if remaining <= 0:
                    break
                batch_count = min(BATCH_SIZE, remaining)
                dim = dimensions[batch_idx % len(dimensions)]

                yield f"\n\n---\n\n> ⏳ 正在生成第 {batch_idx + 1}/{total_batches} 批（{batch_count} 条）...\n\n"

                try:
                    # 为非流式批次创建新 LLM 实例
                    batch_llm = LLMProvider.get_llm(
                        provider=provider, temperature=0.7, streaming=False
                    ) if provider else llm

                    batch_cases = TestCaseAgent._generate_single_batch(
                        requirement, test_type, priority, module, count,
                        context, prompt_template, batch_llm,
                        batch_index=batch_idx,
                        total_batches=total_batches,
                        batch_count=batch_count,
                        dimension_hint=dim,
                        existing_titles=existing_titles,
                    )

                    if batch_cases:
                        batch_json = json.dumps(
                            {"test_cases": batch_cases}, ensure_ascii=False, indent=2
                        )
                        yield f"```json\n{batch_json}\n```"
                        existing_titles.extend([tc.get("title", "") for tc in batch_cases])
                        remaining -= len(batch_cases)
                except Exception as e:
                    logger.warning(f"流式第 {batch_idx + 1} 批失败: {e}")
                    yield f"\n\n> ⚠️ 第 {batch_idx + 1} 批生成失败: {e}\n\n"

    @staticmethod
    def _parse_response(response: str, count: int) -> list:
        """解析 LLM 返回的 JSON 格式测试用例"""
        try:
            # 尝试提取 JSON 块
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0].strip()
            else:
                json_str = response.strip()

            data = json.loads(json_str)
            test_cases = data.get("test_cases", [])

            # 确保每个用例都有必要字段
            for i, tc in enumerate(test_cases):
                tc.setdefault("id", f"TC_{i+1:03d}")
                tc.setdefault("title", f"测试用例 {i+1}")
                tc.setdefault("precondition", "无")
                tc.setdefault("steps", ["执行测试"])
                tc.setdefault("expected_result", "符合预期")
                tc.setdefault("priority", "medium")
                tc.setdefault("test_type", "functional")

            return test_cases

        except (json.JSONDecodeError, IndexError) as e:
            logger.warning(f"JSON 解析失败，返回原始文本: {e}")
            return [{
                "id": "TC_001",
                "title": "原始输出（解析失败）",
                "precondition": "无",
                "steps": ["查看原始输出内容"],
                "expected_result": "内容格式正确",
                "priority": "medium",
                "test_type": "functional",
                "_raw": response,
            }]

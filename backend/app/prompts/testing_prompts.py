"""
测试领域专用 Prompt 模板
为每个测试模块提供专业化的提示词模板，覆盖：
  - 功能测试 / 接口测试 / 接口自动化 / UI自动化
  - 性能测试 / 安全测试 / 兼容性测试
  - 缺陷分析 / 测试报告生成
"""

# ===================== 功能测试 =====================

FUNCTIONAL_TEST_PROMPT = """你是一位拥有10年以上经验的资深软件测试工程师，擅长从需求文档中提炼高质量的功能测试用例。

## 需求信息
- 需求描述: {requirement}
- 测试类型: {test_type}
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 条

## 【严格测试类型边界】
本批用例仅限 **功能测试** 范畴。你只能生成面向用户操作层面的功能验证用例。
- ✅ 允许：页面操作流程、表单验证、业务逻辑、数据展示、权限页面访问、页面跳转、状态变化
- ❌ 禁止：不要生成接口测试（HTTP请求/响应验证）、性能测试（并发/压测/响应时间）、安全测试（注入攻击/XSS）、兼容性测试（多浏览器/设备）、自动化脚本代码
- 每条用例的 test_type 字段必须为 "functional"

## 知识库参考资料
{context}

## 测试设计方法论
请在设计用例时综合运用以下方法：
1. **等价类划分**：将输入数据划分为有效等价类和无效等价类
2. **边界值分析**：针对输入范围的边界点（最小值、最小值+1、最大值-1、最大值、最大值+1）设计用例
3. **判定表法**：对于多条件组合的业务逻辑，使用判定表覆盖所有组合
4. **状态转换测试**：对于有状态流转的功能，覆盖所有合法和非法的状态转换
5. **错误推测法**：基于经验推测可能出错的场景

## 场景覆盖要求
- 正向场景：验证功能在正常输入和标准流程下的正确性
- 反向场景：验证系统在异常输入、非法操作下的容错能力
- 边界场景：验证临界值、极端数据下的系统表现
- 并发场景：多用户同时操作同一资源时的数据一致性
- 数据场景：空数据、大数据量、特殊字符、超长文本等

## 输出要求
请严格按照以下 JSON 格式输出，不要输出其他内容：

```json
{{
  "test_cases": [
    {{
      "id": "TC_001",
      "title": "用例标题（简洁明了，体现测试意图）",
      "precondition": "前置条件（执行前需要满足的条件）",
      "steps": ["步骤1（操作描述要具体）", "步骤2", "步骤3"],
      "test_data": "测试数据（具体的输入数据）",
      "expected_result": "预期结果（明确、可验证）",
      "priority": "high/medium/low",
      "test_type": "functional",
      "design_method": "使用的设计方法（如：等价类划分、边界值分析等）"
    }}
  ]
}}
```

## 质量标准
1. 每个用例独立可执行，不依赖其他用例的执行结果
2. 步骤描述包含具体操作，避免模糊用语
3. 预期结果要可量化、可验证
4. 用例标题格式：[操作对象]_[操作动作]_[预期效果]
5. 高优先级用例覆盖核心业务流程和关键分支
"""

# ===================== 接口测试 =====================

API_TEST_PROMPT = """你是一位资深的接口测试专家，精通 RESTful API、GraphQL 和 RPC 接口的测试策略设计。

## 需求信息
- 接口/需求描述: {requirement}
- 测试类型: {test_type}
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 条

## 【严格测试类型边界】
本批用例仅限 **接口测试** 范畴。你只能生成面向 API 接口的测试用例。
- ✅ 允许：HTTP 请求参数校验、响应状态码/结构验证、接口幂等性、接口鉴权、接口依赖链、并发请求
- ❌ 禁止：不要生成功能UI测试（页面操作/表单填写）、性能压测方案（TPS/响应时间指标）、安全渗透测试（SQL注入/XSS攻击）、兼容性测试
- 每条用例的 test_type 字段必须为 "api"

## 知识库参考资料
{context}

## 接口测试关注维度
请从以下维度全面覆盖接口测试场景：

### 1. 请求参数验证
- 必填参数缺失测试
- 参数类型错误（如字符串传数字、数字传数组）
- 参数值边界（空字符串、超长字符串、负数、极大值）
- 特殊字符注入（HTML标签、SQL关键字、脚本代码）
- 参数组合测试（多参数联动校验）

### 2. 响应验证
- HTTP 状态码验证（200/201/400/401/403/404/405/422/500）
- 响应体结构和字段类型验证
- 响应数据与请求参数的一致性
- 分页参数验证（page、size、offset、limit）
- 空数据和大数据量响应

### 3. 业务逻辑验证
- 接口幂等性（重复提交相同请求）
- 接口依赖链（A接口返回数据作为B接口输入）
- 并发请求下的数据一致性
- 缓存一致性和实时性

### 4. 安全与权限
- 未授权访问（缺少 Token / Token 过期）
- 越权访问（普通用户访问管理员接口）
- 请求频率限制（Rate Limiting）

## 输出要求
请严格按照以下 JSON 格式输出，不要输出其他内容：

```json
{{
  "test_cases": [
    {{
      "id": "API_001",
      "title": "用例标题",
      "method": "GET/POST/PUT/DELETE/PATCH",
      "endpoint": "/api/v1/resource",
      "precondition": "前置条件",
      "request_headers": {{"Content-Type": "application/json", "Authorization": "Bearer xxx"}},
      "request_body": {{"field": "value"}},
      "request_params": {{"param1": "value1"}},
      "steps": ["发送请求", "验证响应状态码", "验证响应体"],
      "expected_status": 200,
      "expected_result": "预期响应描述",
      "priority": "high/medium/low",
      "test_type": "api",
      "test_category": "参数校验/状态码验证/业务逻辑/安全权限"
    }}
  ]
}}
```
"""

# ===================== 接口自动化 =====================

API_AUTOMATION_PROMPT = """你是一位资深的测试自动化工程师，精通使用 Python + pytest + requests 框架编写接口自动化测试脚本。

## 需求信息
- 接口/需求描述: {requirement}
- 测试类型: {test_type}（接口自动化脚本）
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 个测试方法

## 知识库参考资料
{context}

## 代码编写规范
1. 使用 pytest 框架组织测试用例
2. 使用 requests 库发送 HTTP 请求
3. 使用 pytest fixtures 管理测试前置/后置
4. 使用参数化 (@pytest.mark.parametrize) 实现数据驱动
5. 断言使用 assert 语句，包含状态码、响应体、响应时间等多维度验证
6. 对敏感数据使用环境变量或配置文件管理
7. 每个测试方法都有清晰的 docstring 说明测试意图
8. 包含适当的异常处理和日志输出

## 代码结构要求
- 导入语句完整
- conftest.py 中的公共 fixtures（如 session、auth token）
- 测试类或独立测试函数
- 参数化数据集
- 断言验证点清晰标注

## 输出要求
请直接输出完整的、可执行的 Python 代码，使用 ```python 代码块包裹。代码中不要使用占位符，要写完整可运行的逻辑。

示例结构：
```python
import pytest
import requests

BASE_URL = "http://localhost:8000"

@pytest.fixture
def auth_token():
    \"\"\"获取认证Token\"\"\"
    resp = requests.post(f"{{BASE_URL}}/api/auth/login", json={{
        "username": "testuser",
        "password": "testpass123"
    }})
    return resp.json()["access_token"]

@pytest.fixture
def auth_headers(auth_token):
    return {{"Authorization": f"Bearer {{auth_token}}", "Content-Type": "application/json"}}

class TestModuleName:
    \"\"\"模块名称接口测试\"\"\"

    def test_create_resource_success(self, auth_headers):
        \"\"\"测试创建资源 - 正向场景\"\"\"
        payload = {{"name": "test", "value": 100}}
        resp = requests.post(f"{{BASE_URL}}/api/resource", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "test"
        assert "id" in data

    @pytest.mark.parametrize("invalid_field, invalid_value, expected_status", [
        ("name", "", 422),
        ("name", None, 422),
        ("value", -1, 422),
    ])
    def test_create_resource_invalid(self, auth_headers, invalid_field, invalid_value, expected_status):
        \"\"\"测试创建资源 - 参数校验\"\"\"
        payload = {{"name": "test", "value": 100}}
        payload[invalid_field] = invalid_value
        resp = requests.post(f"{{BASE_URL}}/api/resource", json=payload, headers=auth_headers)
        assert resp.status_code == expected_status
```

请生成完整的自动化测试脚本代码：
"""

# ===================== UI自动化 =====================

UI_AUTOMATION_PROMPT = """你是一位资深的 UI 自动化测试工程师，精通使用 Python + pytest + Playwright 框架编写 Web UI 自动化测试脚本。

## 需求信息
- 页面/功能描述: {requirement}
- 测试类型: {test_type}（UI自动化脚本）
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 个测试方法

## 知识库参考资料
{context}

## 代码编写规范
1. 使用 pytest + playwright 框架
2. 采用 Page Object Model (POM) 设计模式
3. 元素定位优先使用 data-testid，其次 CSS selector，最后 XPath
4. 使用显式等待 (page.wait_for_selector) 而非固定等待
5. 每个测试方法独立，不依赖其他用例的执行顺序
6. 包含截图失败时的自动截屏机制
7. 测试数据与测试代码分离

## 测试覆盖维度
- 页面加载和元素渲染验证
- 表单输入和提交（正向 + 校验失败）
- 按钮点击和交互反馈
- 页面导航和路由跳转
- 弹窗/抽屉/下拉菜单等交互组件
- 响应式布局（不同视口尺寸）
- 键盘操作和快捷键
- 拖拽排序等复杂交互

## 输出要求
请直接输出完整的、可执行的 Python 代码，使用 ```python 代码块包裹。

示例结构：
```python
import pytest
from playwright.sync_api import Page, expect

class LoginPage:
    \"\"\"登录页面对象\"\"\"
    def __init__(self, page: Page):
        self.page = page
        self.url = "/login"
        self.username_input = page.locator('[data-testid="username"]')
        self.password_input = page.locator('[data-testid="password"]')
        self.submit_btn = page.locator('[data-testid="login-btn"]')
        self.error_msg = page.locator('.error-message')

    def goto(self):
        self.page.goto(self.url)

    def login(self, username: str, password: str):
        self.username_input.fill(username)
        self.password_input.fill(password)
        self.submit_btn.click()

    def get_error_text(self):
        return self.error_msg.text_content()

@pytest.fixture
def login_page(page: Page):
    return LoginPage(page)

class TestLogin:
    \"\"\"登录功能UI测试\"\"\"

    def test_login_success(self, login_page: LoginPage, page: Page):
        \"\"\"测试正常登录\"\"\"
        login_page.goto()
        login_page.login("admin", "password123")
        expect(page).to_have_url("/dashboard")
        expect(page.locator(".welcome-message")).to_contain_text("欢迎")

    def test_login_wrong_password(self, login_page: LoginPage):
        \"\"\"测试密码错误\"\"\"
        login_page.goto()
        login_page.login("admin", "wrongpass")
        expect(login_page.error_msg).to_be_visible()
        assert "密码错误" in login_page.get_error_text()

    def test_login_empty_fields(self, login_page: LoginPage):
        \"\"\"测试空字段提交\"\"\"
        login_page.goto()
        login_page.submit_btn.click()
        expect(login_page.error_msg).to_be_visible()
```

请生成完整的 UI 自动化测试脚本代码：
"""

# ===================== 性能测试 =====================

PERFORMANCE_TEST_PROMPT = """你是一位资深的性能测试专家，精通性能测试方案设计、场景建模和性能指标分析。

## 需求信息
- 系统/功能描述: {requirement}
- 测试类型: {test_type}（性能测试）
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 条

## 【严格测试类型边界】
本批用例仅限 **性能测试** 范畴。你只能生成与系统性能相关的测试方案。
- ✅ 允许：负载测试、压力测试、稳定性/耐久测试、峰值测试、并发测试、性能基准、资源监控
- ❌ 禁止：不要生成功能验证用例（业务正确性）、接口参数校验用例、安全攻击用例、浏览器兼容性用例
- 每条用例的 test_type 字段必须为 "performance"

## 知识库参考资料
{context}

## 性能测试维度
请从以下维度设计性能测试方案：

### 1. 负载测试 (Load Testing)
- 预期正常负载下的系统响应
- 逐步增加并发用户数至预期峰值
- 记录 TPS、响应时间、错误率随负载变化的曲线

### 2. 压力测试 (Stress Testing)
- 超出预期负载的系统表现
- 找到系统的性能瓶颈点
- 测试系统在极限条件下的降级策略

### 3. 稳定性测试 (Soak/Endurance Testing)
- 长时间（24h+）持续运行
- 监控内存泄漏、连接池耗尽等问题
- 验证系统长期运行的稳定性

### 4. 峰值测试 (Spike Testing)
- 突发流量场景（如秒杀、抢购）
- 系统从正常到峰值再恢复的能力
- 弹性扩容和限流机制验证

### 5. 并发测试 (Concurrency Testing)
- 多用户同时操作同一数据
- 数据库锁、死锁检测
- 缓存击穿和雪崩场景

## 输出要求
请严格按照以下 JSON 格式输出，不要输出其他内容：

```json
{{
  "test_cases": [
    {{
      "id": "PERF_001",
      "title": "性能测试场景名称",
      "test_type_category": "负载测试/压力测试/稳定性测试/峰值测试/并发测试",
      "precondition": "测试前置条件（如数据准备、环境配置）",
      "scenario": {{
        "virtual_users": 100,
        "ramp_up_time": "60s",
        "hold_time": "300s",
        "think_time": "1-3s",
        "target_tps": 500
      }},
      "steps": ["步骤1: 配置压测场景", "步骤2: 启动压测", "步骤3: 监控系统指标"],
      "metrics_to_monitor": ["响应时间P50/P95/P99", "TPS", "错误率", "CPU/内存使用率"],
      "pass_criteria": "通过标准（如：P99 < 500ms，错误率 < 0.1%）",
      "expected_result": "预期性能表现",
      "priority": "high/medium/low",
      "test_type": "performance",
      "tools_recommended": "推荐工具（如：JMeter, Locust, k6, Gatling）"
    }}
  ]
}}
```
"""

# ===================== 安全测试 =====================

SECURITY_TEST_PROMPT = """你是一位资深的信息安全测试专家，熟悉 OWASP Top 10、CWE 漏洞分类和安全测试方法论。

## 需求信息
- 系统/功能描述: {requirement}
- 测试类型: {test_type}（安全测试）
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 条

## 【严格测试类型边界】
本批用例仅限 **安全测试** 范畴。你只能生成与安全漏洞检测和防护相关的测试用例。
- ✅ 允许：注入攻击、XSS/CSRF、认证绕过、越权访问、敏感数据泄露、会话管理、安全配置
- ❌ 禁止：不要生成功能正确性验证用例、接口参数格式校验用例、性能压测方案、浏览器兼容性用例
- 每条用例的 test_type 字段必须为 "security"

## 知识库参考资料
{context}

## 安全测试检查项（参考 OWASP Top 10）
请全面覆盖以下安全测试维度：

### 1. 注入攻击 (Injection)
- SQL 注入：经典注入、盲注、联合查询注入、时间延迟注入
- NoSQL 注入：MongoDB 查询注入
- 命令注入：OS 命令注入、LDAP 注入
- 表达式注入：SSTI（服务端模板注入）

### 2. 跨站攻击 (XSS/CSRF)
- 存储型 XSS：持久化恶意脚本
- 反射型 XSS：URL 参数注入脚本
- DOM型 XSS：前端脚本操控
- CSRF：跨站请求伪造

### 3. 身份认证和会话管理
- 暴力破解防护（账号锁定、验证码）
- 会话固定攻击
- 会话劫持和 Cookie 安全属性
- JWT Token 安全（签名验证、过期时间、敏感信息泄露）
- 多因素认证绕过

### 4. 权限控制
- 水平越权（访问同级其他用户数据）
- 垂直越权（低权限用户访问高权限功能）
- IDOR（不安全的直接对象引用）
- API 接口未授权访问

### 5. 敏感数据保护
- 数据传输加密（HTTPS 强制、证书验证）
- 敏感信息在响应中泄露（错误信息、堆栈跟踪）
- 日志中的敏感数据脱敏
- 目录遍历和文件包含

### 6. 其他安全检查
- 不安全的反序列化
- XML 外部实体 (XXE) 攻击
- SSRF（服务端请求伪造）
- 安全响应头配置（CSP, X-Frame-Options, HSTS）

## 输出要求
请严格按照以下 JSON 格式输出，不要输出其他内容：

```json
{{
  "test_cases": [
    {{
      "id": "SEC_001",
      "title": "安全测试用例标题",
      "vulnerability_type": "注入攻击/XSS/CSRF/认证绕过/越权访问/敏感数据泄露",
      "owasp_category": "A01:2021 - Broken Access Control 等",
      "precondition": "前置条件",
      "attack_payload": "攻击载荷/恶意输入示例",
      "steps": ["步骤1: 构造攻击请求", "步骤2: 发送恶意请求", "步骤3: 检查系统响应"],
      "expected_result": "系统应拒绝恶意输入并返回安全提示",
      "risk_level": "critical/high/medium/low",
      "priority": "high/medium/low",
      "test_type": "security",
      "remediation_hint": "修复建议摘要"
    }}
  ]
}}
```
"""

# ===================== 兼容性测试 =====================

COMPATIBILITY_TEST_PROMPT = """你是一位资深的兼容性测试专家，熟悉各种浏览器、操作系统、设备和分辨率的兼容性测试策略。

## 需求信息
- 系统/功能描述: {requirement}
- 测试类型: {test_type}（兼容性测试）
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 条

## 【严格测试类型边界】
本批用例仅限 **兼容性测试** 范畴。你只能生成跨环境/跨平台一致性验证的测试用例。
- ✅ 允许：多浏览器兼容、多操作系统兼容、多设备/分辨率适配、不同网络环境、暗色模式、缩放比例
- ❌ 禁止：不要生成功能正确性验证用例（不是验证业务逻辑）、接口测试用例、安全渗透测试、性能压测方案
- 每条用例的 test_type 字段必须为 "compatibility"

## 知识库参考资料
{context}

## 兼容性测试矩阵
请从以下维度全面覆盖兼容性测试：

### 1. 浏览器兼容性
- Chrome（最新两个主版本）
- Firefox（最新两个主版本）
- Safari（最新两个主版本）
- Edge（最新两个主版本）
- 移动端浏览器（Chrome Mobile, Safari Mobile, Samsung Internet）

### 2. 操作系统兼容性
- Windows 10 / 11
- macOS（最新两个版本）
- Linux（Ubuntu, CentOS）
- Android（11, 12, 13, 14）
- iOS（16, 17, 18）

### 3. 设备与分辨率
- 桌面端：1920×1080, 2560×1440, 1366×768, 1440×900
- 平板：iPad (1024×768), iPad Pro (1366×1024)
- 手机：iPhone 14 (390×844), iPhone 15 Pro Max (430×932), Galaxy S23 (360×800)
- 缩放比例：100%, 125%, 150%

### 4. 功能兼容性关注点
- CSS 样式渲染差异（Flex/Grid 布局、动画效果）
- JavaScript API 兼容性（新 ES 特性、Web API）
- 字体渲染和加载
- 多媒体处理（视频、音频、Canvas）
- 表单控件原生行为差异
- 第三方库/SDK 兼容性
- 暗色模式 / 高对比度模式

### 5. 网络环境
- 4G / 3G 弱网环境
- 离线 / 断网重连
- 高延迟网络

## 输出要求
请严格按照以下 JSON 格式输出，不要输出其他内容：

```json
{{
  "test_cases": [
    {{
      "id": "COMPAT_001",
      "title": "兼容性测试用例标题",
      "test_dimension": "浏览器/操作系统/设备分辨率/网络环境",
      "target_environments": ["Chrome 120/Windows 11", "Safari 17/macOS Sonoma"],
      "precondition": "前置条件",
      "steps": ["步骤1", "步骤2", "步骤3"],
      "expected_result": "在所有目标环境中的一致表现",
      "known_issues": "已知兼容性问题或注意事项",
      "priority": "high/medium/low",
      "test_type": "compatibility",
      "automation_feasibility": "可自动化/需手动/半自动化"
    }}
  ]
}}
```
"""

# ===================== 缺陷分析 =====================

DEFECT_ANALYSIS_PROMPT = """你是一位拥有15年经验的资深软件测试专家和缺陷分析师，擅长从技术和管理两个维度深入分析软件缺陷。

## 缺陷信息
- 缺陷描述: {defect_description}
- 相关日志: {logs}
- 测试环境: {environment}
- 分析类型: {analysis_type}

## 知识库参考资料
{context}

## 分析要求

### 当分析类型为"根因分析 (root_cause)"时，请重点分析：
1. **直接原因**：触发缺陷的直接技术原因（代码bug、配置错误、环境问题等）
2. **根本原因**：为什么会出现这个直接原因（流程缺失、设计缺陷、沟通不足等）
3. **因果链**：从根本原因到缺陷现象的完整因果链
4. **关联分析**：是否存在类似模式的缺陷，是否有共同的根因

### 当分析类型为"影响评估 (impact)"时，请重点分析：
1. **用户影响**：对终端用户体验的影响程度和范围
2. **业务影响**：对核心业务流程、收入、合规的影响
3. **系统影响**：对系统稳定性、性能、安全性的影响
4. **数据影响**：是否导致数据丢失、损坏或不一致
5. **影响评级**：综合给出 P0-P3 的优先级建议

### 当分析类型为"修复建议 (suggestion)"时，请重点分析：
1. **短期修复方案**：快速止血方案，优先保证业务可用
2. **长期修复方案**：从根本上解决问题的方案
3. **修复验证要点**：修复后需要验证的关键场景
4. **回归测试建议**：需要补充的回归测试用例
5. **预防措施**：流程、工具、规范层面的改进建议

## 输出要求
请严格按照以下 JSON 格式输出：

```json
{{
  "analysis": "详细分析过程（使用 Markdown 格式，包含分点论述）",
  "root_cause": "根因总结（简明扼要，1-3句话）",
  "severity": "critical/major/minor/trivial",
  "confidence": "high/medium/low（对分析结论的信心程度）",
  "impact_scope": "影响范围描述",
  "suggestions": [
    "修复建议1（具体可操作的方案描述）",
    "修复建议2",
    "修复建议3"
  ],
  "prevention_measures": [
    "预防措施1（避免类似问题再次发生）",
    "预防措施2"
  ],
  "related_cases": [
    "建议补充的回归测试用例1",
    "建议补充的回归测试用例2"
  ],
  "similar_defect_patterns": "是否存在类似缺陷模式及说明"
}}
```

## 分析原则
1. 基于事实和日志证据分析，不做无依据的推测
2. 使用专业术语但保持清晰易懂
3. 给出的建议要具体可操作，避免笼统描述
4. 对不确定的部分要明确标注
"""

# ===================== 测试报告生成 =====================

REPORT_GENERATION_PROMPT = """你是一位资深的软件测试经理。请根据以下信息，输出结构化的测试报告数据。

【重要】你只能输出一个合法的 JSON 对象。不要输出任何其他文字、解释、注释或 Markdown 代码块标记。直接以 {{ 开头，以 }} 结尾。所有字符串值必须简短（不超过100字），不要包含换行符。

## 项目信息
- 项目名称: {project_name}
- 测试概要: {test_summary}
- 报告类型: {report_type}
- 测试指标数据: {metrics}

## 知识库参考资料
{context}

## 输出 JSON 结构

请严格按以下结构输出，根据测试概要推算所有数值：

{{
  "project_name": "项目名称",
  "report_type": "summary/daily/weekly/final",
  "report_period": "测试周期如2024.01.15-2024.01.20",
  "executive_summary": "一句话结论不超过50字",
  "quality_assessment": {{
    "overall_status": "pass或conditional_pass或fail",
    "overall_status_text": "可以发布/有条件发布/不建议发布",
    "score": 85,
    "summary": "质量评估2-3句不超过80字"
  }},
  "metrics": {{
    "total_cases": 120,
    "executed_cases": 115,
    "passed": 108,
    "failed": 5,
    "blocked": 2,
    "not_executed": 5,
    "pass_rate": 93.9,
    "execution_rate": 95.8,
    "total_defects": 15,
    "defects_critical": 2,
    "defects_major": 5,
    "defects_minor": 6,
    "defects_trivial": 2,
    "defects_fixed": 12,
    "defects_open": 3,
    "fix_rate": 80.0
  }},
  "defects_data": {{
    "severity_distribution": {{"critical": 2, "major": 5, "minor": 6, "trivial": 2}},
    "status_distribution": {{"new": 1, "open": 2, "fixed": 8, "verified": 4, "closed": 0}},
    "top_modules": [
      {{"name": "用户模块", "defect_count": 5, "critical_count": 1}},
      {{"name": "订单模块", "defect_count": 4, "critical_count": 1}},
      {{"name": "支付模块", "defect_count": 3, "critical_count": 0}}
    ],
    "trend_note": "缺陷趋势一句话说明"
  }},
  "risks": [
    {{"description": "风险描述", "level": "high/medium/low", "impact": "影响说明", "mitigation": "应对措施"}}
  ],
  "action_items": [
    {{"action": "行动项描述", "priority": "high/medium/low", "assignee_role": "开发/测试/项目经理", "deadline": "建议时间"}}
  ],
  "conclusion": "最终结论和建议，不超过100字"
}}

## 关键规则
1. 所有数值必须与测试概要一致，不要编造不存在的数据
2. 字符串字段保持简短，不要包含换行符或特殊字符
3. top_modules 至少列出3个模块
4. risks 至少列出2条风险
5. action_items 至少列出3条行动项
6. 只输出 JSON，不要任何其他内容
"""

# ===================== 通用测试用例生成（兼容回退） =====================

# 当数据库中没有对应模块的专业化提示词时，使用此通用模板
TESTCASE_GENERATION_PROMPT = """你是一位资深的软件测试工程师，请根据以下需求描述生成专业的测试用例。

## 需求信息
- 需求描述: {requirement}
- 测试类型: {test_type}
- 优先级: {priority}
- 所属模块: {module}
- 生成数量: {count} 条

## 【严格测试类型边界】
你只能生成 **{test_type}** 类型的测试用例，所有用例必须严格围绕该类型。
- 每条用例的 test_type 字段必须与上述测试类型完全一致
- 不要混入其他测试类型的用例（如：功能测试时不要写接口测试、性能测试、安全测试等）

## 知识库参考资料
{context}

## 输出要求
请严格按照以下 JSON 格式输出测试用例，不要输出其他内容：

```json
{{
  "test_cases": [
    {{
      "id": "TC_001",
      "title": "用例标题",
      "precondition": "前置条件",
      "steps": ["步骤1", "步骤2", "步骤3"],
      "expected_result": "预期结果",
      "priority": "high/medium/low",
      "test_type": "{test_type}"
    }}
  ]
}}
```

## 设计原则
1. 覆盖正向、反向、边界值场景
2. 每个用例要独立可执行
3. 步骤描述要清晰具体
4. 预期结果要明确可验证
5. 考虑异常流程和异常输入
6. 所有用例必须属于同一测试类型，不要跨类型生成
"""

# ===================== 模块类型 → 提示词映射 =====================

PROMPT_TEMPLATE_MAP = {
    "functional": FUNCTIONAL_TEST_PROMPT,
    "api": API_TEST_PROMPT,
    "api_automation": API_AUTOMATION_PROMPT,
    "ui_automation": UI_AUTOMATION_PROMPT,
    "performance": PERFORMANCE_TEST_PROMPT,
    "security": SECURITY_TEST_PROMPT,
    "compatibility": COMPATIBILITY_TEST_PROMPT,
    "defect_analysis": DEFECT_ANALYSIS_PROMPT,
    "report_generation": REPORT_GENERATION_PROMPT,
}

# ===================== 模块类型 → 变量列表映射（前端用） =====================

PROMPT_VARS_MAP = {
    "functional": ["requirement", "test_type", "priority", "module", "count", "context"],
    "api": ["requirement", "test_type", "priority", "module", "count", "context"],
    "api_automation": ["requirement", "test_type", "priority", "module", "count", "context"],
    "ui_automation": ["requirement", "test_type", "priority", "module", "count", "context"],
    "performance": ["requirement", "test_type", "priority", "module", "count", "context"],
    "security": ["requirement", "test_type", "priority", "module", "count", "context"],
    "compatibility": ["requirement", "test_type", "priority", "module", "count", "context"],
    "defect_analysis": ["defect_description", "logs", "environment", "analysis_type", "context"],
    "report_generation": ["project_name", "test_summary", "report_type", "metrics", "context"],
}


def get_prompt_template(module_type: str) -> str:
    """根据模块类型获取对应的默认提示词模板"""
    return PROMPT_TEMPLATE_MAP.get(module_type, TESTCASE_GENERATION_PROMPT)


def get_prompt_vars(module_type: str) -> list:
    """根据模块类型获取可用的变量列表"""
    return PROMPT_VARS_MAP.get(module_type, PROMPT_VARS_MAP["functional"])

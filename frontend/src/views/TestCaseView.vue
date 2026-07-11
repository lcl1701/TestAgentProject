<template>
  <div class="testcase-view">
    <el-row :gutter="20">
      <!-- 左侧：输入表单 -->
      <el-col :span="8">
        <div class="feature-card">
          <h4 style="margin-bottom: 16px;">需求信息</h4>
          <el-form :model="form" label-position="top">
            <!-- 输入方式切换 -->
            <el-form-item label="需求来源">
              <el-radio-group v-model="inputMode" size="default">
                <el-radio-button value="manual">手动输入</el-radio-button>
                <el-radio-button value="document">上传文档</el-radio-button>
              </el-radio-group>
            </el-form-item>

            <!-- 文档上传模式 -->
            <div v-if="inputMode === 'document'" class="doc-upload-section">
              <el-upload
                drag
                :auto-upload="false"
                :show-file-list="false"
                accept=".pdf,.docx,.doc,.txt,.md,.csv"
                :before-upload="beforeDocUpload"
                :on-change="handleDocUpload"
                v-loading="parseLoading"
                class="doc-upload-area"
              >
                <el-icon :size="40" color="#409eff"><Upload /></el-icon>
                <div class="el-upload__text">
                  将文件拖到此处，或 <em>点击上传</em>
                </div>
                <template #tip>
                  <div class="el-upload__tip">
                    支持 PDF、Word、TXT、Markdown、CSV 格式，最大 50MB
                  </div>
                </template>
              </el-upload>

              <!-- 解析结果预览 -->
              <div v-if="parsedContent" class="parsed-preview">
                <div class="parsed-header">
                  <span class="parsed-filename">{{ parsedFilename }}</span>
                  <div>
                    <el-button size="small" type="primary" @click="useDocContent">
                      使用此内容
                    </el-button>
                    <el-button size="small" @click="clearParsedContent">清空</el-button>
                  </div>
                </div>
                <el-input
                  v-model="parsedContent"
                  type="textarea"
                  :rows="6"
                  placeholder="解析内容预览（可编辑）"
                  class="parsed-textarea"
                />
                <div class="parsed-stats">
                  共 {{ parsedContent.length }} 字符
                </div>
              </div>
            </div>

            <!-- 手动输入模式 -->
            <el-form-item v-if="inputMode === 'manual'" label="需求描述">
              <el-input
                v-model="form.requirement"
                type="textarea"
                :rows="5"
                placeholder="请描述需要测试的功能点或需求，或从文档导入..."
              />
            </el-form-item>

            <el-form-item label="所属模块">
              <el-input v-model="form.module" placeholder="如：用户登录、订单管理" />
            </el-form-item>
            <el-row :gutter="12">
              <el-col :span="12">
                <el-form-item label="测试类型">
                  <el-select v-model="form.test_type" style="width: 100%" @change="onTestTypeChange">
                    <el-option label="功能测试" value="functional" />
                    <el-option label="接口测试" value="api" />
                    <el-option label="接口自动化" value="api_automation" />
                    <el-option label="UI自动化" value="ui_automation" />
                    <el-option label="性能测试" value="performance" />
                    <el-option label="安全测试" value="security" />
                    <el-option label="兼容性测试" value="compatibility" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="优先级">
                  <el-select v-model="form.priority" style="width: 100%">
                    <el-option label="高" value="high" />
                    <el-option label="中" value="medium" />
                    <el-option label="低" value="low" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="生成数量">
              <el-input-number v-model="form.count" :min="1" :max="200" :step="5" />
              <div v-if="form.count > 25" style="font-size: 12px; color: #e6a23c; margin-top: 4px;">
                大批量生成将自动分批执行（每批25条），可能需要较长时间
              </div>
            </el-form-item>

            <!-- 自动化类型提示 -->
            <el-alert
              v-if="isAutomationType"
              :title="automationTip"
              type="info"
              :closable="false"
              show-icon
              style="margin-bottom: 12px;"
            />

            <el-button type="primary" @click="generate" :loading="loading" style="width: 100%">
              <el-icon><MagicStick /></el-icon>
              {{ isAutomationType ? '生成自动化脚本' : '设计用例' }}
            </el-button>
          </el-form>
        </div>
      </el-col>

      <!-- 右侧：结果展示 -->
      <el-col :span="16">
        <div class="feature-card" style="min-height: 500px;">
          <div v-if="!testCases.length && !codeOutput" class="empty-hint">
            <el-icon :size="48" color="#c0c4cc"><Document /></el-icon>
            <p>输入需求描述或上传需求文档，AI将为你自动设计{{ isAutomationType ? '自动化测试脚本' : '测试用例' }}</p>
          </div>

          <!-- 自动化脚本输出（代码展示） -->
          <div v-if="codeOutput">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
              <h4>{{ form.test_type === 'api_automation' ? '接口自动化测试脚本' : 'UI自动化测试脚本' }}</h4>
              <div class="export-buttons">
                <el-button size="small" type="primary" @click="copyCode">
                  <el-icon><CopyDocument /></el-icon> 复制代码
                </el-button>
                <el-button size="small" type="success" @click="downloadCode">
                  <el-icon><Download /></el-icon> 下载脚本
                </el-button>
              </div>
            </div>
            <div class="code-block">
              <pre><code>{{ codeOutput }}</code></pre>
            </div>
          </div>

          <!-- JSON 测试用例展示 -->
          <div v-else-if="testCases.length">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
              <h4>生成的测试用例 (共 {{ testCases.length }} 条)</h4>
              <div class="export-buttons">
                <el-dropdown @command="handleExport">
                  <el-button type="success" size="small">
                    <el-icon><Download /></el-icon> 导出用例
                    <el-icon style="margin-left: 4px;"><ArrowDown /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="json">
                        <el-icon><Document /></el-icon> 导出 JSON
                      </el-dropdown-item>
                      <el-dropdown-item command="csv">
                        <el-icon><Grid /></el-icon> 导出 CSV
                      </el-dropdown-item>
                      <el-dropdown-item command="excel">
                        <el-icon><Tickets /></el-icon> 导出 Excel
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </div>

            <el-collapse accordion>
              <el-collapse-item
                v-for="(tc, idx) in testCases"
                :key="idx"
                :name="idx"
              >
                <template #title>
                  <div class="tc-title">
                    <el-tag
                      :type="tc.priority === 'high' ? 'danger' : tc.priority === 'medium' ? 'warning' : 'info'"
                      size="small"
                    >
                      {{ tc.priority }}
                    </el-tag>
                    <el-tag type="primary" size="small" style="margin-left: 8px;">{{ testTypeLabel(tc.test_type) }}</el-tag>
                    <span style="margin-left: 8px;">{{ tc.id }} - {{ tc.title }}</span>
                  </div>
                </template>
                <div class="tc-detail">
                  <p><strong>前置条件：</strong>{{ tc.precondition }}</p>

                  <!-- 接口测试额外字段 -->
                  <template v-if="tc.method">
                    <p><strong>请求方法：</strong><el-tag size="small">{{ tc.method }}</el-tag></p>
                    <p v-if="tc.endpoint"><strong>接口地址：</strong><code>{{ tc.endpoint }}</code></p>
                  </template>

                  <!-- 安全测试额外字段 -->
                  <template v-if="tc.vulnerability_type">
                    <p><strong>漏洞类型：</strong><el-tag type="danger" size="small">{{ tc.vulnerability_type }}</el-tag></p>
                    <p v-if="tc.owasp_category"><strong>OWASP分类：</strong>{{ tc.owasp_category }}</p>
                    <p v-if="tc.attack_payload"><strong>攻击载荷：</strong><code>{{ tc.attack_payload }}</code></p>
                  </template>

                  <!-- 性能测试额外字段 -->
                  <template v-if="tc.scenario">
                    <p><strong>测试场景：</strong></p>
                    <ul>
                      <li v-if="tc.scenario.virtual_users">虚拟用户数: {{ tc.scenario.virtual_users }}</li>
                      <li v-if="tc.scenario.ramp_up_time">加压时间: {{ tc.scenario.ramp_up_time }}</li>
                      <li v-if="tc.scenario.hold_time">持续时间: {{ tc.scenario.hold_time }}</li>
                      <li v-if="tc.scenario.target_tps">目标TPS: {{ tc.scenario.target_tps }}</li>
                    </ul>
                    <p v-if="tc.pass_criteria"><strong>通过标准：</strong>{{ tc.pass_criteria }}</p>
                  </template>

                  <!-- 兼容性测试额外字段 -->
                  <template v-if="tc.target_environments">
                    <p><strong>目标环境：</strong>
                      <el-tag v-for="env in tc.target_environments" :key="env" size="small" style="margin: 2px;">{{ env }}</el-tag>
                    </p>
                  </template>

                  <p><strong>测试步骤：</strong></p>
                  <ol>
                    <li v-for="(step, sIdx) in tc.steps" :key="sIdx">{{ step }}</li>
                  </ol>

                  <!-- 测试数据 -->
                  <p v-if="tc.test_data"><strong>测试数据：</strong><code>{{ typeof tc.test_data === 'object' ? JSON.stringify(tc.test_data) : tc.test_data }}</code></p>

                  <p><strong>预期结果：</strong>{{ tc.expected_result }}</p>

                  <!-- 设计方法 -->
                  <p v-if="tc.design_method"><strong>设计方法：</strong><el-tag size="small" type="info">{{ tc.design_method }}</el-tag></p>

                  <!-- 修复建议 -->
                  <p v-if="tc.remediation_hint"><strong>修复建议：</strong>{{ tc.remediation_hint }}</p>
                </div>
              </el-collapse-item>
            </el-collapse>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 历史记录折叠面板 -->
    <div class="history-section">
      <el-collapse @change="onHistoryExpand">
        <el-collapse-item title="历史记录" name="history">
          <div v-loading="historyLoading">
            <el-table :data="historyRecords" style="width: 100%" stripe size="small" empty-text="暂无历史记录">
              <el-table-column label="需求描述" min-width="200">
                <template #default="{ row }">
                  <span :title="row.requirement">{{ truncate(row.requirement, 50) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="测试类型" width="120">
                <template #default="{ row }">
                  <el-tag size="small" type="primary">{{ testTypeLabel(row.test_type) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="module" label="模块" width="140" />
              <el-table-column prop="total" label="生成数量" width="100" align="center" />
              <el-table-column label="时间" width="180">
                <template #default="{ row }">
                  {{ formatTime(row.created_at) }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="100" align="center">
                <template #default="{ row }">
                  <el-button type="primary" size="small" link @click="viewHistoryRecord(row.id)">
                    查看
                  </el-button>
                </template>
              </el-table-column>
            </el-table>

            <div class="history-pagination" v-if="historyTotal > 10">
              <el-pagination
                small
                layout="prev, pager, next"
                :total="historyTotal"
                :page-size="10"
                :current-page="historyPage"
                @current-change="onHistoryPageChange"
              />
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { generateTestCase, exportTestCases, getTestCaseHistory, getTestCaseRecord, parseRequirementDocument } from '../api'

const form = reactive({
  requirement: '',
  module: '',
  test_type: 'functional',
  priority: 'medium',
  count: 5,
})

const testCases = ref([])
const codeOutput = ref('')
const loading = ref(false)
const exporting = ref(false)

// 文档上传相关状态
const inputMode = ref('manual') // 'manual' | 'document'
const parsedContent = ref('')
const parseLoading = ref(false)
const parsedFilename = ref('')

// 历史记录相关状态
const historyRecords = ref([])
const historyLoading = ref(false)
const historyTotal = ref(0)
const historyPage = ref(1)
const showHistory = ref(false)
const selectedHistoryRecord = ref(null)

// 是否为自动化脚本类型
const isAutomationType = computed(() =>
  form.test_type === 'api_automation' || form.test_type === 'ui_automation'
)

// 自动化类型提示文案
const automationTip = computed(() => {
  if (form.test_type === 'api_automation') {
    return '将生成基于 pytest + requests 的可执行接口自动化测试脚本'
  }
  if (form.test_type === 'ui_automation') {
    return '将生成基于 pytest + Playwright 的可执行 UI 自动化测试脚本'
  }
  return ''
})

// 测试类型中文标签
const testTypeLabel = (t) => ({
  functional: '功能', api: '接口', api_automation: '接口自动化',
  ui_automation: 'UI自动化', performance: '性能', security: '安全', compatibility: '兼容性',
}[t] || t)

const onTestTypeChange = () => {
  testCases.value = []
  codeOutput.value = ''
}

// ========== 文档上传解析 ==========

const handleDocUpload = async (uploadFile) => {
  const file = uploadFile.raw || uploadFile
  parseLoading.value = true
  parsedContent.value = ''
  parsedFilename.value = ''

  try {
    const res = await parseRequirementDocument(file)
    parsedContent.value = res.content || ''
    parsedFilename.value = res.filename || file.name
    ElMessage.success(`文档解析完成：共 ${res.chunks} 段，${res.char_count} 字符`)
  } catch (err) {
    ElMessage.error('文档解析失败：' + (err.response?.data?.detail || err.message))
  } finally {
    parseLoading.value = false
  }
}

const useDocContent = () => {
  if (parsedContent.value) {
    form.requirement = parsedContent.value
    ElMessage.success('已将文档内容填入需求描述，你可以继续编辑')
    inputMode.value = 'manual'
  }
}

const clearParsedContent = () => {
  parsedContent.value = ''
  parsedFilename.value = ''
}

const beforeDocUpload = (file) => {
  const ext = file.name.split('.').pop().toLowerCase()
  const allowed = ['pdf', 'docx', 'doc', 'txt', 'md', 'csv']
  if (!allowed.includes(ext)) {
    ElMessage.error(`不支持的格式: .${ext}，支持: ${allowed.join(', ')}`)
    return false
  }
  if (file.size > 50 * 1024 * 1024) {
    ElMessage.error('文件大小不能超过 50MB')
    return false
  }
  return true
}

const generate = async () => {
  if (!form.requirement.trim()) {
    ElMessage.warning('请输入需求描述')
    return
  }

  loading.value = true
  testCases.value = []
  codeOutput.value = ''

  try {
    const res = await generateTestCase(form)

    // 自动化类型：检查是否返回了代码
    if (isAutomationType.value && res.test_cases?.length) {
      const firstCase = res.test_cases[0]
      // 如果 LLM 返回了 _raw 或 title 含代码标识，判断为代码输出
      if (firstCase._raw) {
        codeOutput.value = firstCase._raw
      } else if (firstCase.title === '原始输出（解析失败）') {
        codeOutput.value = firstCase._raw || firstCase.precondition
      } else {
        // 正常 JSON 结果
        testCases.value = res.test_cases || []
      }
    } else {
      testCases.value = res.test_cases || []
    }

    ElMessage.success(`成功生成 ${res.total || testCases.value.length} 条${isAutomationType.value ? '自动化脚本' : '测试用例'}`)
  } catch (err) {
    ElMessage.error('生成失败：' + (err.response?.data?.detail || err.message))
  } finally {
    loading.value = false
  }
}

const handleExport = async (format) => {
  if (!testCases.value.length) {
    ElMessage.warning('暂无测试用例可导出')
    return
  }

  exporting.value = true
  try {
    await exportTestCases(testCases.value, format, form.module)
    ElMessage.success('导出成功')
  } catch (err) {
    ElMessage.error('导出失败：' + (err.response?.data?.detail || err.message))
  } finally {
    exporting.value = false
  }
}

const copyCode = () => {
  if (codeOutput.value) {
    navigator.clipboard.writeText(codeOutput.value)
    ElMessage.success('代码已复制到剪贴板')
  }
}

const downloadCode = () => {
  if (!codeOutput.value) return
  const ext = 'py'
  const filename = `${form.test_type === 'api_automation' ? 'api_auto' : 'ui_auto'}_test_${form.module || 'script'}_${Date.now()}.${ext}`
  const blob = new Blob([codeOutput.value], { type: 'text/x-python' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('下载成功')
}

// 加载历史记录
const loadHistory = async () => {
  historyLoading.value = true
  try {
    const res = await getTestCaseHistory(historyPage.value, 10)
    historyRecords.value = res.records || res.items || []
    historyTotal.value = res.total || 0
  } catch (err) {
    ElMessage.error('加载历史记录失败：' + (err.response?.data?.detail || err.message))
  } finally {
    historyLoading.value = false
  }
}

// 查看历史记录详情
const viewHistoryRecord = async (id) => {
  try {
    const res = await getTestCaseRecord(id)
    selectedHistoryRecord.value = res
    // 将历史记录的测试用例加载到主视图
    if (res.test_cases && res.test_cases.length) {
      testCases.value = res.test_cases
      codeOutput.value = ''
    }
    ElMessage.success('已加载历史记录')
  } catch (err) {
    ElMessage.error('加载历史详情失败：' + (err.response?.data?.detail || err.message))
  }
}

// 历史记录面板展开时触发
const onHistoryExpand = (activeNames) => {
  if (activeNames.includes('history')) {
    showHistory.value = true
    loadHistory()
  }
}

// 历史分页变化
const onHistoryPageChange = (page) => {
  historyPage.value = page
  loadHistory()
}

// 格式化时间
const formatTime = (t) => {
  if (!t) return '-'
  return new Date(t).toLocaleString('zh-CN')
}

// 截断文本
const truncate = (text, len = 40) => {
  if (!text) return '-'
  return text.length > len ? text.slice(0, len) + '...' : text
}
</script>

<style scoped>
/* 文档上传区域样式 */
.doc-upload-section {
  margin-bottom: 16px;
}

.doc-upload-area {
  width: 100%;
}

.doc-upload-area :deep(.el-upload-dragger) {
  padding: 20px;
  border-radius: 8px;
  border: 2px dashed #dcdfe6;
  transition: border-color 0.3s;
}

.doc-upload-area :deep(.el-upload-dragger:hover) {
  border-color: #409eff;
}

.doc-upload-area :deep(.el-upload__tip) {
  font-size: 12px;
  color: #909399;
  margin-top: 6px;
}

.parsed-preview {
  margin-top: 12px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 12px;
  background: #fafafa;
}

.parsed-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.parsed-filename {
  font-size: 13px;
  font-weight: 500;
  color: #303133;
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.parsed-textarea :deep(.el-textarea__inner) {
  font-size: 13px;
  line-height: 1.6;
}

.parsed-stats {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
  text-align: right;
}

.empty-hint {
  text-align: center;
  padding: 60px 20px;
  color: #909399;
}

.tc-title {
  display: flex;
  align-items: center;
  font-size: 14px;
}

.tc-detail {
  padding: 8px 0;
  line-height: 1.8;
}

.tc-detail p {
  margin-bottom: 6px;
}

.tc-detail ol, .tc-detail ul {
  padding-left: 20px;
  margin-bottom: 8px;
}

.tc-detail code {
  background: #f5f7fa;
  padding: 2px 6px;
  border-radius: 4px;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 13px;
  color: #e6397b;
}

.export-buttons {
  display: flex;
  gap: 8px;
}

.code-block {
  background: #1e1e1e;
  border-radius: 8px;
  padding: 16px;
  overflow-x: auto;
  max-height: 70vh;
  overflow-y: auto;
}

.code-block pre {
  margin: 0;
}

.code-block code {
  color: #d4d4d4;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre;
}

.history-section {
  margin-top: 0;
}

.history-section :deep(.el-collapse) {
  border: none;
}

.history-section :deep(.el-collapse-item__header) {
  background: #fff;
  border-radius: 12px 12px 0 0;
  padding: 0 24px;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  height: 52px;
  line-height: 52px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  border-bottom: 1px solid #e4e7ed;
}

.history-section :deep(.el-collapse-item__wrap) {
  background: #fff;
  border-radius: 0 0 12px 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.history-section :deep(.el-collapse-item__content) {
  padding: 16px 24px 24px;
}

.history-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>

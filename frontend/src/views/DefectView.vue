<template>
  <div class="defect-view">
    <el-row :gutter="20">
      <!-- 左侧：输入表单 -->
      <el-col :span="8">
        <div class="feature-card">
          <h4 style="margin-bottom: 16px;">缺陷信息</h4>
          <el-form :model="form" label-position="top">
            <el-form-item label="缺陷描述">
              <el-input
                v-model="form.defect_description"
                type="textarea"
                :rows="5"
                placeholder="详细描述缺陷现象、复现步骤..."
              />
            </el-form-item>
            <el-form-item label="相关日志（可选）">
              <el-input
                v-model="form.logs"
                type="textarea"
                :rows="3"
                placeholder="粘贴错误日志信息..."
              />
            </el-form-item>
            <el-form-item label="测试环境（可选）">
              <el-input v-model="form.environment" placeholder="如：Chrome 120 / Windows 11" />
            </el-form-item>
            <el-form-item label="分析类型">
              <el-select v-model="form.analysis_type" style="width: 100%">
                <el-option label="根因分析" value="root_cause">
                  <span>根因分析</span>
                  <span style="float: right; color: #909399; font-size: 12px;">定位问题根本原因</span>
                </el-option>
                <el-option label="影响评估" value="impact">
                  <span>影响评估</span>
                  <span style="float: right; color: #909399; font-size: 12px;">评估缺陷影响范围</span>
                </el-option>
                <el-option label="修复建议" value="suggestion">
                  <span>修复建议</span>
                  <span style="float: right; color: #909399; font-size: 12px;">提供修复方案</span>
                </el-option>
              </el-select>
            </el-form-item>
            <el-button type="danger" @click="analyze" :loading="loading" style="width: 100%">
              <el-icon><Search /></el-icon>
              开始分析
            </el-button>
          </el-form>
        </div>

        <!-- 分析完成后的快速摘要卡片 -->
        <div v-if="result" class="feature-card summary-sidebar">
          <h4 style="margin-bottom: 12px;">分析摘要</h4>

          <div class="metric-grid">
            <div class="metric-card" :class="'severity-' + result.severity">
              <div class="metric-label">严重程度</div>
              <div class="metric-value">{{ severityLabel(result.severity) }}</div>
            </div>
            <div class="metric-card" :class="'confidence-' + result.confidence">
              <div class="metric-label">可信度</div>
              <div class="metric-value">{{ confidenceLabel(result.confidence) }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">分析类型</div>
              <div class="metric-value">{{ analysisTypeLabel(form.analysis_type) }}</div>
            </div>
          </div>

          <!-- 根因速览 -->
          <div v-if="result.root_cause" class="sidebar-section">
            <div class="sidebar-label">
              <el-icon color="#E6A23C"><WarningFilled /></el-icon>
              根因速览
            </div>
            <p class="sidebar-text">{{ result.root_cause }}</p>
          </div>

          <!-- 影响范围速览 -->
          <div v-if="result.impact_scope" class="sidebar-section">
            <div class="sidebar-label">
              <el-icon color="#F56C6C"><Aim /></el-icon>
              影响范围
            </div>
            <p class="sidebar-text">{{ result.impact_scope }}</p>
          </div>

          <!-- 统计信息 -->
          <div class="sidebar-stats">
            <div class="stat-item" v-if="result.suggestions?.length">
              <span class="stat-num">{{ result.suggestions.length }}</span>
              <span class="stat-desc">条修复建议</span>
            </div>
            <div class="stat-item" v-if="result.prevention_measures?.length">
              <span class="stat-num">{{ result.prevention_measures.length }}</span>
              <span class="stat-desc">条预防措施</span>
            </div>
            <div class="stat-item" v-if="result.related_cases?.length">
              <span class="stat-num">{{ result.related_cases.length }}</span>
              <span class="stat-desc">条补充用例</span>
            </div>
          </div>
        </div>
      </el-col>

      <!-- 右侧：分析结果 -->
      <el-col :span="16">
        <div class="feature-card result-panel" v-if="!result">
          <div class="empty-hint">
            <el-icon :size="48" color="#c0c4cc"><Warning /></el-icon>
            <p>输入缺陷描述后，AI 将从根因、影响、修复建议等多维度进行分析</p>
          </div>
        </div>

        <div v-else class="result-tabs-wrapper">
          <el-tabs v-model="activeTab" type="border-card">

            <!-- Tab 1: 详细分析 -->
            <el-tab-pane name="analysis">
              <template #label>
                <span><el-icon><Document /></el-icon> 详细分析</span>
              </template>
              <div class="tab-content">
                <div class="markdown-body" v-html="renderMarkdown(result.analysis)"></div>
              </div>
            </el-tab-pane>

            <!-- Tab 2: 修复方案 -->
            <el-tab-pane name="fix" v-if="result.suggestions?.length || result.prevention_measures?.length">
              <template #label>
                <span>
                  <el-icon><SetUp /></el-icon> 修复方案
                  <el-badge v-if="result.suggestions?.length" :value="result.suggestions.length" type="success" style="margin-left: 4px;" />
                </span>
              </template>
              <div class="tab-content">
                <!-- 修复建议 -->
                <div v-if="result.suggestions?.length" class="fix-section">
                  <h5 class="section-title fix-title">
                    <el-icon><CircleCheck /></el-icon> 修复建议
                  </h5>
                  <div class="fix-cards">
                    <div
                      v-for="(sug, idx) in result.suggestions"
                      :key="idx"
                      class="fix-card"
                      :class="suggestCardClass(sug)"
                    >
                      <div class="fix-card-header">
                        <span class="fix-card-badge">{{ suggestPhase(sug) }}</span>
                        <span class="fix-card-index">方案 {{ idx + 1 }}</span>
                      </div>
                      <div class="fix-card-body">{{ sug }}</div>
                    </div>
                  </div>
                </div>

                <!-- 预防措施 -->
                <div v-if="result.prevention_measures?.length" class="fix-section">
                  <h5 class="section-title prevent-title">
                    <el-icon><Shield /></el-icon> 预防措施
                  </h5>
                  <div class="prevent-cards">
                    <div
                      v-for="(pm, idx) in result.prevention_measures"
                      :key="idx"
                      class="prevent-card"
                    >
                      <div class="prevent-num">{{ idx + 1 }}</div>
                      <div class="prevent-body">{{ pm }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </el-tab-pane>

            <!-- Tab 3: 测试建议 -->
            <el-tab-pane name="cases" v-if="result.related_cases?.length || result.similar_defect_patterns">
              <template #label>
                <span>
                  <el-icon><Tickets /></el-icon> 测试建议
                  <el-badge v-if="result.related_cases?.length" :value="result.related_cases.length" type="warning" style="margin-left: 4px;" />
                </span>
              </template>
              <div class="tab-content">
                <!-- 类似缺陷模式 -->
                <div v-if="result.similar_defect_patterns" class="pattern-section">
                  <h5 class="section-title pattern-title">
                    <el-icon><Connection /></el-icon> 类似缺陷模式
                  </h5>
                  <div class="pattern-card">
                    <p>{{ result.similar_defect_patterns }}</p>
                  </div>
                </div>

                <!-- 建议补充的测试用例 -->
                <div v-if="result.related_cases?.length" class="cases-section">
                  <h5 class="section-title cases-title">
                    <el-icon><Plus /></el-icon> 建议补充的测试用例
                  </h5>
                  <div class="case-list">
                    <div
                      v-for="(rc, idx) in result.related_cases"
                      :key="idx"
                      class="case-item"
                    >
                      <div class="case-index">TC-{{ String(idx + 1).padStart(2, '0') }}</div>
                      <div class="case-desc">{{ rc }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </el-tab-pane>

            <!-- Tab 4: 原始数据 -->
            <el-tab-pane name="raw">
              <template #label>
                <span><el-icon><DataLine /></el-icon> 原始数据</span>
              </template>
              <div class="tab-content">
                <div class="raw-json">
                  <pre><code>{{ JSON.stringify(result, null, 2) }}</code></pre>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
      </el-col>
    </el-row>

    <!-- 历史记录折叠面板 -->
    <el-row :gutter="20" style="margin-top: 20px;">
      <el-col :span="24">
        <div class="feature-card history-collapse-wrapper">
          <el-collapse @change="onHistoryCollapseChange" accordion>
            <el-collapse-item title="历史记录" name="history">
              <div v-loading="historyLoading">
                <el-table
                  :data="historyRecords"
                  stripe
                  style="width: 100%"
                  empty-text="暂无历史记录"
                  size="default"
                >
                  <el-table-column label="缺陷描述" min-width="280" show-overflow-tooltip>
                    <template #default="{ row }">
                      {{ (row.defect_description || '').length > 60
                        ? (row.defect_description || '').slice(0, 60) + '...'
                        : (row.defect_description || '-') }}
                    </template>
                  </el-table-column>
                  <el-table-column label="分析类型" width="120" align="center">
                    <template #default="{ row }">
                      <el-tag size="small" type="info">{{ analysisTypeLabel(row.analysis_type) }}</el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="严重程度" width="100" align="center">
                    <template #default="{ row }">
                      <el-tag
                        size="small"
                        :type="row.severity === 'critical' ? 'danger' : row.severity === 'major' ? 'warning' : 'info'"
                      >
                        {{ severityLabel(row.severity) }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" width="180" align="center">
                    <template #default="{ row }">
                      {{ row.created_at || row.create_time || '-' }}
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="100" align="center" fixed="right">
                    <template #default="{ row }">
                      <el-button
                        type="primary"
                        size="small"
                        link
                        @click="viewHistoryRecord(row.id)"
                      >
                        查看
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>

                <!-- 分页 -->
                <div class="history-pagination" v-if="historyTotal > 10">
                  <el-pagination
                    v-model:current-page="historyPage"
                    :page-size="10"
                    :total="historyTotal"
                    layout="prev, pager, next, total"
                    small
                    @current-change="onHistoryPageChange"
                  />
                </div>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import { marked } from 'marked'
import { analyzeDefect, getDefectHistory, getDefectRecord } from '../api'

const form = reactive({
  defect_description: '',
  logs: '',
  environment: '',
  analysis_type: 'root_cause',
})

const result = ref(null)
const loading = ref(false)
const activeTab = ref('analysis')

// 历史记录相关状态
const historyRecords = ref([])
const historyLoading = ref(false)
const historyTotal = ref(0)
const historyPage = ref(1)
const showHistory = ref(false)

const severityLabel = (s) => ({
  critical: '致命', major: '严重', minor: '一般', trivial: '轻微'
}[s] || s || '-')

const analysisTypeLabel = (t) => ({
  root_cause: '根因分析', impact: '影响评估', suggestion: '修复建议'
}[t] || t)

const confidenceLabel = (c) => ({
  high: '高', medium: '中', low: '低'
}[c] || c || '-')

const renderMarkdown = (content) => marked(content || '', { breaks: true })

// 根据建议内容自动识别阶段标签
const suggestPhase = (text) => {
  if (text.includes('短期') || text.includes('止血') || text.includes('临时')) return '短期止血'
  if (text.includes('中期') || text.includes('加固')) return '中期加固'
  if (text.includes('长期') || text.includes('优化') || text.includes('架构')) return '长期优化'
  return '修复方案'
}

// 根据阶段给卡片加样式
const suggestCardClass = (text) => {
  if (text.includes('短期') || text.includes('止血')) return 'phase-short'
  if (text.includes('中期') || text.includes('加固')) return 'phase-mid'
  if (text.includes('长期') || text.includes('优化')) return 'phase-long'
  return ''
}

const analyze = async () => {
  if (!form.defect_description.trim()) {
    ElMessage.warning('请输入缺陷描述')
    return
  }

  loading.value = true
  result.value = null
  activeTab.value = 'analysis'
  try {
    result.value = await analyzeDefect(form)
    ElMessage.success('分析完成')
  } catch (err) {
    ElMessage.error('分析失败：' + (err.response?.data?.detail || err.message))
  } finally {
    loading.value = false
  }
}

// 加载历史记录列表
const loadHistory = async () => {
  historyLoading.value = true
  try {
    const res = await getDefectHistory(historyPage.value, 10)
    historyRecords.value = res.items || res.records || res.data || []
    historyTotal.value = res.total || 0
  } catch (err) {
    ElMessage.error('加载历史记录失败：' + (err.response?.data?.detail || err.message))
  } finally {
    historyLoading.value = false
  }
}

// 查看某条历史记录详情，将结果填充到主分析展示区
const viewHistoryRecord = async (id) => {
  try {
    const record = await getDefectRecord(id)
    // 将历史记录的输入表单回填
    form.defect_description = record.defect_description || ''
    form.logs = record.logs || ''
    form.environment = record.environment || ''
    form.analysis_type = record.analysis_type || 'root_cause'
    // 将分析结果填充到右侧展示区
    result.value = record.result || record
    activeTab.value = 'analysis'
    ElMessage.success('已加载历史记录')
  } catch (err) {
    ElMessage.error('加载记录详情失败：' + (err.response?.data?.detail || err.message))
  }
}

// 历史面板展开时触发加载
const onHistoryCollapseChange = (activeNames) => {
  if (activeNames.includes('history')) {
    showHistory.value = true
    if (historyRecords.value.length === 0) {
      loadHistory()
    }
  } else {
    showHistory.value = false
  }
}

// 翻页
const onHistoryPageChange = (page) => {
  historyPage.value = page
  loadHistory()
}
</script>

<style scoped>
.empty-hint {
  text-align: center;
  padding: 80px 20px;
  color: #909399;
}

.result-panel {
  min-height: 500px;
}

/* ========== 左侧摘要卡片 ========== */

.summary-sidebar {
  margin-top: 16px;
}

.metric-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 8px;
  margin-bottom: 16px;
}

.metric-card {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 10px 8px;
  text-align: center;
}

.metric-card .metric-label {
  font-size: 11px;
  color: #909399;
  margin-bottom: 4px;
}

.metric-card .metric-value {
  font-size: 15px;
  font-weight: 700;
  color: #303133;
}

.metric-card.severity-critical { background: #fef0f0; }
.metric-card.severity-critical .metric-value { color: #f56c6c; }
.metric-card.severity-major { background: #fdf6ec; }
.metric-card.severity-major .metric-value { color: #e6a23c; }
.metric-card.severity-minor { background: #f4f4f5; }
.metric-card.confidence-high { background: #f0f9eb; }
.metric-card.confidence-high .metric-value { color: #67c23a; }
.metric-card.confidence-medium { background: #fdf6ec; }
.metric-card.confidence-medium .metric-value { color: #e6a23c; }
.metric-card.confidence-low { background: #f4f4f5; }

.sidebar-section {
  margin-bottom: 14px;
  padding: 10px 12px;
  background: #fafafa;
  border-radius: 8px;
  border-left: 3px solid #e4e7ed;
}

.sidebar-label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 6px;
}

.sidebar-text {
  margin: 0;
  font-size: 12px;
  color: #606266;
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.sidebar-stats {
  display: flex;
  justify-content: space-around;
  padding: 12px 0 4px;
  border-top: 1px solid #f0f0f0;
}

.stat-item {
  text-align: center;
}

.stat-num {
  display: block;
  font-size: 20px;
  font-weight: 700;
  color: #409eff;
}

.stat-desc {
  font-size: 11px;
  color: #909399;
}

/* ========== 右侧 Tab 区域 ========== */

.result-tabs-wrapper {
  min-height: 500px;
}

.result-tabs-wrapper :deep(.el-tabs__header) {
  background: #fff;
}

.result-tabs-wrapper :deep(.el-tabs__content) {
  padding: 0;
}

.tab-content {
  padding: 20px;
}

/* ========== 修复方案卡片 ========== */

.fix-section {
  margin-bottom: 24px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  color: #303133;
  margin-bottom: 14px;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
}

.fix-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.fix-card {
  border-radius: 8px;
  border: 1px solid #e4e7ed;
  overflow: hidden;
  transition: box-shadow 0.2s;
}

.fix-card:hover {
  box-shadow: 0 2px 12px rgba(0,0,0,0.08);
}

.fix-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 14px;
  background: #f5f7fa;
  border-bottom: 1px solid #ebeef5;
}

.fix-card.phase-short .fix-card-header { background: #fef0f0; }
.fix-card.phase-mid .fix-card-header { background: #fdf6ec; }
.fix-card.phase-long .fix-card-header { background: #f0f9eb; }

.fix-card-badge {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(255,255,255,0.7);
}

.fix-card.phase-short .fix-card-badge { color: #f56c6c; }
.fix-card.phase-mid .fix-card-badge { color: #e6a23c; }
.fix-card.phase-long .fix-card-badge { color: #67c23a; }

.fix-card-index {
  font-size: 12px;
  color: #909399;
}

.fix-card-body {
  padding: 14px;
  font-size: 13px;
  line-height: 1.7;
  color: #303133;
}

/* ========== 预防措施卡片 ========== */

.prevent-cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.prevent-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px;
  border-radius: 8px;
  background: #f0f9eb;
  border: 1px solid #e1f3d8;
}

.prevent-num {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #67c23a;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
}

.prevent-body {
  font-size: 13px;
  line-height: 1.7;
  color: #303133;
}

/* ========== 类似缺陷模式 ========== */

.pattern-section {
  margin-bottom: 24px;
}

.pattern-card {
  padding: 16px;
  border-radius: 8px;
  background: linear-gradient(135deg, #e8f4fd 0%, #f0f9eb 100%);
  border: 1px solid #d9ecff;
}

.pattern-card p {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: #303133;
}

/* ========== 建议测试用例 ========== */

.case-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.case-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 8px;
  background: #fff;
  border: 1px solid #ebeef5;
  transition: border-color 0.2s;
}

.case-item:hover {
  border-color: #409eff;
}

.case-index {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 700;
  color: #409eff;
  background: #ecf5ff;
  padding: 3px 8px;
  border-radius: 4px;
  white-space: nowrap;
}

.case-desc {
  font-size: 13px;
  line-height: 1.7;
  color: #303133;
}

/* ========== 原始 JSON ========== */

.raw-json {
  background: #1e1e1e;
  border-radius: 8px;
  padding: 16px;
  overflow: auto;
  max-height: 70vh;
}

.raw-json pre {
  margin: 0;
}

.raw-json code {
  color: #d4d4d4;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre;
}

/* ========== 历史记录折叠面板 ========== */

.history-collapse-wrapper {
  margin-top: 0;
}

.history-collapse-wrapper :deep(.el-collapse) {
  border: none;
}

.history-collapse-wrapper :deep(.el-collapse-item__header) {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  background: transparent;
  border-bottom: 1px solid #ebeef5;
  height: 48px;
}

.history-collapse-wrapper :deep(.el-collapse-item__wrap) {
  border-bottom: none;
}

.history-collapse-wrapper :deep(.el-collapse-item__content) {
  padding: 16px 0 8px;
}

.history-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #f0f0f0;
}
</style>

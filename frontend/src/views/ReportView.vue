<template>
  <div class="report-view">
    <el-row :gutter="20">
      <!-- 左侧：输入表单 -->
      <el-col :span="7">
        <div class="feature-card">
          <h4 style="margin-bottom: 16px;">报告信息</h4>
          <el-form :model="form" label-position="top">
            <el-form-item label="项目名称">
              <el-input v-model="form.project_name" placeholder="输入项目名称" />
            </el-form-item>
            <el-form-item label="报告类型">
              <el-select v-model="form.report_type" style="width: 100%">
                <el-option label="测试总结报告" value="summary" />
                <el-option label="测试日报" value="daily" />
                <el-option label="测试周报" value="weekly" />
                <el-option label="测试终报" value="final" />
              </el-select>
            </el-form-item>
            <el-form-item label="测试概要">
              <el-input
                v-model="form.test_summary"
                type="textarea"
                :rows="6"
                placeholder="描述本轮测试的执行概况，例如：&#10;- 测试时间：2024.01.15 - 2024.01.20&#10;- 用例总数：120，已执行：115，通过：108，失败：7&#10;- 发现缺陷：15个（致命2，严重5，一般8）"
              />
            </el-form-item>
            <el-form-item label="测试指标（JSON格式，可选）">
              <el-input
                v-model="metricsInput"
                type="textarea"
                :rows="4"
                placeholder='{"total_cases": 120, "passed": 108, "failed": 7, "blocked": 5, "defects": 15}'
              />
            </el-form-item>
            <el-button type="primary" @click="generate" :loading="loading" style="width: 100%">
              <el-icon><DataAnalysis /></el-icon>
              生成测试报告
            </el-button>
          </el-form>
        </div>

        <!-- 报告摘要侧栏 -->
        <div v-if="rd" class="feature-card report-sidebar">
          <h4 style="margin-bottom: 12px;">报告摘要</h4>

          <!-- 质量评分环形图 -->
          <div class="quality-gauge" :class="'qa-' + qualityStatus">
            <div class="gauge-ring">
              <svg viewBox="0 0 120 120">
                <circle cx="60" cy="60" r="50" fill="none" stroke="#e4e7ed" stroke-width="10" />
                <circle cx="60" cy="60" r="50" fill="none" :stroke="gaugeColor"
                  stroke-width="10" stroke-linecap="round"
                  :stroke-dasharray="gaugeDash" stroke-dashoffset="0"
                  transform="rotate(-90 60 60)" />
                <text x="60" y="55" text-anchor="middle" class="gauge-score">{{ qualityScore }}</text>
                <text x="60" y="72" text-anchor="middle" class="gauge-label">质量分</text>
              </svg>
            </div>
            <div class="gauge-text">
              <span class="gauge-status">{{ qualityStatusText }}</span>
            </div>
          </div>

          <!-- 关键指标 -->
          <div class="sidebar-metrics">
            <div class="sm-row">
              <span class="sm-label">通过率</span>
              <span class="sm-value" :style="{ color: passRateColor }">{{ rd.metrics?.pass_rate ?? '-' }}%</span>
            </div>
            <el-progress :percentage="rd.metrics?.pass_rate ?? 0" :stroke-width="6" :show-text="false"
              :color="passRateColor" style="margin-bottom: 10px;" />
            <div class="sm-row">
              <span class="sm-label">执行率</span>
              <span class="sm-value">{{ rd.metrics?.execution_rate ?? '-' }}%</span>
            </div>
            <el-progress :percentage="rd.metrics?.execution_rate ?? 0" :stroke-width="6" :show-text="false"
              color="#409eff" style="margin-bottom: 10px;" />
            <div class="sm-row">
              <span class="sm-label">修复率</span>
              <span class="sm-value">{{ rd.metrics?.fix_rate ?? '-' }}%</span>
            </div>
            <el-progress :percentage="rd.metrics?.fix_rate ?? 0" :stroke-width="6" :show-text="false"
              color="#67c23a" />
          </div>

          <div class="sidebar-stats">
            <div class="stat-item">
              <span class="stat-num">{{ rd.metrics?.total_defects ?? 0 }}</span>
              <span class="stat-desc">总缺陷</span>
            </div>
            <div class="stat-item">
              <span class="stat-num" style="color: #f56c6c;">{{ rd.metrics?.defects_open ?? 0 }}</span>
              <span class="stat-desc">待修复</span>
            </div>
            <div class="stat-item">
              <span class="stat-num" style="color: #67c23a;">{{ rd.metrics?.defects_fixed ?? 0 }}</span>
              <span class="stat-desc">已修复</span>
            </div>
          </div>
        </div>
      </el-col>

      <!-- 右侧：报告内容 -->
      <el-col :span="17">
        <!-- 空状态 -->
        <div class="feature-card result-panel" v-if="!report">
          <div class="empty-hint">
            <el-icon :size="48" color="#c0c4cc"><DataAnalysis /></el-icon>
            <p>填写测试概要后，AI 将自动生成专业测试报告</p>
          </div>
        </div>

        <div v-else>
          <!-- 报告头部 -->
          <div class="report-header feature-card">
            <div class="header-top">
              <div>
                <h3>{{ rd?.project_name || form.project_name }}</h3>
                <span class="header-meta">
                  <el-tag size="small">{{ reportTypeLabel(form.report_type) }}</el-tag>
                  <span v-if="rd?.report_period" style="margin-left: 8px;">{{ rd.report_period }}</span>
                  <span style="margin-left: 8px; color: #909399; font-size: 12px;">
                    生成于 {{ new Date(report.generated_at).toLocaleString() }}
                  </span>
                </span>
              </div>
              <div class="header-actions">
                <el-button size="small" type="primary" @click="copyReport">
                  <el-icon><CopyDocument /></el-icon> 复制
                </el-button>
                <el-button size="small" type="success" @click="downloadMd">
                  <el-icon><Download /></el-icon> 下载MD
                </el-button>
              </div>
            </div>
            <div v-if="rd?.executive_summary" class="executive-summary">
              <el-icon color="#e6a23c"><Bell /></el-icon>
              <span>{{ rd.executive_summary }}</span>
            </div>
          </div>

          <!-- 质量评估卡片 -->
          <div v-if="rd?.quality_assessment?.score" class="quality-card feature-card">
            <div class="quality-row">
              <div class="quality-gauge-inline">
                <svg viewBox="0 0 120 120" class="gauge-svg">
                  <circle cx="60" cy="60" r="50" fill="none" stroke="#e4e7ed" stroke-width="10" />
                  <circle cx="60" cy="60" r="50" fill="none" :stroke="gaugeColor"
                    stroke-width="10" stroke-linecap="round"
                    :stroke-dasharray="gaugeDash" stroke-dashoffset="0"
                    transform="rotate(-90 60 60)" />
                  <text x="60" y="55" text-anchor="middle" class="gauge-score">{{ rd.quality_assessment.score }}</text>
                  <text x="60" y="72" text-anchor="middle" class="gauge-label">质量分</text>
                </svg>
                <p class="quality-status" :style="{ color: gaugeColor }">{{ rd.quality_assessment.overall_status_text }}</p>
              </div>
              <div class="quality-summary">
                <p>{{ rd.quality_assessment.summary }}</p>
              </div>
            </div>
          </div>

          <!-- 关键指标仪表盘 -->
          <div v-if="rd?.metrics" class="dashboard-row">
            <div class="dash-card">
              <div class="dash-num" :style="{ color: passRateColor }">{{ rd.metrics.passed ?? 0 }}</div>
              <div class="dash-label">通过</div>
            </div>
            <div class="dash-card">
              <div class="dash-num" style="color: #f56c6c;">{{ rd.metrics.failed ?? 0 }}</div>
              <div class="dash-label">失败</div>
            </div>
            <div class="dash-card">
              <div class="dash-num" style="color: #e6a23c;">{{ rd.metrics.blocked ?? 0 }}</div>
              <div class="dash-label">阻塞</div>
            </div>
            <div class="dash-card">
              <div class="dash-num" style="color: #909399;">{{ rd.metrics.not_executed ?? 0 }}</div>
              <div class="dash-label">未执行</div>
            </div>
            <div class="dash-card dash-divider"></div>
            <div class="dash-card">
              <div class="dash-num" style="color: #f56c6c;">{{ rd.metrics.defects_critical ?? 0 }}</div>
              <div class="dash-label">致命</div>
            </div>
            <div class="dash-card">
              <div class="dash-num" style="color: #e6a23c;">{{ rd.metrics.defects_major ?? 0 }}</div>
              <div class="dash-label">严重</div>
            </div>
            <div class="dash-card">
              <div class="dash-num" style="color: #409eff;">{{ rd.metrics.defects_minor ?? 0 }}</div>
              <div class="dash-label">一般</div>
            </div>
            <div class="dash-card">
              <div class="dash-num" style="color: #909399;">{{ rd.metrics.defects_trivial ?? 0 }}</div>
              <div class="dash-label">轻微</div>
            </div>
          </div>

          <!-- 缺陷分析图表 -->
          <div v-if="rd?.defects_data" class="charts-row">
            <div v-if="rd.defects_data.severity_distribution" class="chart-card">
              <h5>缺陷严重度分布</h5>
              <svg viewBox="0 0 120 120" class="donut-chart">
                <circle v-for="(seg, i) in severityDonut" :key="i"
                  cx="60" cy="60" r="40" fill="none"
                  :stroke="seg.color" stroke-width="20"
                  :stroke-dasharray="seg.dash"
                  :stroke-dashoffset="seg.offset"
                  transform="rotate(-90 60 60)" />
                <text x="60" y="56" text-anchor="middle" class="donut-value">{{ totalDefects }}</text>
                <text x="60" y="71" text-anchor="middle" class="donut-label">总缺陷</text>
              </svg>
              <div class="chart-legend">
                <span v-for="(seg, i) in severityDonut" :key="i" class="legend-item">
                  <i :style="{ background: seg.color }"></i>{{ seg.label }}: {{ seg.value }}
                </span>
              </div>
            </div>
            <div v-if="rd.defects_data.status_distribution" class="chart-card">
              <h5>缺陷状态分布</h5>
              <svg viewBox="0 0 120 120" class="donut-chart">
                <circle v-for="(seg, i) in statusDonut" :key="i"
                  cx="60" cy="60" r="40" fill="none"
                  :stroke="seg.color" stroke-width="20"
                  :stroke-dasharray="seg.dash"
                  :stroke-dashoffset="seg.offset"
                  transform="rotate(-90 60 60)" />
                <text x="60" y="56" text-anchor="middle" class="donut-value">{{ totalDefects }}</text>
                <text x="60" y="71" text-anchor="middle" class="donut-label">总缺陷</text>
              </svg>
              <div class="chart-legend">
                <span v-for="(seg, i) in statusDonut" :key="i" class="legend-item">
                  <i :style="{ background: seg.color }"></i>{{ seg.label }}: {{ seg.value }}
                </span>
              </div>
            </div>
          </div>

          <!-- 模块缺陷排名 -->
          <div v-if="rd?.defects_data?.top_modules?.length" class="module-rank feature-card">
            <h4>模块缺陷 TOP 排名</h4>
            <div class="hbar-group">
              <div class="hbar-row" v-for="(mod, idx) in rd.defects_data.top_modules.slice(0, 5)" :key="idx">
                <span class="hbar-rank" :class="'rank-' + (idx + 1)">{{ idx + 1 }}</span>
                <el-tooltip :content="mod.name" placement="top" :disabled="mod.name.length <= 10">
                  <span class="hbar-label">{{ mod.name }}</span>
                </el-tooltip>
                <div class="hbar-track">
                  <div class="hbar-fill" :class="mod.critical_count > 0 ? 'hbar-danger' : 'hbar-warn'" :style="{
                    width: (mod.defect_count / moduleMax * 100) + '%'
                  }">
                    <span v-if="mod.defect_count / moduleMax > 0.25" class="hbar-inner-val">{{ mod.defect_count }}</span>
                  </div>
                </div>
                <span class="hbar-val">{{ mod.defect_count }}<em v-if="mod.critical_count"> ({{ mod.critical_count }}致命)</em></span>
              </div>
            </div>
            <p v-if="rd.defects_data.trend_note" class="trend-note">
              <el-icon><TrendCharts /></el-icon> {{ rd.defects_data.trend_note }}
            </p>
          </div>

          <!-- 报告正文 -->
          <div class="report-content feature-card">
            <div v-if="!rd" class="no-data-warning">
              <el-alert type="warning" :closable="false">
                <template #title>
                  报告数据未结构化，仅显示原始文本。图表需要 LLM 返回有效的 JSON 数据。
                </template>
              </el-alert>
            </div>
            <div class="markdown-body" v-html="renderMarkdown(report.report_content)"></div>
          </div>

          <!-- 风险与行动项 -->
          <div v-if="rd?.risks?.length || rd?.action_items?.length" class="risks-section feature-card">
            <div v-if="rd.risks?.length">
              <h4 style="margin-bottom: 12px;">
                <el-icon><WarningFilled /></el-icon> 风险清单
              </h4>
              <div class="risk-list">
                <div v-for="(risk, idx) in rd.risks" :key="idx" class="risk-item" :class="'risk-' + risk.level">
                  <div class="risk-badge">{{ riskLevelText(risk.level) }}</div>
                  <div class="risk-body">
                    <div class="risk-desc">{{ risk.description }}</div>
                    <div v-if="risk.impact" class="risk-impact">影响: {{ risk.impact }}</div>
                    <div v-if="risk.mitigation" class="risk-mitigation">应对: {{ risk.mitigation }}</div>
                  </div>
                </div>
              </div>
            </div>
            <div v-if="rd.action_items?.length" style="margin-top: 20px;">
              <h4 style="margin-bottom: 12px;">
                <el-icon><List /></el-icon> 行动项
              </h4>
              <el-table :data="rd.action_items" border size="small" style="width: 100%">
                <el-table-column type="index" width="50" label="#" />
                <el-table-column prop="action" label="行动项" min-width="200" />
                <el-table-column prop="priority" label="优先级" width="80" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.priority === 'high' ? 'danger' : row.priority === 'medium' ? 'warning' : 'info'"
                      size="small">{{ priorityLabel(row.priority) }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="assignee_role" label="负责角色" width="100" align="center" />
                <el-table-column prop="deadline" label="建议完成" width="120" />
              </el-table>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 报告历史折叠面板 -->
    <el-collapse class="history-collapse" @change="onHistoryCollapseChange">
      <el-collapse-item title="报告历史" name="history">
        <div v-loading="historyLoading">
          <el-table :data="historyRecords" style="width: 100%" border size="small" empty-text="暂无历史记录">
            <el-table-column prop="project_name" label="项目名称" min-width="140" />
            <el-table-column prop="report_type" label="报告类型" width="120" align="center">
              <template #default="{ row }">
                <el-tag size="small">{{ reportTypeLabel(row.report_type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="quality_score" label="质量评分" width="100" align="center">
              <template #default="{ row }">
                <span v-if="row.quality_score != null" :style="{ color: row.quality_score >= 80 ? '#67c23a' : row.quality_score >= 60 ? '#e6a23c' : '#f56c6c', fontWeight: 700 }">
                  {{ row.quality_score }}
                </span>
                <span v-else style="color: #909399;">-</span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" width="170" align="center">
              <template #default="{ row }">
                {{ new Date(row.created_at).toLocaleString() }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100" align="center">
              <template #default="{ row }">
                <el-button size="small" type="primary" link @click="viewHistoryRecord(row.id)">查看</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="history-pagination">
            <el-pagination
              v-model:current-page="historyPage"
              :page-size="10"
              :total="historyTotal"
              layout="prev, pager, next, total"
              @current-change="loadHistory"
            />
          </div>
        </div>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { marked } from 'marked'
import { generateReport, getReportHistory, getReportRecord } from '../api'

const form = reactive({
  project_name: '',
  test_summary: '',
  report_type: 'summary',
})

const metricsInput = ref('')
const report = ref(null)
const loading = ref(false)

// 结构化报告数据
const rd = computed(() => report.value?.report_data || null)

// ====== 质量评分 ======

const qualityScore = computed(() => rd.value?.quality_assessment?.score ?? 0)
const qualityStatus = computed(() => {
  const s = rd.value?.quality_assessment?.overall_status
  if (s === 'pass') return 'pass'
  if (s === 'fail') return 'fail'
  return 'conditional'
})
const qualityStatusText = computed(() => rd.value?.quality_assessment?.overall_status_text || '-')

const gaugeColor = computed(() => ({
  pass: '#67c23a', conditional: '#e6a23c', fail: '#f56c6c'
}[qualityStatus.value] || '#409eff'))

const gaugeDash = computed(() => {
  const score = qualityScore.value
  const circumference = 2 * Math.PI * 50
  const filled = (score / 100) * circumference
  return `${filled} ${circumference}`
})

const passRateColor = computed(() => {
  const rate = rd.value?.metrics?.pass_rate ?? 0
  if (rate >= 90) return '#67c23a'
  if (rate >= 70) return '#e6a23c'
  return '#f56c6c'
})

// ====== 甜甜圈图 ======

const totalDefects = computed(() => rd.value?.metrics?.total_defects ?? 0)

const severityDonut = computed(() => {
  const d = rd.value?.defects_data?.severity_distribution
  if (!d) return []
  const c = 2 * Math.PI * 40
  const items = [
    { key: 'critical', label: '致命', color: '#f56c6c' },
    { key: 'major', label: '严重', color: '#e6a23c' },
    { key: 'minor', label: '一般', color: '#409eff' },
    { key: 'trivial', label: '轻微', color: '#909399' },
  ]
  const total = items.reduce((s, i) => s + (d[i.key] || 0), 0)
  if (!total) return []
  let offset = 0
  return items.map(i => {
    const val = d[i.key] || 0
    const len = (val / total) * c
    const seg = { ...i, value: val, dash: `${len} ${c}`, offset: -offset }
    offset += len
    return seg
  })
})

const statusDonut = computed(() => {
  const d = rd.value?.defects_data?.status_distribution
  if (!d) return []
  const c = 2 * Math.PI * 40
  const items = [
    { key: 'new', label: '新建', color: '#909399' },
    { key: 'open', label: '处理中', color: '#e6a23c' },
    { key: 'fixed', label: '已修复', color: '#409eff' },
    { key: 'verified', label: '已验证', color: '#67c23a' },
    { key: 'closed', label: '已关闭', color: '#c0c4cc' },
  ]
  const total = items.reduce((s, i) => s + (d[i.key] || 0), 0)
  if (!total) return []
  let offset = 0
  return items.map(i => {
    const val = d[i.key] || 0
    const len = (val / total) * c
    const seg = { ...i, value: val, dash: `${len} ${c}`, offset: -offset }
    offset += len
    return seg
  })
})

const moduleMax = computed(() => {
  const mods = rd.value?.defects_data?.top_modules
  if (!mods?.length) return 1
  return Math.max(...mods.map(m => m.defect_count || 0), 1)
})

// ====== 辅助函数 ======

const reportTypeLabel = (t) => ({
  summary: '测试总结报告', daily: '测试日报', weekly: '测试周报', final: '测试终报'
}[t] || t)

const riskLevelText = (l) => ({ high: '高', medium: '中', low: '低' }[l] || l)
const priorityLabel = (p) => ({ high: '高', medium: '中', low: '低' }[p] || p)

const renderMarkdown = (content) => marked(content || '', { breaks: true })

// ====== 操作函数 ======

const generate = async () => {
  if (!form.project_name.trim() || !form.test_summary.trim()) {
    ElMessage.warning('请填写项目名称和测试概要')
    return
  }

  loading.value = true
  report.value = null

  let metrics = null
  if (metricsInput.value.trim()) {
    try {
      metrics = JSON.parse(metricsInput.value)
    } catch {
      ElMessage.warning('指标数据格式不正确，将忽略')
    }
  }

  try {
    report.value = await generateReport({ ...form, metrics })
    ElMessage.success('报告生成成功')
  } catch (err) {
    ElMessage.error('生成失败：' + (err.response?.data?.detail || err.message))
  } finally {
    loading.value = false
  }
}

const copyReport = () => {
  if (report.value) {
    navigator.clipboard.writeText(report.value.report_content)
    ElMessage.success('已复制到剪贴板')
  }
}

const downloadMd = () => {
  if (!report.value) return
  const blob = new Blob([report.value.report_content], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${form.project_name}_${form.report_type}_${Date.now()}.md`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('下载成功')
}

// ====== 报告历史 ======

const historyRecords = ref([])
const historyLoading = ref(false)
const historyTotal = ref(0)
const historyPage = ref(1)

const loadHistory = async () => {
  historyLoading.value = true
  try {
    const res = await getReportHistory(historyPage.value, 10)
    historyRecords.value = res.records || res.items || []
    historyTotal.value = res.total || 0
  } catch (err) {
    ElMessage.error('加载报告历史失败：' + (err.response?.data?.detail || err.message))
  } finally {
    historyLoading.value = false
  }
}

const viewHistoryRecord = async (id) => {
  try {
    const record = await getReportRecord(id)
    report.value = record
    ElMessage.success('已加载历史报告')
  } catch (err) {
    ElMessage.error('加载报告详情失败：' + (err.response?.data?.detail || err.message))
  }
}

const onHistoryCollapseChange = (activeNames) => {
  if (activeNames.includes('history') && historyRecords.value.length === 0) {
    loadHistory()
  }
}
</script>

<style scoped>
.empty-hint {
  text-align: center;
  padding: 80px 20px;
  color: #909399;
}

.result-panel { min-height: 500px; }

/* ========== 左侧摘要 ========== */
.report-sidebar { margin-top: 16px; }

.quality-gauge {
  text-align: center;
  margin-bottom: 16px;
}
.gauge-ring { width: 110px; margin: 0 auto; }
.gauge-ring svg { width: 100%; }
.gauge-score { font-size: 28px; font-weight: 800; fill: #303133; }
.gauge-label { font-size: 11px; fill: #909399; }
.gauge-text { margin-top: 4px; }
.gauge-status {
  font-size: 14px;
  font-weight: 700;
}
.qa-pass .gauge-status { color: #67c23a; }
.qa-conditional .gauge-status { color: #e6a23c; }
.qa-fail .gauge-status { color: #f56c6c; }

.sidebar-metrics {
  padding: 12px 0;
  border-top: 1px solid #f0f0f0;
  border-bottom: 1px solid #f0f0f0;
  margin-bottom: 12px;
}
.sm-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.sm-label { font-size: 12px; color: #909399; }
.sm-value { font-size: 14px; font-weight: 700; color: #303133; }

.sidebar-stats {
  display: flex;
  justify-content: space-around;
  padding-top: 8px;
}
.stat-item { text-align: center; }
.stat-num { display: block; font-size: 18px; font-weight: 700; color: #409eff; }
.stat-desc { font-size: 11px; color: #909399; }

/* ========== 报告头部 ========== */
.report-header { margin-bottom: 16px; }
.header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}
.header-top h3 { margin: 0 0 6px; font-size: 18px; }
.header-meta { font-size: 13px; color: #606266; }

.executive-summary {
  margin-top: 14px;
  padding: 12px 16px;
  background: linear-gradient(135deg, #fdf6ec 0%, #fef0f0 100%);
  border-radius: 8px;
  border-left: 4px solid #e6a23c;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 14px;
  line-height: 1.6;
  color: #303133;
}

/* ========== 质量评估卡片 ========== */
.quality-card { margin-bottom: 16px; }
.quality-row {
  display: flex;
  gap: 24px;
  align-items: center;
}
.quality-gauge-inline {
  text-align: center;
  flex-shrink: 0;
}
.gauge-svg {
  width: 110px;
  height: 110px;
}
.quality-status {
  font-size: 14px;
  font-weight: 700;
  margin-top: 8px;
}
.quality-summary {
  flex: 1;
  font-size: 14px;
  line-height: 1.7;
  color: #606266;
}

/* ========== 指标仪表盘 ========== */
.dashboard-row {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}
.dash-card {
  flex: 1;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 14px 10px;
  text-align: center;
}
.dash-divider {
  flex: 0;
  width: 1px;
  background: #e4e7ed;
  border: none;
  padding: 0;
  margin: 10px 4px;
}
.dash-num { font-size: 24px; font-weight: 800; }
.dash-label { font-size: 12px; color: #909399; margin-top: 2px; }

/* ========== 缺陷图表 ========== */
.charts-row {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}
.chart-card {
  flex: 1;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}
.chart-card h5 {
  margin: 0 0 14px;
  font-size: 14px;
  color: #303133;
}
.donut-chart {
  width: 120px;
  height: 120px;
  margin: 0 auto 12px;
}
.donut-value {
  font-size: 22px;
  font-weight: 800;
  fill: #303133;
}
.donut-label {
  font-size: 10px;
  fill: #909399;
}
.chart-legend {
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}
.legend-item {
  font-size: 11px;
  color: #606266;
  display: flex;
  align-items: center;
  gap: 3px;
}
.legend-item i {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* ========== 模块排名 ========== */
.module-rank { margin-bottom: 16px; }
.module-rank h4 {
  margin: 0 0 16px;
  font-size: 15px;
  color: #303133;
}
.hbar-group {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.hbar-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.hbar-rank {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
  background: #e4e7ed;
  color: #909399;
}
.hbar-rank.rank-1 { background: #f56c6c; color: #fff; }
.hbar-rank.rank-2 { background: #e6a23c; color: #fff; }
.hbar-rank.rank-3 { background: #409eff; color: #fff; }
.hbar-label {
  width: 130px;
  font-size: 13px;
  color: #303133;
  text-align: right;
  flex-shrink: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: default;
}
.hbar-track {
  flex: 1;
  height: 24px;
  background: #f0f2f5;
  border-radius: 12px;
  overflow: hidden;
  position: relative;
}
.hbar-fill {
  height: 100%;
  border-radius: 12px;
  transition: width 0.8s cubic-bezier(0.25, 0.46, 0.45, 0.94);
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding-right: 8px;
  position: relative;
}
.hbar-fill.hbar-warn {
  background: linear-gradient(90deg, #f0c78a 0%, #e6a23c 100%);
  box-shadow: 0 2px 6px rgba(230, 162, 60, 0.3);
}
.hbar-fill.hbar-danger {
  background: linear-gradient(90deg, #fab6b6 0%, #f56c6c 100%);
  box-shadow: 0 2px 6px rgba(245, 108, 108, 0.3);
}
.hbar-inner-val {
  font-size: 11px;
  font-weight: 700;
  color: #fff;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.15);
}
.hbar-val {
  min-width: 50px;
  font-size: 13px;
  font-weight: 700;
  color: #303133;
  text-align: right;
  flex-shrink: 0;
}
.hbar-val em {
  font-style: normal;
  font-size: 11px;
  color: #f56c6c;
  font-weight: 400;
}
.trend-note {
  margin-top: 14px;
  font-size: 13px;
  color: #909399;
  display: flex;
  align-items: center;
  gap: 4px;
}

/* ========== 报告正文 ========== */
.report-content { margin-bottom: 16px; }
.no-data-warning { margin-bottom: 16px; }

/* ========== 风险与行动 ========== */
.risks-section { margin-bottom: 16px; }
.risk-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.risk-item {
  display: flex;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 8px;
  border: 1px solid #ebeef5;
}
.risk-high { border-left: 4px solid #f56c6c; background: #fef0f0; }
.risk-medium { border-left: 4px solid #e6a23c; background: #fdf6ec; }
.risk-low { border-left: 4px solid #409eff; background: #ecf5ff; }

.risk-badge {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 4px;
  height: fit-content;
}
.risk-high .risk-badge { background: #f56c6c; color: #fff; }
.risk-medium .risk-badge { background: #e6a23c; color: #fff; }
.risk-low .risk-badge { background: #409eff; color: #fff; }

.risk-body { flex: 1; }
.risk-desc { font-size: 13px; color: #303133; line-height: 1.6; }
.risk-impact, .risk-mitigation {
  font-size: 12px;
  color: #606266;
  margin-top: 4px;
}

/* ========== 报告历史 ========== */
.history-collapse {
  margin-top: 20px;
  background: #fff;
  border-radius: 8px;
  border: 1px solid #ebeef5;
}
.history-collapse :deep(.el-collapse-item__header) {
  font-size: 15px;
  font-weight: 700;
  color: #303133;
  padding: 0 16px;
  height: 48px;
}
.history-collapse :deep(.el-collapse-item__content) {
  padding: 0 16px 16px;
}
.history-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>

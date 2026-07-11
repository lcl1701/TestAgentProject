<template>
  <div class="settings-view">
    <el-tabs v-model="activeTab" type="border-card">
      <!-- ========== Tab 1: LLM 模型配置 ========== -->
      <el-tab-pane label="模型配置" name="llm">
        <div class="section-header">
          <h4>LLM 模型配置</h4>
          <el-tag type="info">当前激活: {{ activeProvider || '未设置' }}</el-tag>
        </div>

        <el-table :data="llmConfigs" border style="width: 100%" v-loading="llmLoading">
          <el-table-column prop="display_name" label="提供商" width="140">
            <template #default="{ row }">
              <div style="display: flex; align-items: center; gap: 8px;">
                <span>{{ row.display_name }}</span>
                <el-tag v-if="row.is_active" type="success" size="small">激活</el-tag>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="API Base URL" min-width="250">
            <template #default="{ row }">
              <el-input
                v-model="row.base_url"
                size="small"
                placeholder="https://api.example.com/v1"
                :disabled="!row._editing"
              />
            </template>
          </el-table-column>
          <el-table-column label="API Key" min-width="220">
            <template #default="{ row }">
              <el-input
                v-model="row.api_key"
                size="small"
                :type="row._showKey ? 'text' : 'password'"
                placeholder="sk-..."
                :disabled="!row._editing"
              >
                <template #suffix>
                  <el-icon style="cursor: pointer;" @click="row._showKey = !row._showKey">
                    <View v-if="row._showKey" />
                    <Hide v-else />
                  </el-icon>
                </template>
              </el-input>
            </template>
          </el-table-column>
          <el-table-column label="模型名称" width="180">
            <template #default="{ row }">
              <el-input
                v-model="row.model_name"
                size="small"
                placeholder="gpt-4o-mini"
                :disabled="!row._editing"
              />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" fixed="right">
            <template #default="{ row }">
              <template v-if="!row._editing">
                <el-button size="small" @click="startEdit(row)">编辑</el-button>
                <el-button size="small" type="success" :disabled="row.is_active" @click="handleActivate(row)">
                  激活
                </el-button>
              </template>
              <template v-else>
                <el-button size="small" type="primary" :loading="row._saving" @click="saveConfig(row)">保存</el-button>
                <el-button size="small" @click="cancelEdit(row)">取消</el-button>
              </template>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- ========== Tab 2: 提示词管理 ========== -->
      <el-tab-pane label="提示词管理" name="prompt">
        <div class="section-header">
          <h4>提示词模板管理</h4>
          <el-button type="primary" size="small" @click="showCreateDialog = true">
            <el-icon><Plus /></el-icon> 新增模块
          </el-button>
        </div>

        <el-row :gutter="20">
          <!-- 左侧：模块列表 -->
          <el-col :span="8">
            <div class="prompt-module-list">
              <div
                v-for="t in promptTemplates"
                :key="t.module_type"
                class="prompt-module-item"
                :class="{ active: selectedTemplate?.module_type === t.module_type }"
                @click="selectTemplate(t)"
              >
                <div class="module-info">
                  <span class="module-name">{{ t.display_name }}</span>
                  <el-tag v-if="t.is_active" type="success" size="small">启用</el-tag>
                  <el-tag v-else type="info" size="small">禁用</el-tag>
                </div>
                <p class="module-desc">{{ t.description || '暂无描述' }}</p>
              </div>
              <el-empty v-if="!promptTemplates.length" description="暂无提示词模板" />
            </div>
          </el-col>

          <!-- 右侧：编辑器 -->
          <el-col :span="16">
            <div v-if="selectedTemplate" class="prompt-editor">
              <div class="editor-header">
                <h4>{{ selectedTemplate.display_name }} - 提示词编辑</h4>
                <div class="editor-actions">
                  <el-switch
                    v-model="selectedTemplate.is_active"
                    active-text="启用"
                    inactive-text="禁用"
                    size="small"
                    @change="toggleTemplateActive"
                  />
                  <el-button size="small" @click="handleResetPrompt">恢复默认</el-button>
                  <el-popconfirm title="确定删除此模板？" @confirm="handleDeletePrompt">
                    <template #reference>
                      <el-button size="small" type="danger">删除</el-button>
                    </template>
                  </el-popconfirm>
                </div>
              </div>

              <el-form label-position="top">
                <el-form-item label="模块描述">
                  <el-input
                    v-model="selectedTemplate.description"
                    size="small"
                    placeholder="简要描述此模块的用途"
                    @blur="saveTemplate"
                  />
                </el-form-item>
                <el-form-item label="提示词模板">
                  <div class="prompt-tips">
                    <span>可用变量: </span>
                    <el-tag size="small" v-for="v in currentPromptVars" :key="v">{ {{ v }} }</el-tag>
                    <el-tag v-if="!currentPromptVars.length" size="small" type="info">暂无变量</el-tag>
                  </div>
                  <el-input
                    v-model="selectedTemplate.prompt_content"
                    type="textarea"
                    :rows="18"
                    placeholder="输入提示词模板..."
                    style="font-family: 'Consolas', 'Monaco', monospace; font-size: 13px;"
                    @blur="saveTemplate"
                  />
                </el-form-item>
              </el-form>
            </div>
            <div v-else class="prompt-empty">
              <el-icon :size="48" color="#c0c4cc"><Edit /></el-icon>
              <p>请从左侧选择一个模块进行编辑</p>
            </div>
          </el-col>
        </el-row>
      </el-tab-pane>
    </el-tabs>

    <!-- 新增模块弹窗 -->
    <el-dialog v-model="showCreateDialog" title="新增提示词模块" width="500px">
      <el-form :model="newTemplate" label-position="top">
        <el-form-item label="模块标识（英文，唯一）">
          <el-input v-model="newTemplate.module_type" placeholder="如: integration_test" />
        </el-form-item>
        <el-form-item label="显示名称">
          <el-input v-model="newTemplate.display_name" placeholder="如: 集成测试" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="newTemplate.description" placeholder="模块用途描述" />
        </el-form-item>
        <el-form-item label="提示词模板">
          <el-input v-model="newTemplate.prompt_content" type="textarea" :rows="8" placeholder="输入提示词模板..." />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="handleCreateTemplate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getLLMConfigs, updateLLMConfig, activateProvider,
  getPromptTemplates, updatePromptTemplate, createPromptTemplate,
  deletePromptTemplate, resetPromptTemplate,
} from '../api'

const activeTab = ref('llm')

// ========== LLM 配置 ==========
const llmConfigs = ref([])
const llmLoading = ref(false)
const activeProvider = ref(null)

const loadLLMConfigs = async () => {
  llmLoading.value = true
  try {
    const res = await getLLMConfigs()
    llmConfigs.value = (res.configs || []).map(c => ({
      ...c,
      _editing: false,
      _saving: false,
      _showKey: false,
      _backup: null,
    }))
    activeProvider.value = res.active_provider
  } catch (err) {
    if (err._isAuthRedirect) return
    ElMessage.error('加载配置失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    llmLoading.value = false
  }
}

const startEdit = (row) => {
  row._backup = { base_url: row.base_url, api_key: row.api_key, model_name: row.model_name }
  row._editing = true
}

const cancelEdit = (row) => {
  if (row._backup) {
    row.base_url = row._backup.base_url
    row.api_key = row._backup.api_key
    row.model_name = row._backup.model_name
  }
  row._editing = false
}

const saveConfig = async (row) => {
  row._saving = true
  try {
    await updateLLMConfig(row.provider, {
      base_url: row.base_url,
      api_key: row.api_key,
      model_name: row.model_name,
    })
    row._editing = false
    ElMessage.success(`${row.display_name} 配置已保存`)
  } catch (err) {
    ElMessage.error('保存失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    row._saving = false
  }
}

const handleActivate = async (row) => {
  try {
    await activateProvider(row.provider)
    llmConfigs.value.forEach(c => { c.is_active = c.provider === row.provider })
    activeProvider.value = row.provider
    window.localStorage.setItem('current_provider', row.provider)
    ElMessage.success(`已激活 ${row.display_name}`)
  } catch (err) {
    ElMessage.error('激活失败: ' + (err.response?.data?.detail || err.message))
  }
}

// ========== 提示词管理 ==========
const promptTemplates = ref([])
const selectedTemplate = ref(null)
const showCreateDialog = ref(false)
const createLoading = ref(false)
const newTemplate = ref({
  module_type: '',
  display_name: '',
  description: '',
  prompt_content: '',
})

// 动态获取当前选中模块的可用变量（从后端返回的 prompt_vars）
const currentPromptVars = computed(() => {
  if (!selectedTemplate.value) return []
  return selectedTemplate.value.prompt_vars || []
})

const loadPromptTemplates = async () => {
  try {
    const res = await getPromptTemplates()
    promptTemplates.value = res.templates || []
  } catch (err) {
    if (err._isAuthRedirect) return
    ElMessage.error('加载提示词失败: ' + (err.response?.data?.detail || err.message))
  }
}

const selectTemplate = (t) => {
  selectedTemplate.value = { ...t }
}

const saveTemplate = async () => {
  if (!selectedTemplate.value) return
  try {
    const res = await updatePromptTemplate(selectedTemplate.value.module_type, {
      description: selectedTemplate.value.description,
      prompt_content: selectedTemplate.value.prompt_content,
      is_active: selectedTemplate.value.is_active,
    })
    // 更新列表中的数据
    const idx = promptTemplates.value.findIndex(t => t.module_type === res.module_type)
    if (idx >= 0) promptTemplates.value[idx] = res
    ElMessage.success('已保存')
  } catch (err) {
    ElMessage.error('保存失败: ' + (err.response?.data?.detail || err.message))
  }
}

const toggleTemplateActive = async () => {
  await saveTemplate()
}

const handleResetPrompt = async () => {
  if (!selectedTemplate.value) return
  try {
    await ElMessageBox.confirm('确定恢复为默认提示词？当前修改将丢失。', '确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    const res = await resetPromptTemplate(selectedTemplate.value.module_type)
    selectedTemplate.value.prompt_content = res.prompt_content
    const idx = promptTemplates.value.findIndex(t => t.module_type === res.module_type)
    if (idx >= 0) promptTemplates.value[idx] = res
    ElMessage.success('已恢复默认')
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error('重置失败: ' + (err.response?.data?.detail || err.message))
    }
  }
}

const handleDeletePrompt = async () => {
  if (!selectedTemplate.value) return
  try {
    await deletePromptTemplate(selectedTemplate.value.module_type)
    promptTemplates.value = promptTemplates.value.filter(t => t.module_type !== selectedTemplate.value.module_type)
    selectedTemplate.value = null
    ElMessage.success('已删除')
  } catch (err) {
    ElMessage.error('删除失败: ' + (err.response?.data?.detail || err.message))
  }
}

const handleCreateTemplate = async () => {
  if (!newTemplate.value.module_type || !newTemplate.value.display_name || !newTemplate.value.prompt_content) {
    ElMessage.warning('请填写必要字段')
    return
  }
  createLoading.value = true
  try {
    const res = await createPromptTemplate(newTemplate.value)
    promptTemplates.value.push(res)
    showCreateDialog.value = false
    newTemplate.value = { module_type: '', display_name: '', description: '', prompt_content: '' }
    ElMessage.success('创建成功')
  } catch (err) {
    ElMessage.error('创建失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    createLoading.value = false
  }
}

onMounted(() => {
  loadLLMConfigs()
  loadPromptTemplates()
})
</script>

<style scoped>
.settings-view {
  padding: 0;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;

  h4 {
    margin: 0;
  }
}

.prompt-module-list {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  max-height: 600px;
  overflow-y: auto;
}

.prompt-module-item {
  padding: 14px 16px;
  border-bottom: 1px solid #f0f0f0;
  cursor: pointer;
  transition: background 0.2s;

  &:last-child {
    border-bottom: none;
  }

  &:hover {
    background: #f5f7fa;
  }

  &.active {
    background: #ecf5ff;
    border-left: 3px solid #409eff;
  }
}

.module-info {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.module-name {
  font-weight: 600;
  font-size: 14px;
}

.module-desc {
  margin: 0;
  font-size: 12px;
  color: #909399;
}

.prompt-editor {
  padding: 0 0 0 8px;
}

.editor-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;

  h4 {
    margin: 0;
  }
}

.editor-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.prompt-tips {
  margin-bottom: 8px;
  font-size: 12px;
  color: #909399;
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.prompt-empty {
  text-align: center;
  padding: 80px 20px;
  color: #909399;
}
</style>

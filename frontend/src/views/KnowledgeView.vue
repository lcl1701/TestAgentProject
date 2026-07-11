<template>
  <div class="knowledge-view">
    <!-- ========== 集合选择器 ========== -->
    <div class="feature-card collection-bar">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
        <h4 style="margin: 0;">知识库集合</h4>
        <el-button type="primary" size="small" :icon="Plus" @click="showCreateCollection = true">
          新建集合
        </el-button>
      </div>
      <div class="collection-tabs">
        <el-tag
          :type="currentCollection === '' ? 'primary' : 'info'"
          :effect="currentCollection === '' ? 'dark' : 'plain'"
          class="collection-tag"
          @click="switchCollection('')"
          style="cursor: pointer;"
        >
          全部
        </el-tag>
        <el-tag
          v-for="col in collections"
          :key="col.name || col"
          :type="currentCollection === (col.name || col) ? 'primary' : 'info'"
          :effect="currentCollection === (col.name || col) ? 'dark' : 'plain'"
          class="collection-tag"
          @click="switchCollection(col.name || col)"
          style="cursor: pointer;"
        >
          {{ col.name || col }}
          <span v-if="col.doc_count !== undefined" style="margin-left: 4px; font-size: 11px; opacity: 0.8;">
            ({{ col.doc_count }})
          </span>
          <el-icon
            v-if="(col.name || col) !== 'default'"
            class="collection-delete-icon"
            @click.stop="handleDeleteCollection(col.name || col)"
          >
            <Delete />
          </el-icon>
        </el-tag>
      </div>
    </div>

    <!-- 新建集合对话框 -->
    <el-dialog v-model="showCreateCollection" title="新建集合" width="400px" :close-on-click-modal="false">
      <el-form @submit.prevent="handleCreateCollection">
        <el-form-item label="集合名称">
          <el-input
            v-model="newCollectionName"
            placeholder="请输入集合名称（英文或数字）"
            @keydown.enter="handleCreateCollection"
            clearable
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateCollection = false">取消</el-button>
        <el-button type="primary" @click="handleCreateCollection">创建</el-button>
      </template>
    </el-dialog>
    <el-row :gutter="20">
      <!-- 左侧：上传与搜索 -->
      <el-col :span="10">
        <!-- 文件上传 -->
        <div class="feature-card">
          <h4 style="margin-bottom: 16px;">上传文档</h4>
          <el-upload
            ref="uploadRef"
            drag
            action=""
            :http-request="handleUpload"
            :show-file-list="false"
            accept=".pdf,.docx,.doc,.txt,.md,.csv"
            :disabled="uploading"
          >
            <el-icon :size="40" color="#c0c4cc"><UploadFilled /></el-icon>
            <div class="el-upload__text">
              拖拽文件到此处，或 <em>点击上传</em>
            </div>
            <template #tip>
              <div class="el-upload__tip">支持 PDF、Word、TXT、Markdown、CSV 格式，单文件不超过50MB</div>
            </template>
          </el-upload>

          <!-- 上传进度 -->
          <el-progress
            v-if="uploading"
            :percentage="100"
            :indeterminate="true"
            style="margin-top: 12px;"
          />
        </div>

        <!-- 知识库检索 -->
        <div class="feature-card">
          <h4 style="margin-bottom: 16px;">知识库检索</h4>
          <el-input
            v-model="searchQuery"
            placeholder="输入关键词进行语义检索..."
            @keydown.enter="doSearch"
          >
            <template #append>
              <el-button :icon="Search" @click="doSearch" :loading="searching" />
            </template>
          </el-input>

          <div v-if="searchResults.length" style="margin-top: 16px;">
            <p style="font-size: 13px; color: #909399; margin-bottom: 8px;">
              找到 {{ searchResults.length }} 条相关结果
            </p>
            <div v-for="(item, idx) in searchResults" :key="idx" class="search-result-item">
              <div class="result-header">
                <el-tag size="small">{{ item.source }}</el-tag>
                <span class="score">{{ (item.score * 100).toFixed(1) }}%</span>
              </div>
              <p class="result-content">{{ item.content.substring(0, 200) }}...</p>
            </div>
          </div>
        </div>
      </el-col>

      <!-- 右侧：知识库文件列表 -->
      <el-col :span="14">
        <div class="feature-card" style="min-height: 500px;">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
            <h4>知识库文件</h4>
            <div>
              <el-button size="small" @click="refreshStats">
                <el-icon><Refresh /></el-icon> 刷新
              </el-button>
              <el-popconfirm title="确定要清空整个知识库吗？" @confirm="doClear">
                <template #reference>
                  <el-button size="small" type="danger">
                    <el-icon><Delete /></el-icon> 清空知识库
                  </el-button>
                </template>
              </el-popconfirm>
            </div>
          </div>

          <!-- 统计信息 -->
          <el-descriptions :column="3" border style="margin-bottom: 20px;">
            <el-descriptions-item label="文档总数">{{ stats.total_documents || 0 }} 条向量</el-descriptions-item>
            <el-descriptions-item label="已上传文件">{{ stats.uploaded_files?.length || 0 }} 个</el-descriptions-item>
            <el-descriptions-item label="集合名称">{{ stats.collection_name || '-' }}</el-descriptions-item>
          </el-descriptions>

          <!-- 文件列表 -->
          <el-table :data="stats.uploaded_files || []" stripe style="width: 100%">
            <el-table-column prop="name" label="文件名" />
            <el-table-column prop="type" label="类型" width="80" />
            <el-table-column prop="size" label="大小" width="100" />
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-popconfirm :title="'确定删除 ' + row.name + ' 吗？'" @confirm="doDelete(row.name)">
                  <template #reference>
                    <el-button type="danger" size="small" text>删除</el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>

          <el-empty v-if="!stats.uploaded_files?.length" description="暂无上传文件" />
        </div>
      </el-col>
    </el-row>

    <!-- ========== 文档记录表格 ========== -->
    <div class="feature-card" style="margin-top: 20px;">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
        <h4 style="margin: 0;">
          文档记录
          <el-tag v-if="currentCollection" size="small" type="primary" style="margin-left: 8px;">
            {{ currentCollection }}
          </el-tag>
          <el-tag v-else size="small" type="info">全部集合</el-tag>
        </h4>
        <el-button size="small" @click="loadDocuments">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>

      <el-table :data="documents" stripe v-loading="docsLoading" style="width: 100%;">
        <el-table-column prop="filename" label="文件名" min-width="180" show-overflow-tooltip />
        <el-table-column prop="file_type" label="文件类型" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small">{{ row.file_type || row.type || '-' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="chunk_count" label="分块数" width="90" align="center">
          <template #default="{ row }">
            {{ row.chunk_count ?? '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="file_size" label="大小" width="100" align="center">
          <template #default="{ row }">
            {{ row.file_size || row.size || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="upload_time" label="上传时间" width="180" align="center">
          <template #default="{ row }">
            {{ row.upload_time || row.created_at || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" align="center">
          <template #default="{ row }">
            <el-popconfirm
              :title="'确定删除 ' + (row.filename || row.name) + ' 吗？'"
              @confirm="doDelete(row.filename || row.name)"
            >
              <template #reference>
                <el-button type="danger" size="small" text>删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-if="!docsLoading && !documents.length" description="暂无文档记录" />

      <div v-if="docsTotal > 20" style="display: flex; justify-content: center; margin-top: 16px;">
        <el-pagination
          v-model:current-page="docsPage"
          :page-size="20"
          :total="docsTotal"
          layout="prev, pager, next"
          @current-change="handleDocsPageChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { Search, Plus } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  uploadDocument,
  searchKnowledge,
  getKnowledgeStats,
  deleteDocument,
  clearKnowledge,
  listCollections,
  createCollection,
  deleteCollection,
  listDocuments,
} from '../api'

const uploadRef = ref(null)
const uploading = ref(false)
const searchQuery = ref('')
const searching = ref(false)
const searchResults = ref([])
const stats = reactive({
  total_documents: 0,
  uploaded_files: [],
  collection_name: '',
})

// ========== 集合管理状态 ==========
const collections = ref([])
const currentCollection = ref('')
const documents = ref([])
const docsLoading = ref(false)
const docsTotal = ref(0)
const docsPage = ref(1)
const newCollectionName = ref('')
const showCreateCollection = ref(false)

const handleUpload = async ({ file }) => {
  uploading.value = true
  try {
    const res = await uploadDocument(file, currentCollection.value || null)
    ElMessage.success(res.message)
    refreshStats()
    loadCollections()
    loadDocuments()
  } catch (err) {
    ElMessage.error('上传失败：' + (err.response?.data?.detail || err.message))
  } finally {
    uploading.value = false
  }
}

const doSearch = async () => {
  if (!searchQuery.value.trim()) return
  searching.value = true
  searchResults.value = []
  try {
    searchResults.value = await searchKnowledge(searchQuery.value)
  } catch (err) {
    ElMessage.error('检索失败')
  } finally {
    searching.value = false
  }
}

const refreshStats = async () => {
  try {
    const data = await getKnowledgeStats()
    Object.assign(stats, data)
  } catch (err) {
    console.error('获取统计失败', err)
  }
}

const doDelete = async (filename) => {
  try {
    await deleteDocument(filename, currentCollection.value || null)
    ElMessage.success(`已删除 ${filename}`)
    refreshStats()
    loadCollections()
    loadDocuments()
  } catch (err) {
    ElMessage.error('删除失败')
  }
}

const doClear = async () => {
  try {
    await clearKnowledge(currentCollection.value || null)
    ElMessage.success('知识库已清空')
    refreshStats()
    loadCollections()
    loadDocuments()
    searchResults.value = []
  } catch (err) {
    ElMessage.error('清空失败')
  }
}

// ========== 集合管理函数 ==========

const loadCollections = async () => {
  try {
    const data = await listCollections()
    collections.value = Array.isArray(data) ? data : (data.collections || [])
  } catch (err) {
    console.error('获取集合列表失败', err)
  }
}

const handleCreateCollection = async () => {
  const name = newCollectionName.value.trim()
  if (!name) {
    ElMessage.warning('请输入集合名称')
    return
  }
  try {
    await createCollection(name)
    ElMessage.success(`集合 "${name}" 创建成功`)
    newCollectionName.value = ''
    showCreateCollection.value = false
    loadCollections()
  } catch (err) {
    ElMessage.error('创建集合失败：' + (err.response?.data?.detail || err.message))
  }
}

const handleDeleteCollection = async (name) => {
  try {
    await ElMessageBox.confirm(`确定要删除集合 "${name}" 吗？该操作将删除集合中的所有文档。`, '删除集合', {
      confirmButtonText: '确定删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteCollection(name)
    ElMessage.success(`集合 "${name}" 已删除`)
    if (currentCollection.value === name) {
      currentCollection.value = ''
    }
    loadCollections()
    loadDocuments()
    refreshStats()
  } catch (err) {
    ElMessage.error('删除集合失败：' + (err.response?.data?.detail || err.message))
  }
}

const loadDocuments = async () => {
  docsLoading.value = true
  try {
    const data = await listDocuments(currentCollection.value || null, docsPage.value)
    documents.value = data.items || data.documents || []
    docsTotal.value = data.total || 0
  } catch (err) {
    console.error('获取文档列表失败', err)
    documents.value = []
    docsTotal.value = 0
  } finally {
    docsLoading.value = false
  }
}

const switchCollection = (name) => {
  currentCollection.value = name
  docsPage.value = 1
  loadDocuments()
  refreshStats()
}

const handleDocsPageChange = (page) => {
  docsPage.value = page
  loadDocuments()
}

onMounted(() => {
  refreshStats()
  loadCollections()
  loadDocuments()
})
</script>

<style scoped>
.collection-bar {
  margin-bottom: 20px;
}

.collection-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.collection-tag {
  font-size: 13px;
  transition: all 0.2s;

  &:hover {
    transform: translateY(-1px);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1);
  }
}

.collection-delete-icon {
  margin-left: 4px;
  font-size: 12px;
  cursor: pointer;
  opacity: 0.6;
  transition: opacity 0.2s;

  &:hover {
    opacity: 1;
    color: #f56c6c;
  }
}

.search-result-item {
  padding: 12px;
  margin-bottom: 8px;
  background: #f5f7fa;
  border-radius: 8px;
  border-left: 3px solid #409eff;

  .result-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
  }

  .score {
    font-size: 12px;
    color: #67c23a;
    font-weight: 600;
  }

  .result-content {
    font-size: 13px;
    color: #606266;
    line-height: 1.6;
  }
}
</style>

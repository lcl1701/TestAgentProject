<template>
  <div class="chat-layout">
    <!-- ========== 左侧：会话列表侧边栏 ========== -->
    <aside class="session-sidebar">
      <div class="sidebar-header">
        <el-button type="primary" :icon="Plus" @click="startNewSession" class="new-chat-btn">
          新对话
        </el-button>
      </div>

      <div class="session-list-title">历史会话</div>

      <div v-if="sessionsLoading" class="sessions-loading">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>加载中...</span>
      </div>

      <div v-else-if="chatSessions.length === 0" class="sessions-empty">
        暂无历史会话
      </div>

      <div v-else class="session-list">
        <div
          v-for="session in chatSessions"
          :key="session.session_id"
          :class="['session-item', { active: currentSessionId === session.session_id }]"
          @click="switchSession(session.session_id)"
        >
          <div class="session-info">
            <div class="session-title">{{ session.title || '未命名会话' }}</div>
            <div class="session-meta">
              <span>{{ session.message_count }} 条消息</span>
              <span>{{ formatTime(session.updated_at) }}</span>
            </div>
          </div>
          <el-button
            type="danger"
            :icon="Delete"
            size="small"
            circle
            class="session-delete-btn"
            @click.stop="handleDeleteSession(session.session_id)"
          />
        </div>
      </div>

      <div v-if="sessionsTotal > chatSessions.length" class="load-more">
        <el-button text size="small" @click="loadMoreSessions">加载更多</el-button>
      </div>
    </aside>

    <!-- ========== 右侧：聊天主区域 ========== -->
    <div class="chat-view">
      <!-- 消息列表 -->
      <div class="chat-messages" ref="messagesRef" @scroll="checkScrollPosition">
        <div v-if="messages.length === 0" class="empty-hint">
          <el-icon :size="48" color="#c0c4cc"><ChatDotRound /></el-icon>
          <p>你好！我是软件测试AI助手，可以回答测试相关问题。</p>
          <p>试试问我：「如何设计一个登录功能的测试用例？」</p>
        </div>

        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          :class="['chat-message', msg.role === 'user' ? 'user-message' : 'ai-message']"
        >
          <div class="avatar">{{ msg.role === 'user' ? '我' : 'AI' }}</div>
          <div class="message-content">
            <div v-if="msg.role === 'assistant'" class="markdown-body" v-html="renderMarkdown(msg.content)"></div>
            <div v-else>{{ msg.content }}</div>
            <!-- 来源标签 -->
            <div v-if="msg.sources && msg.sources.length" class="sources-area">
              <span style="font-size: 12px; color: #909399;">参考来源：</span>
              <span v-for="src in msg.sources" :key="src" class="source-tag">{{ src }}</span>
            </div>
          </div>
        </div>

        <!-- 正在思考指示器 -->
        <div v-if="isLoading" class="chat-message ai-message">
          <div class="avatar">AI</div>
          <div class="message-content">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span style="margin-left: 8px; color: #909399;">正在思考中...</span>
          </div>
        </div>
      </div>

      <!-- 回到底部按钮 -->
      <transition name="fade">
        <div v-if="showScrollBtn" class="scroll-to-bottom-btn" @click="scrollToBottomForce">
          <el-icon :size="18"><ArrowDown /></el-icon>
          <span>回到底部</span>
        </div>
      </transition>

      <!-- 输入区域 -->
      <div class="chat-input-area">
        <el-switch
          v-model="useRag"
          active-text="RAG知识库"
          inactive-text="通用模式"
          style="margin-bottom: 8px;"
        />
        <div class="input-row">
          <el-input
            v-model="inputMessage"
            type="textarea"
            :autosize="{ minRows: 1, maxRows: 4 }"
            placeholder="输入你的测试问题..."
            @keydown.enter.exact.prevent="sendMessage"
            :disabled="isLoading"
          />
          <el-button
            type="primary"
            :icon="Promotion"
            @click="sendMessage"
            :loading="isLoading"
            :disabled="!inputMessage.trim()"
            circle
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, onMounted } from 'vue'
import { Promotion, Plus, Delete, ChatDotRound, Loading, ArrowDown } from '@element-plus/icons-vue'
import { marked } from 'marked'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  chatStream,
  getChatSessions,
  getSessionMessages,
  deleteChatSession,
} from '../api'

// ========== 消息相关状态 ==========
const messages = ref([])
const inputMessage = ref('')
const isLoading = ref(false)
const useRag = ref(true)
const messagesRef = ref(null)
const isAtBottom = ref(true)     // 用户是否在消息列表底部附近
const showScrollBtn = ref(false) // 是否显示"回到底部"按钮

// ========== 会话管理状态 ==========
const chatSessions = ref([])
const sessionsLoading = ref(false)
const sessionsTotal = ref(0)
const currentSessionId = ref(null)
const sessionsPage = ref(1)
const sessionsPageSize = 20

// ========== 工具函数 ==========

const renderMarkdown = (content) => {
  return marked(content || '', { breaks: true })
}

/** 距底部多远以内视为"在底部" */
const SCROLL_THRESHOLD = 80

/**
 * 智能滚动：仅当用户在底部附近时才自动滚到底部
 * AI 流式输出时每次 chunk 调用此函数，不会打断用户浏览
 */
const scrollToBottom = () => {
  if (!isAtBottom.value) return
  nextTick(() => {
    if (messagesRef.value) {
      messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    }
  })
}

/**
 * 强制滚动到底部（供"回到底部"按钮使用）
 */
const scrollToBottomForce = () => {
  if (messagesRef.value) {
    messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    isAtBottom.value = true
    showScrollBtn.value = false
  }
}

/**
 * 监听消息列表滚动事件，更新 isAtBottom 状态
 */
const checkScrollPosition = () => {
  const el = messagesRef.value
  if (!el) return
  const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  isAtBottom.value = distanceFromBottom <= SCROLL_THRESHOLD
  showScrollBtn.value = distanceFromBottom > SCROLL_THRESHOLD * 2
}

/**
 * 格式化时间显示
 */
const formatTime = (dateStr) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  const now = new Date()
  const diffMs = now - date
  const diffMin = Math.floor(diffMs / 60000)
  const diffHour = Math.floor(diffMs / 3600000)
  const diffDay = Math.floor(diffMs / 86400000)

  if (diffMin < 1) return '刚刚'
  if (diffMin < 60) return `${diffMin}分钟前`
  if (diffHour < 24) return `${diffHour}小时前`
  if (diffDay < 7) return `${diffDay}天前`

  // 超过7天显示具体日期
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hour = String(date.getHours()).padStart(2, '0')
  const minute = String(date.getMinutes()).padStart(2, '0')
  return `${month}-${day} ${hour}:${minute}`
}

// ========== 会话管理函数 ==========

/**
 * 加载历史会话列表
 */
const loadSessions = async (page = 1) => {
  sessionsLoading.value = true
  try {
    const res = await getChatSessions(page, sessionsPageSize)
    if (page === 1) {
      chatSessions.value = res.items || res.sessions || []
    } else {
      chatSessions.value.push(...(res.items || res.sessions || []))
    }
    sessionsTotal.value = res.total || 0
    sessionsPage.value = page
  } catch (err) {
    // 401 已由 axios 拦截器处理跳转，不再弹出错误提示
    if (err._isAuthRedirect) return
    console.error('加载会话列表失败:', err)
    ElMessage.error('加载会话列表失败')
  } finally {
    sessionsLoading.value = false
  }
}

/**
 * 加载更多会话（分页）
 */
const loadMoreSessions = () => {
  loadSessions(sessionsPage.value + 1)
}

/**
 * 切换到历史会话，加载其消息
 */
const switchSession = async (sessionId) => {
  if (currentSessionId.value === sessionId) return
  if (isLoading.value) {
    ElMessage.warning('请等待当前对话完成')
    return
  }

  currentSessionId.value = sessionId
  messages.value = []
  isLoading.value = true
  isAtBottom.value = true
  showScrollBtn.value = false

  try {
    const res = await getSessionMessages(sessionId)
    const items = res.items || res.messages || []
    // 按时间正序排列（API 可能返回倒序）
    items.sort((a, b) => new Date(a.created_at) - new Date(b.created_at))
    messages.value = items.map((m) => ({
      role: m.role,
      content: m.content,
      sources: m.sources || [],
    }))
    scrollToBottom()
  } catch (err) {
    console.error('加载会话消息失败:', err)
    ElMessage.error('加载会话消息失败')
    currentSessionId.value = null
  } finally {
    isLoading.value = false
  }
}

/**
 * 删除会话
 */
const handleDeleteSession = async (sessionId) => {
  try {
    await ElMessageBox.confirm('确定要删除该会话吗？删除后不可恢复。', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    // 用户取消
    return
  }

  try {
    await deleteChatSession(sessionId)
    ElMessage.success('会话已删除')

    // 如果删除的是当前查看的会话，重置到空状态
    if (currentSessionId.value === sessionId) {
      currentSessionId.value = null
      messages.value = []
    }

    // 重新加载会话列表
    await loadSessions()
  } catch (err) {
    console.error('删除会话失败:', err)
    ElMessage.error('删除会话失败')
  }
}

/**
 * 开始新对话（重置当前状态）
 */
const startNewSession = () => {
  if (isLoading.value) {
    ElMessage.warning('请等待当前对话完成')
    return
  }
  currentSessionId.value = null
  messages.value = []
  isAtBottom.value = true
  showScrollBtn.value = false
}

// ========== 发送消息 ==========

const sendMessage = async () => {
  const msg = inputMessage.value.trim()
  if (!msg || isLoading.value) return

  // 添加用户消息
  messages.value.push({ role: 'user', content: msg })
  inputMessage.value = ''
  isLoading.value = true
  isAtBottom.value = true
  showScrollBtn.value = false
  scrollToBottom()

  // 添加 AI 占位消息
  const aiMsgIndex = messages.value.length
  messages.value.push({ role: 'assistant', content: '', sources: [] })

  try {
    await chatStream(
      msg,
      // onChunk
      (chunk) => {
        messages.value[aiMsgIndex].content += chunk
        scrollToBottom()
      },
      // onDone
      (sources) => {
        messages.value[aiMsgIndex].sources = sources || []
        isLoading.value = false
        scrollToBottom()
        // 对话完成后刷新会话列表（可能产生了新会话）
        loadSessions()
      },
      useRag.value,
      // onError — LLM 调用失败时（如 API Key 无效、限流等）
      (errorMsg, errorType) => {
        messages.value[aiMsgIndex].content = `⚠ LLM 服务调用失败，请检查模型配置（${errorType}）。\n\n详细信息：${errorMsg}`
        ElMessage.warning('模型调用失败，请检查 LLM 配置')
        isLoading.value = false
        scrollToBottom()
      },
      // sessionId — 有当前会话则继续，没有则后端自动创建新会话
      currentSessionId.value,
      // onSession — 后端返回会话ID时更新本地状态
      (sessionId) => {
        currentSessionId.value = sessionId
      }
    )
  } catch (err) {
    messages.value[aiMsgIndex].content = '抱歉，请求出现错误，请稍后重试。'
    isLoading.value = false
  }
}

// ========== 生命周期 ==========

onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
/* ========== 整体布局：左侧会话列表 + 右侧聊天区 ========== */
.chat-layout {
  display: flex;
  height: calc(100vh - 100px);
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  overflow: hidden;
}

/* ========== 左侧会话侧边栏 ========== */
.session-sidebar {
  width: 280px;
  min-width: 280px;
  border-right: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
  background: #fafbfc;
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid #e4e7ed;
}

.new-chat-btn {
  width: 100%;
}

.session-list-title {
  padding: 12px 16px 8px;
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  letter-spacing: 0.5px;
}

.sessions-loading {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 20px 16px;
  color: #909399;
  font-size: 13px;
  justify-content: center;
}

.sessions-empty {
  padding: 20px 16px;
  text-align: center;
  color: #c0c4cc;
  font-size: 13px;
}

.session-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px;
}

.session-item {
  display: flex;
  align-items: center;
  padding: 12px;
  margin-bottom: 4px;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.2s;

  &:hover {
    background: #ecf0f5;
  }

  &.active {
    background: #e8f0fe;
    border-left: 3px solid #409eff;
  }
}

.session-info {
  flex: 1;
  min-width: 0;
  margin-right: 8px;
}

.session-title {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.session-meta {
  display: flex;
  gap: 12px;
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
}

.session-delete-btn {
  opacity: 0;
  transition: opacity 0.2s;
  flex-shrink: 0;
}

.session-item:hover .session-delete-btn {
  opacity: 1;
}

.load-more {
  padding: 8px 16px;
  text-align: center;
  border-top: 1px solid #ebeef5;
}

/* ========== 右侧聊天主区域 ========== */
.chat-view {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  position: relative;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
}

.empty-hint {
  text-align: center;
  padding: 80px 20px;
  color: #909399;

  p {
    margin-top: 12px;
    font-size: 14px;
  }
}

.sources-area {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed #e4e7ed;
}

.chat-input-area {
  padding: 16px 24px;
  border-top: 1px solid #e4e7ed;
  background: #fafafa;
}

.input-row {
  display: flex;
  gap: 12px;
  align-items: flex-end;
}

/* ========== 回到底部悬浮按钮 ========== */
.scroll-to-bottom-btn {
  position: absolute;
  right: 24px;
  bottom: 90px;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 16px;
  background: #fff;
  border: 1px solid #dcdfe6;
  border-radius: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  color: #409eff;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
  user-select: none;

  &:hover {
    background: #ecf5ff;
    border-color: #409eff;
    box-shadow: 0 4px 16px rgba(64, 158, 255, 0.2);
  }
}

/* 淡入淡出过渡 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>

/**
 * API 请求封装层
 * 统一管理前后端 API 调用
 */
import axios from 'axios'
import { useAuth } from '../stores/auth'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000, // 2分钟超时（AI 生成可能较慢）
  headers: { 'Content-Type': 'application/json' },
})

// ========== 请求拦截器：自动附加 JWT Token ==========

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// ========== 响应拦截器：处理 401 自动跳转登录 ==========

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // 标记此错误已触发认证跳转，组件 catch 中可据此跳过自身的错误提示
      error._isAuthRedirect = true
      const { clearAuth } = useAuth()
      clearAuth()
      // 避免多个并发 401 重复跳转
      if (router.currentRoute.value.path !== '/login') {
        router.push('/login')
      }
    }
    return Promise.reject(error)
  }
)

// 获取当前选择的模型提供商
const getProvider = () => {
  return window.localStorage.getItem('current_provider') || null
}

// ========== 认证相关 ==========

export const login = (data) => api.post('/auth/login', data).then(r => r.data)
export const register = (data) => api.post('/auth/register', data).then(r => r.data)
export const getMe = () => api.get('/auth/me').then(r => r.data)
export const updateMe = (data) => api.put('/auth/me', data).then(r => r.data)
export const changePassword = (data) => api.post('/auth/change-password', data).then(r => r.data)

// ========== 配置相关 ==========

export const getProviders = () => api.get('/config/providers').then(r => r.data)
export const healthCheck = () => api.get('/health').then(r => r.data)

// ========== 智能对话 ==========

export const chatSend = (message, useRag = true) => {
  return api.post('/chat/send', {
    message,
    provider: getProvider(),
    use_rag: useRag,
  }).then(r => r.data)
}

/**
 * 流式对话（SSE）
 * @param {string} message - 用户消息
 * @param {function} onChunk - 收到文本片段时的回调
 * @param {function} onDone - 完成时的回调
 * @param {boolean} useRag - 是否使用 RAG
 * @param {function} onError - LLM 调用出错时的回调 (message, errorType)
 * @param {string|null} sessionId - 会话ID，传入则继续当前会话，不传则新建
 * @param {function} onSession - 收到会话ID时的回调 (sessionId)
 */
export const chatStream = async (message, onChunk, onDone, useRag = true, onError = null, sessionId = null, onSession = null) => {
  const token = localStorage.getItem('auth_token')
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      message,
      provider: getProvider(),
      use_rag: useRag,
      ...(sessionId ? { session_id: sessionId } : {}),
    }),
  })

  // 处理 401
  if (response.status === 401) {
    const { clearAuth } = useAuth()
    clearAuth()
    router.push('/login')
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          if (data.type === 'chunk') {
            onChunk(data.content)
          } else if (data.type === 'session') {
            if (onSession) onSession(data.session_id)
          } else if (data.type === 'error') {
            if (onError) onError(data.message, data.error_type)
          } else if (data.type === 'sources') {
            onDone(data.sources)
          } else if (data.type === 'done') {
            onDone([])
          }
        } catch (e) {
          // 忽略解析错误
        }
      }
    }
  }
}

// ========== 用例设计 ==========

export const parseRequirementDocument = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/testcase/parse-document', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then(r => r.data)
}

export const generateTestCase = (data) => {
  return api.post('/testcase/generate', {
    ...data,
    provider: getProvider(),
  }, { timeout: 600000 }).then(r => r.data)  // 大批量生成可能耗时较长，设为10分钟
}

export const getTestCaseHistory = (page = 1, pageSize = 20, testType = null) => {
  const params = { page, page_size: pageSize }
  if (testType) params.test_type = testType
  return api.get('/testcase/history', { params }).then(r => r.data)
}

export const getTestCaseRecord = (id) => api.get(`/testcase/history/${id}`).then(r => r.data)

export const searchTestCaseHistory = (query, testType = null, topK = 5) => {
  const params = { query, top_k: topK }
  if (testType) params.test_type = testType
  return api.get('/testcase/history/search', { params }).then(r => r.data)
}

// ========== 缺陷分析 ==========

export const analyzeDefect = (data) => {
  return api.post('/defect/analyze', {
    ...data,
    provider: getProvider(),
  }).then(r => r.data)
}

export const getDefectHistory = (page = 1, pageSize = 20, analysisType = null) => {
  const params = { page, page_size: pageSize }
  if (analysisType) params.analysis_type = analysisType
  return api.get('/defect/history', { params }).then(r => r.data)
}

export const getDefectRecord = (id) => api.get(`/defect/history/${id}`).then(r => r.data)

export const searchDefectHistory = (query, severity = null, topK = 5) => {
  const params = { query, top_k: topK }
  if (severity) params.severity = severity
  return api.get('/defect/history/search', { params }).then(r => r.data)
}

// ========== 测试报告 ==========

export const generateReport = (data) => {
  return api.post('/report/generate', {
    ...data,
    provider: getProvider(),
  }).then(r => r.data)
}

export const getReportHistory = (page = 1, pageSize = 20, reportType = null) => {
  const params = { page, page_size: pageSize }
  if (reportType) params.report_type = reportType
  return api.get('/report/history', { params }).then(r => r.data)
}

export const getReportRecord = (id) => api.get(`/report/history/${id}`).then(r => r.data)

// ========== 知识库管理 ==========

export const uploadDocument = (file, collection = null, replace = false) => {
  const formData = new FormData()
  formData.append('file', file)
  const params = { replace }
  if (collection) params.collection = collection
  return api.post('/knowledge/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    params,
  }).then(r => r.data)
}

export const searchKnowledge = (query, topK = 5, collection = null, searchMode = 'similarity') => {
  const body = { query, top_k: topK, search_mode: searchMode }
  if (collection) body.collection = collection
  return api.post('/knowledge/search', body).then(r => r.data)
}

export const getKnowledgeStats = () => api.get('/knowledge/stats').then(r => r.data)

export const deleteDocument = (filename, collection = null) => {
  const params = {}
  if (collection) params.collection = collection
  return api.delete(`/knowledge/document/${filename}`, { params }).then(r => r.data)
}

export const clearKnowledge = (collection = null) => {
  const params = {}
  if (collection) params.collection = collection
  return api.delete('/knowledge/clear', { params }).then(r => r.data)
}

export const listDocuments = (collection = null, page = 1, pageSize = 20) => {
  const params = { page, page_size: pageSize }
  if (collection) params.collection = collection
  return api.get('/knowledge/documents', { params }).then(r => r.data)
}

export const listCollections = () => api.get('/knowledge/collections').then(r => r.data)

export const createCollection = (name) => api.post('/knowledge/collections', null, { params: { name } }).then(r => r.data)

export const deleteCollection = (name) => api.delete(`/knowledge/collections/${name}`).then(r => r.data)

// ========== 对话会话管理 ==========

export const getChatSessions = (page = 1, pageSize = 20) => {
  return api.get('/chat/sessions', { params: { page, page_size: pageSize } }).then(r => r.data)
}

export const getSessionMessages = (sessionId, page = 1, pageSize = 50) => {
  return api.get(`/chat/sessions/${sessionId}/messages`, {
    params: { page, page_size: pageSize },
  }).then(r => r.data)
}

export const deleteChatSession = (sessionId) => api.delete(`/chat/sessions/${sessionId}`).then(r => r.data)

// ========== LLM 配置管理 ==========

export const getLLMConfigs = () => api.get('/llm-config').then(r => r.data)

export const updateLLMConfig = (provider, data) => api.put(`/llm-config/${provider}`, data).then(r => r.data)

export const activateProvider = (provider) => api.post('/llm-config/activate', { provider }).then(r => r.data)

// ========== 提示词模板管理 ==========

export const getPromptTemplates = () => api.get('/prompts').then(r => r.data)

export const getPromptTemplate = (moduleType) => api.get(`/prompts/${moduleType}`).then(r => r.data)

export const updatePromptTemplate = (moduleType, data) => api.put(`/prompts/${moduleType}`, data).then(r => r.data)

export const createPromptTemplate = (data) => api.post('/prompts', data).then(r => r.data)

export const deletePromptTemplate = (moduleType) => api.delete(`/prompts/${moduleType}`).then(r => r.data)

export const resetPromptTemplate = (moduleType) => api.post(`/prompts/reset/${moduleType}`).then(r => r.data)

// ========== 测试用例导出 ==========

export const exportTestCases = (testCases, format, module) => {
  return api.post('/testcase/export', {
    test_cases: testCases,
    format: format,
    module: module,
  }, {
    responseType: 'blob',
  }).then(r => {
    // 处理文件下载
    const blob = new Blob([r.data])
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url

    // 从 Content-Disposition 获取文件名（支持 RFC 5987 编码）
    const disposition = r.headers['content-disposition']
    if (disposition) {
      const utf8Match = disposition.match(/filename\*=UTF-8''(.+)/i)
      const basicMatch = disposition.match(/filename="(.+?)"/)
      if (utf8Match) {
        a.download = decodeURIComponent(utf8Match[1])
      } else if (basicMatch) {
        a.download = basicMatch[1]
      }
    } else {
      const ext = format === 'excel' ? 'xlsx' : format
      a.download = `testcases_${module || 'export'}_${Date.now()}.${ext}`
    }

    a.click()
    URL.revokeObjectURL(url)
  })
}

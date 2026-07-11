/**
 * 认证状态管理
 * 使用 Vue 响应式 API 管理用户登录状态
 */
import { reactive, readonly } from 'vue'

const TOKEN_KEY = 'auth_token'
const USER_KEY = 'auth_user'

// 从 localStorage 恢复状态
const savedToken = localStorage.getItem(TOKEN_KEY)
const savedUser = localStorage.getItem(USER_KEY)

const state = reactive({
  token: savedToken || null,
  user: savedUser ? JSON.parse(savedUser) : null,
  isLoggedIn: !!savedToken,
})

/** 保存登录信息 */
function setAuth(token, user) {
  state.token = token
  state.user = user
  state.isLoggedIn = true
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

/** 清除登录信息 */
function clearAuth() {
  state.token = null
  state.user = null
  state.isLoggedIn = false
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

/** 更新用户信息 */
function updateUser(user) {
  state.user = user
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export const useAuth = () => {
  return {
    state: readonly(state),
    setAuth,
    clearAuth,
    updateUser,
  }
}

import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/LoginView.vue'),
    meta: { guest: true },  // 仅游客可访问（已登录用户会被重定向）
  },
  {
    path: '/',
    redirect: '/chat',
  },
  {
    path: '/chat',
    name: 'Chat',
    component: () => import('../views/ChatView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/testcase',
    name: 'TestCase',
    component: () => import('../views/TestCaseView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/defect',
    name: 'Defect',
    component: () => import('../views/DefectView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/report',
    name: 'Report',
    component: () => import('../views/ReportView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/knowledge',
    name: 'Knowledge',
    component: () => import('../views/KnowledgeView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'),
    meta: { requiresAuth: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// ========== JWT 过期检测 ==========

/**
 * 解析 JWT payload 中的 exp 字段，判断 token 是否已过期
 * 仅做前端侧的过期预判，不做签名校验（签名由后端负责）
 */
function isTokenExpired(token) {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return true
    // base64url → base64
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/')
    const payload = JSON.parse(decodeURIComponent(
      atob(base64).split('').map(c =>
        '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)
      ).join('')
    ))
    if (!payload.exp) return false // 无过期字段，视为有效
    // exp 是秒级时间戳，留 30 秒缓冲避免边界问题
    return Date.now() >= (payload.exp - 30) * 1000
  } catch {
    return true // 解析失败视为过期
  }
}

// ========== 路由守卫 ==========

router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('auth_token')
  const isLoggedIn = !!token && !isTokenExpired(token)

  // token 存在但已过期 → 清除本地状态，跳转登录页
  if (token && isTokenExpired(token)) {
    localStorage.removeItem('auth_token')
    localStorage.removeItem('auth_user')
    next({ path: '/login', query: { redirect: to.fullPath } })
    return
  }

  // 需要登录但未登录 → 跳转登录页
  if (to.meta.requiresAuth && !isLoggedIn) {
    next({ path: '/login', query: { redirect: to.fullPath } })
    return
  }

  // 已登录用户访问登录页 → 跳转首页
  if (to.meta.guest && isLoggedIn) {
    next('/chat')
    return
  }

  next()
})

export default router

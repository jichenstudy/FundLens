<template>
  <div v-if="visible" class="auth-overlay" :style="{ backgroundImage: `url(${bgImage})` }">
    <div class="auth-card">
      <!-- 锁图标 -->
      <div class="auth-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
        </svg>
      </div>
      <!-- 浮动标签输入框 -->
      <div
        class="input-wrapper"
        :class="{
          'input-wrapper--focused': focused,
          'input-wrapper--error': error,
          'input-wrapper--filled': password
        }"
      >
        <label class="input-label">请输入访问密码</label>
        <input
          v-model="password"
          type="password"
          class="auth-input"
          @focus="focused = true"
          @blur="focused = false"
          @keyup.enter="handleLogin"
          ref="passwordInput"
        />
      </div>
      <!-- 进入按钮 -->
      <button class="auth-btn" @click="handleLogin" :disabled="loading" :class="{ 'auth-btn--loading': loading }">
        <span class="btn-text" :class="{ 'btn-text--hidden': loading }">进 入</span>
        <span v-if="loading" class="btn-spinner"></span>
      </button>
      <!-- 错误提示 -->
      <transition name="error-fade">
        <p v-if="error" class="auth-error">{{ error }}</p>
      </transition>
    </div>
  </div>
</template>

<script>
import { ref, nextTick } from 'vue'
import { authAPI } from '../services/api.js'
import bgImage from '../assets/background.jpg'

export default {
  name: 'AuthGuard',
  emits: ['authenticated'],
  setup(props, { emit }) {
    const visible = ref(false)
    const password = ref('')
    const loading = ref(false)
    const error = ref('')
    const focused = ref(false)
    const passwordInput = ref(null)

    const checkAuth = async () => {
      try {
        const res = await authAPI.checkStatus()
        if (res.data) {
          if (res.data.auth_enabled && !res.data.authenticated) {
            visible.value = true
            await nextTick()
            passwordInput.value?.focus()
          } else {
            visible.value = false
            emit('authenticated', true)
          }
        }
      } catch (e) {
        console.error('认证状态检查失败:', e)
        emit('authenticated', true)
      }
    }

    const handleLogin = async () => {
      const pwd = password.value.trim()
      if (!pwd) {
        error.value = '请输入密码'
        return
      }
      loading.value = true
      error.value = ''
      try {
        const res = await authAPI.login(pwd)
        if (res.data && res.data.success) {
          visible.value = false
          password.value = ''
          emit('authenticated', true)
        }
      } catch (e) {
        if (e.response && e.response.status === 401) {
          error.value = e.response.data?.error || '密码错误'
        } else {
          error.value = '验证失败，请检查网络'
        }
        // 错误抖动
        passwordInput.value?.classList.add('shake')
        setTimeout(() => passwordInput.value?.classList.remove('shake'), 500)
      } finally {
        loading.value = false
      }
    }

    window.addEventListener('auth:required', () => {
      visible.value = true
      password.value = ''
      error.value = ''
      nextTick(() => {
        passwordInput.value?.focus()
      })
    })

    checkAuth()

    return { visible, password, loading, error, focused, passwordInput, handleLogin, bgImage }
  }
}
</script>

<style scoped>
.auth-overlay {
  position: fixed;
  inset: 0;
  background: center/cover no-repeat #1a1a2e;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
  animation: overlay-in 0.5s ease;
}

.auth-overlay::before {
  content: '';
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  z-index: 0;
}

@keyframes overlay-in {
  from { opacity: 0; }
  to { opacity: 1; }
}

/* ===== 卡片 ===== */
.auth-card {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 28px;
  width: 340px;
  max-width: 90vw;
  animation: card-up 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes card-up {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ===== 锁图标 ===== */
.auth-icon {
  width: 40px;
  height: 40px;
  color: rgba(255, 255, 255, 0.7);
  opacity: 0;
  animation: icon-in 0.5s 0.2s ease forwards;
}

.auth-icon svg {
  width: 100%;
  height: 100%;
}

@keyframes icon-in {
  from { opacity: 0; transform: scale(0.8); }
  to { opacity: 1; transform: scale(1); }
}

/* ===== 浮动标签输入框 ===== */
.input-wrapper {
  position: relative;
  width: 100%;
}

.input-label {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  color: rgba(255, 255, 255, 0.5);
  font-size: 15px;
  letter-spacing: 1px;
  pointer-events: none;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 1;
  white-space: nowrap;
}

/* 聚焦或有内容时：隐藏提示文字 */
.input-wrapper--focused .input-label,
.input-wrapper--filled .input-label {
  opacity: 0;
}

/* 错误时标签变红 */
.input-wrapper--error .input-label {
  color: rgba(255, 107, 107, 0.8);
}

.auth-input {
  width: 100%;
  padding: 16px 24px 16px 24px;
  border: none;
  border-bottom: 2px solid rgba(255, 255, 255, 0.2);
  background: transparent;
  color: #ffffff;
  font-size: 15px;
  outline: none;
  text-align: center;
  letter-spacing: 2px;
  transition: border-color 0.3s, box-shadow 0.3s;
}

.auth-input:focus {
  border-bottom-color: rgba(255, 255, 255, 0.7);
}

.input-wrapper--error .auth-input {
  border-bottom-color: rgba(255, 107, 107, 0.7);
}

/* 输入框抖动动画 */
.auth-input.shake {
  animation: shake 0.4s ease;
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  20% { transform: translateX(-6px); }
  40% { transform: translateX(6px); }
  60% { transform: translateX(-4px); }
  80% { transform: translateX(4px); }
}

/* ===== 按钮 ===== */
.auth-btn {
  position: relative;
  width: 100%;
  padding: 15px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 50px;
  background: rgba(255, 255, 255, 0.12);
  color: #ffffff;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  letter-spacing: 8px;
  overflow: hidden;
  transition: background 0.3s, border-color 0.3s, transform 0.15s, box-shadow 0.3s;
}

.auth-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.2);
  border-color: rgba(255, 255, 255, 0.35);
  box-shadow: 0 0 30px rgba(255, 255, 255, 0.06);
  transform: translateY(-1px);
}

.auth-btn:active:not(:disabled) {
  transform: scale(0.98);
}

.auth-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-text {
  transition: opacity 0.2s;
}

.btn-text--hidden {
  opacity: 0;
}

/* 加载旋转 */
.btn-spinner {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 18px;
  height: 18px;
  margin: -9px 0 0 -9px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #ffffff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* ===== 错误提示 ===== */
.auth-error {
  color: #ff6b6b;
  font-size: 13px;
  margin: 0;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
}

/* 错误提示淡入 */
.error-fade-enter-active {
  animation: error-in 0.25s ease;
}

.error-fade-leave-active {
  transition: opacity 0.2s;
}

.error-fade-leave-to {
  opacity: 0;
}

@keyframes error-in {
  from { opacity: 0; transform: translateY(-6px); }
  to { opacity: 1; transform: translateY(0); }
}
</style>
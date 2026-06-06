<template>
  <div class="market-review-wrapper">
    <!-- 折叠栏 - 始终显示 -->
    <div class="review-toggle-bar" @click="toggleExpand">
      <div class="toggle-left">
        <span class="toggle-icon">{{ expanded ? '📊' : '📋' }}</span>
        <span class="toggle-title">市场复盘</span>
        <span class="toggle-date-badge">{{ selectedDate || todayStr }}</span>
        <span v-if="!expanded && reviewData && reviewData.status === 'completed'" class="toggle-hint">已有报告</span>
        <span v-if="!expanded && generating" class="toggle-generating">
          <span class="mini-spinner"></span> 生成中...
        </span>
      </div>
      <div class="toggle-right">
        <span class="expand-arrow" :class="{ expanded: expanded }">▶</span>
      </div>
    </div>

    <!-- 展开内容 -->
    <div v-show="expanded" class="review-content">
      <!-- 控制栏 -->
      <div class="review-controls">
        <div class="controls-left">
          <label class="date-label">📅</label>
          <input
            type="date"
            v-model="selectedDate"
            :max="todayStr"
            class="date-input"
            @change="onDateChange"
          />
          <button
            v-if="availableDates.length > 1"
            class="quick-dates-btn"
            @click="showDateList = !showDateList"
          >
            历史记录 ({{ availableDates.length }})
          </button>
          <span class="review-status" v-if="reviewData && reviewData.status === 'completed'">
            {{ reviewData.updated_time }} 生成
          </span>
        </div>
        <div class="controls-right">
          <template v-if="selectedDate === todayStr">
            <button
              v-if="reviewData && reviewData.status === 'completed'"
              class="reanalyze-btn"
              :disabled="generating"
              @click="startGenerate"
            >
              {{ generating ? '分析中...' : '🔄 重新分析' }}
            </button>
            <button
              v-else
              class="generate-btn"
              :disabled="generating"
              @click="startGenerate"
            >
              <span v-if="generating" class="btn-spinner"></span>
              {{ generating ? '生成中...' : '🔍 生成复盘报告' }}
            </button>
          </template>
          <span v-else class="readonly-hint">📖 历史查看（仅当天可生成）</span>
        </div>
      </div>

      <!-- 日期快速选择列表 -->
      <div v-if="showDateList && availableDates.length > 0" class="date-list">
        <span
          v-for="d in availableDates"
          :key="d"
          class="date-chip"
          :class="{ active: d === selectedDate }"
        >
          <span class="date-chip-text" @click="selectDate(d)">{{ d }}</span>
          <span class="date-chip-del" @click.stop="deleteDate(d)" title="删除此记录">✕</span>
        </span>
      </div>
      <div v-if="loading" class="loading-area">
        <div class="loading-text">加载中...</div>
      </div>

      <!-- 生成进度 -->
      <div v-else-if="generating" class="generating-area">
        <div class="gen-progress">
          <div class="gen-header">
            <span class="pulse-dot"></span>
            <span>正在生成市场复盘报告</span>
          </div>
          <div class="gen-steps">
            <div
              v-for="step in genSteps"
              :key="step.step"
              class="gen-step"
              :class="{
                active: currentGenStep === step.step,
                done: currentGenStep > step.step
              }"
            >
              <span class="gen-step-dot">
                <span v-if="currentGenStep > step.step">✓</span>
                <span v-else-if="currentGenStep === step.step" class="gen-spinner"></span>
                <span v-else>{{ step.step }}</span>
              </span>
              <span class="gen-step-label">{{ step.label }}</span>
            </div>
          </div>
          <div class="gen-msg">{{ stepMessage || '准备中...' }}</div>
        </div>
      </div>

      <!-- 无数据 -->
      <div v-else-if="!reviewData && !loading" class="empty-area">
        <div class="empty-icon">📭</div>
        <p>暂无{{ selectedDate }}的复盘数据</p>
        <p class="empty-hint" v-if="selectedDate === todayStr">点击"生成复盘报告"按钮开始 AI 分析</p>
        <p class="empty-hint" v-else>该日期暂无报告，切换至今天可生成</p>
      </div>

      <!-- 报告展示 -->
      <div v-else-if="reviewData && reviewData.status === 'completed'" class="report-area">
        <!-- 指数卡片 - 默认折叠 -->
        <div v-if="reviewData.indices && reviewData.indices.length > 0" v-show="showIndexCards" class="index-cards">
          <div
            v-for="idx in reviewData.indices.slice(0, 6)"
            :key="idx.code"
            class="index-card"
            :class="idx.change_pct >= 0 ? 'up' : 'down'"
          >
            <div class="ic-name">{{ idx.name }}</div>
            <div class="ic-price">{{ idx.current.toFixed(2) }}</div>
            <div class="ic-change">
              <span class="ic-pct">{{ idx.change_pct >= 0 ? '+' : '' }}{{ idx.change_pct.toFixed(2) }}%</span>
              <span class="ic-amt">{{ idx.change >= 0 ? '+' : '' }}{{ idx.change.toFixed(2) }}</span>
            </div>
          </div>
        </div>

        <!-- 涨跌统计 -->
        <div v-if="reviewData.statistics && Object.keys(reviewData.statistics).length > 0" class="stats-bar">
          <span class="stat-item up">🔴 {{ reviewData.statistics.up_count }}家上涨</span>
          <span class="stat-item down">🟢 {{ reviewData.statistics.down_count }}家下跌</span>
          <span class="stat-item">⚪ {{ reviewData.statistics.flat_count }}家平盘</span>
          <span class="stat-item">📈 涨停 {{ reviewData.statistics.limit_up_count }}</span>
          <span class="stat-item">📉 跌停 {{ reviewData.statistics.limit_down_count }}</span>
          <span v-if="reviewData.statistics.total_amount" class="stat-item">💰 {{ reviewData.statistics.total_amount.toFixed(2) }}亿</span>
          <button
            v-if="reviewData.indices && reviewData.indices.length > 0"
            class="index-toggle-btn"
            @click="showIndexCards = !showIndexCards"
            :title="showIndexCards ? '收起当日行情' : '展开当日行情'"
          >
            {{ showIndexCards ? '▲' : '▼' }} 当日行情
          </button>
        </div>

        <!-- Markdown 报告内容 -->
        <div class="report-body markdown-content" v-html="parsedReport"></div>

        <!-- 报告底部信息 -->
        <div class="report-footer">
          更新于：{{ reviewData.updated_time }}
        </div>
      </div>

      <!-- 错误状态 -->
      <div v-else-if="reviewData && reviewData.status === 'error'" class="error-area">
        <div class="error-msg">
          <span class="error-icon">⚠️</span>
          {{ reviewData.error_message || '生成失败' }}
        </div>
        <button class="retry-btn" @click="startGenerate">🔄 重新生成</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { marketAPI } from '../services/api'

// 状态
const expanded = ref(false)
const showIndexCards = ref(false)  // 指数卡片默认折叠
const loading = ref(false)
const generating = ref(false)
const reviewData = ref(null)
const selectedDate = ref('')
const availableDates = ref([])
const showDateList = ref(false)
const currentGenStep = ref(0)
const stepMessage = ref('')
const latestDate = ref('')

// 轮询
let pollTimer = null
let pollCount = 0
const MAX_POLL = 120

const todayStr = new Date().toISOString().split('T')[0]

const genSteps = [
  { step: 1, label: '获取市场数据' },
  { step: 2, label: '搜索市场新闻' },
  { step: 3, label: 'AI生成报告' },
  { step: 4, label: '完成' },
]

// Markdown 解析
const parsedReport = computed(() => {
  if (!reviewData.value || !reviewData.value.report_text) return ''
  const lines = reviewData.value.report_text.split('\n')
  let html = ''
  let inList = false
  let inTable = false
  let inTableHead = false

  lines.forEach(line => {
    // 表格处理
    if (line.trim().startsWith('|') && line.trim().endsWith('|')) {
      if (!inTable) { html += '<table>'; inTable = true }
      const isHeaderSep = /^\|[\s\-:|]+\|$/.test(line.trim())
      if (isHeaderSep) {
        inTableHead = false
        return
      }
      html += '<tr>'
      const cells = line.trim().split('|').filter(c => c.trim())
      cells.forEach(cell => {
        const tag = inTableHead ? 'th' : 'td'
        html += `<${tag}>${cell.trim()}</${tag}>`
      })
      html += '</tr>'
      if (inTableHead) inTableHead = false
      return
    } else if (inTable) {
      html += '</table>'
      inTable = false
      inTableHead = false
    }

    const trimmed = line.trim()
    if (!trimmed) {
      if (inList) { html += '</ul>'; inList = false }
      return
    }

    if (trimmed.startsWith('### ')) {
      if (inList) { html += '</ul>'; inList = false }
      html += `<h4>${trimmed.substring(4)}</h4>`
    } else if (trimmed.startsWith('## ')) {
      if (inList) { html += '</ul>'; inList = false }
      html += `<h3>${trimmed.substring(3)}</h3>`
    } else if (trimmed.startsWith('# ')) {
      if (inList) { html += '</ul>'; inList = false }
      html += `<h2>${trimmed.substring(2)}</h2>`
    } else if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      if (!inList) { html += '<ul>'; inList = true }
      let content = trimmed.substring(2)
      content = content.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      html += `<li>${content}</li>`
    } else if (trimmed.startsWith('---')) {
      if (inList) { html += '</ul>'; inList = false }
      html += '<hr>'
    } else {
      if (inList) { html += '</ul>'; inList = false }
      let content = trimmed
      content = content.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      html += `<p>${content}</p>`
    }
  })

  if (inList) html += '</ul>'
  if (inTable) html += '</table>'

  return html
})

// 切换展开/折叠
const toggleExpand = () => {
  expanded.value = !expanded.value
  if (expanded.value && !reviewData.value && !loading.value) {
    loadLatest()
  }
}

// 加载今日复盘
const loadLatest = async () => {
  loading.value = true
  try {
    // 加载日期列表和今日报告
    const [datesRes, reviewRes] = await Promise.all([
      marketAPI.getReviewDates(),
      marketAPI.getReview(todayStr)
    ])
    availableDates.value = datesRes.data.dates || []
    if (availableDates.value.length > 0) {
      latestDate.value = availableDates.value[0]
    }

    if (reviewRes.data && reviewRes.data.status === 'completed') {
      reviewData.value = reviewRes.data
      selectedDate.value = reviewRes.data.date || todayStr
    } else if (reviewRes.data && reviewRes.data.status === 'running') {
      reviewData.value = null
      generating.value = true
      selectedDate.value = todayStr
      currentGenStep.value = reviewRes.data.current_step || 1
      stepMessage.value = reviewRes.data.step_message || ''
      startPolling()
    } else {
      reviewData.value = null
      selectedDate.value = todayStr
    }
  } catch (e) {
    reviewData.value = null
    selectedDate.value = todayStr
  } finally {
    loading.value = false
  }
}

// 选择日期
const selectDate = (date) => {
  selectedDate.value = date
  showDateList.value = false
  loadReviewByDate(date)
}

// 删除指定日期的复盘报告
const deleteDate = async (date) => {
  if (!confirm(`确定要删除 ${date} 的复盘报告吗？此操作不可撤销。`)) return
  try {
    const res = await marketAPI.deleteReview(date)
    if (res.data.success) {
      // 从列表中移除
      availableDates.value = availableDates.value.filter(d => d !== date)
      // 如果删除的是当前选中的日期，清空显示
      if (selectedDate.value === date) {
        selectedDate.value = ''
        reviewData.value = null
      }
    } else {
      alert(res.data.error || '删除失败')
    }
  } catch (e) {
    alert('删除失败，请稍后重试')
  }
}

// 日期变更
const onDateChange = () => {
  showDateList.value = false
  if (selectedDate.value) {
    loadReviewByDate(selectedDate.value)
  }
}

// 按日期加载复盘
const loadReviewByDate = async (date) => {
  stopPolling()
  generating.value = false
  loading.value = true
  try {
    const res = await marketAPI.getReview(date)
    if (res.data && res.data.status === 'completed') {
      reviewData.value = res.data
    } else if (res.data && res.data.status === 'running') {
      reviewData.value = null
      generating.value = true
      currentGenStep.value = res.data.current_step || 1
      stepMessage.value = res.data.step_message || ''
      startPolling()
    } else if (res.data && res.data.status === 'error') {
      reviewData.value = res.data
    } else {
      reviewData.value = null
    }
  } catch (e) {
    reviewData.value = null
  } finally {
    loading.value = false
  }
}

// 开始生成（今天）
const startGenerate = async () => {
  try {
    const res = await marketAPI.generateReview(todayStr, true)
    if (res.data.status === 'exists') {
      // 已存在，直接加载
      await loadLatest()
    } else if (res.data.status === 'started' || res.data.status === 'running') {
      generating.value = true
      reviewData.value = null
      currentGenStep.value = res.data.current_step || 1
      stepMessage.value = res.data.step_message || res.data.message || '正在初始化...'
      startPolling()
    } else if (res.data.error) {
      alert(res.data.error)
    }
  } catch (e) {
    const msg = e.response?.data?.error || '请求失败，请检查后端服务'
    alert(msg)
  }
}

// 轮询生成状态
const startPolling = () => {
  stopPolling()
  pollCount = 0
  pollTimer = setInterval(async () => {
    pollCount++
    try {
      const res = await marketAPI.getReviewStatus(todayStr)
      if (res.data.status === 'completed') {
        stopPolling()
        generating.value = false
        reviewData.value = res.data
        return
      }
      if (res.data.status === 'error') {
        stopPolling()
        generating.value = false
        reviewData.value = res.data
        return
      }
      if (res.data.status === 'running') {
        currentGenStep.value = res.data.current_step || currentGenStep.value
        stepMessage.value = res.data.step_message || stepMessage.value
      }
      if (pollCount >= MAX_POLL) {
        stopPolling()
        generating.value = false
        alert('生成超时，请稍后刷新页面查看')
      }
    } catch (e) {
      if (pollCount >= MAX_POLL) {
        stopPolling()
        generating.value = false
      }
    }
  }, 3000)
}

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  pollCount = 0
}

onMounted(() => {
  // 组件挂载时不发起任何请求，避免异步更新导致渲染异常
  // 数据在用户点击展开时通过 toggleExpand → loadLatest 加载
})

onUnmounted(() => {
  stopPolling()
})
</script>

<style scoped>
.market-review-wrapper {
  margin: 0;
  border-radius: 12px;
  background: white;
  box-shadow: 0 2px 8px rgba(0,0,0,0.05);
  overflow: hidden;
  min-height: 52px;
  flex-shrink: 0;
  padding: 0;
}

/* ======== 折叠栏 ======== */
.review-toggle-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 20px;
  background: linear-gradient(135deg, #1677ff 0%, #0958d9 100%);
  cursor: pointer;
  user-select: none;
  transition: all 0.3s;
  border-radius: 12px;
}

.review-toggle-bar:hover {
  background: linear-gradient(135deg, #0958d9 0%, #0050b3 100%);
  box-shadow: 0 4px 12px rgba(22, 119, 255, 0.3);
}

.toggle-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.toggle-icon {
  font-size: 1.3em;
}

.toggle-title {
  color: #fff;
  font-size: 1.15em;
  font-weight: 600;
  letter-spacing: 0.5px;
}

.toggle-hint {
  color: rgba(255,255,255,0.75);
  font-size: 0.85em;
  background: rgba(255,255,255,0.2);
  padding: 2px 10px;
  border-radius: 10px;
}

.toggle-date-badge {
  color: rgba(255,255,255,0.65);
  font-size: 0.8em;
  background: rgba(0,0,0,0.15);
  padding: 2px 8px;
  border-radius: 6px;
  font-family: monospace;
}

.toggle-generating {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #ffa940;
  font-size: 0.85em;
}

.mini-spinner {
  width: 12px;
  height: 12px;
  border: 2px solid rgba(255,169,64,0.3);
  border-top-color: #ffa940;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.toggle-right {
  color: rgba(255,255,255,0.7);
}

.expand-arrow {
  display: inline-block;
  transition: transform 0.3s;
  font-size: 0.8em;
}

.expand-arrow.expanded {
  transform: rotate(90deg);
}

/* ======== 内容区 ======== */
.review-content {
  padding: 16px 20px;
}

/* ======== 控制栏 ======== */
.review-controls {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid #f0f0f0;
}

.controls-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.date-label {
  font-size: 1.1em;
}

.date-input {
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 0.9em;
  color: #333;
  outline: none;
  transition: border-color 0.2s;
}

.date-input:focus {
  border-color: #1677ff;
}

.quick-dates-btn {
  padding: 8px 14px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  background: #fafafa;
  color: #555;
  font-size: 0.85em;
  cursor: pointer;
  transition: all 0.2s;
}

.quick-dates-btn:hover {
  border-color: #1677ff;
  color: #1677ff;
  background: #f0f5ff;
}

.review-status {
  font-size: 0.8em;
  color: #999;
}

.readonly-hint {
  font-size: 0.85em;
  color: #999;
  background: #f5f5f5;
  padding: 8px 14px;
  border-radius: 8px;
}

.generate-btn {
  padding: 10px 24px;
  border: none;
  border-radius: 8px;
  background: linear-gradient(135deg, #1677ff, #0958d9);
  color: #fff;
  font-size: 0.95em;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  gap: 8px;
}

.generate-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(22,119,255,0.35);
}

.generate-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.reanalyze-btn {
  padding: 10px 24px;
  border: 1px solid #d6e4ff;
  border-radius: 8px;
  background: #f0f5ff;
  color: #1677ff;
  font-size: 0.95em;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.reanalyze-btn:hover:not(:disabled) {
  background: #d6e4ff;
  border-color: #1677ff;
}

.reanalyze-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.btn-spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

/* ======== 日期列表 ======== */
.date-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.date-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px 6px 14px;
  border-radius: 6px;
  background: #f5f5f5;
  color: #555;
  font-size: 0.85em;
  transition: all 0.2s;
}

.date-chip-text {
  cursor: pointer;
}

.date-chip:hover {
  background: #e6f0ff;
  color: #1677ff;
}

.date-chip.active {
  background: #1677ff;
  color: #fff;
}

.date-chip.active .date-chip-del:hover {
  background: rgba(255, 255, 255, 0.3);
}

.date-chip-del {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  color: #aaa;
  line-height: 1;
  transition: all 0.15s;
  flex-shrink: 0;
}

.date-chip-del:hover {
  background: rgba(0, 0, 0, 0.08);
  color: #ff4d4f;
}

/* ======== 加载/生成状态 ======== */
.loading-area,
.empty-area {
  text-align: center;
  padding: 40px 20px;
  color: #999;
}

.empty-icon {
  font-size: 2.5em;
  margin-bottom: 12px;
}

.empty-hint {
  font-size: 0.85em;
  color: #aaa;
  margin-top: 8px;
}

.generating-area {
  padding: 24px;
}

.gen-progress {
  max-width: 600px;
  margin: 0 auto;
}

.gen-header {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-size: 1.05em;
  font-weight: 500;
  color: #333;
  margin-bottom: 20px;
}

.pulse-dot {
  width: 10px;
  height: 10px;
  background: #1677ff;
  border-radius: 50%;
  animation: pulse 1.5s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); opacity: 1; }
  50% { transform: scale(1.3); opacity: 0.6; }
}

.gen-steps {
  display: flex;
  justify-content: space-between;
  margin-bottom: 20px;
}

.gen-step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  flex: 1;
}

.gen-step-dot {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8em;
  font-weight: 600;
  background: #f0f0f0;
  color: #999;
  transition: all 0.3s;
}

.gen-step.active .gen-step-dot {
  background: linear-gradient(135deg, #1677ff, #0958d9);
  color: #fff;
  box-shadow: 0 2px 8px rgba(22,119,255,0.3);
}

.gen-step.done .gen-step-dot {
  background: #52c41a;
  color: #fff;
}

.gen-spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.gen-step-label {
  font-size: 0.75em;
  color: #999;
}

.gen-step.active .gen-step-label {
  color: #1677ff;
}

.gen-step.done .gen-step-label {
  color: #52c41a;
}

.gen-msg {
  text-align: center;
  padding: 12px;
  background: #fafafa;
  border-radius: 8px;
  color: #1677ff;
  font-size: 0.9em;
}

/* ======== 报告区 ======== */
.index-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.index-card {
  padding: 14px;
  border-radius: 10px;
  text-align: center;
  border: 1px solid #f0f0f0;
  background: #fafafa;
}

.index-card.up {
  border-left: 3px solid #cf1322;
}

.index-card.down {
  border-left: 3px solid #389e0d;
}

.ic-name {
  font-size: 0.85em;
  color: #888;
  margin-bottom: 4px;
}

.ic-price {
  font-size: 1.2em;
  font-weight: 700;
  color: #333;
}

.ic-change {
  display: flex;
  gap: 8px;
  justify-content: center;
  margin-top: 4px;
  font-size: 0.85em;
}

.index-card.up .ic-change {
  color: #cf1322;
}

.index-card.down .ic-change {
  color: #389e0d;
}

/* 涨跌统计条 */
.stats-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  padding: 12px 16px;
  background: #f8f9fa;
  border-radius: 10px;
  margin-bottom: 20px;
  font-size: 0.85em;
}

.stat-item {
  color: #555;
  white-space: nowrap;
}

.stat-item.up {
  color: #cf1322;
}

.stat-item.down {
  color: #389e0d;
}

/* 指数卡片折叠按钮 */
.index-toggle-btn {
  margin-left: auto;
  padding: 2px 10px;
  background: transparent;
  border: 1px solid #d9d9d9;
  border-radius: 12px;
  font-size: 0.8em;
  color: #888;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.index-toggle-btn:hover {
  border-color: #1677ff;
  color: #1677ff;
  background: #e6f4ff;
}

/* Markdown 报告 */
.report-body {
  padding: 8px 0;
}

.markdown-content :deep(h2) {
  font-size: 1.15em;
  color: #1a1a2e;
  margin: 20px 0 10px;
  padding-bottom: 8px;
  border-bottom: 1px solid #f0f0f0;
}

.markdown-content :deep(h3) {
  font-size: 1.05em;
  color: #333;
  margin: 16px 0 8px;
}

.markdown-content :deep(h4) {
  font-size: 1em;
  color: #444;
  margin: 12px 0 6px;
}

.markdown-content :deep(p) {
  color: #555;
  line-height: 1.8;
  margin: 8px 0;
}

.markdown-content :deep(ul) {
  padding-left: 20px;
  margin: 8px 0;
}

.markdown-content :deep(li) {
  color: #555;
  line-height: 1.7;
  margin-bottom: 4px;
}

.markdown-content :deep(strong) {
  color: #333;
}

.markdown-content :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
  font-size: 0.9em;
}

.markdown-content :deep(th) {
  background: #f5f5f5;
  padding: 8px 12px;
  text-align: center;
  border: 1px solid #e8e8e8;
  font-weight: 600;
}

.markdown-content :deep(td) {
  padding: 8px 12px;
  text-align: center;
  border: 1px solid #e8e8e8;
  color: #555;
}

.markdown-content :deep(hr) {
  border: none;
  border-top: 1px solid #eee;
  margin: 16px 0;
}

.report-footer {
  text-align: right;
  color: #aaa;
  font-size: 0.8em;
  margin-top: 20px;
  padding-top: 12px;
  border-top: 1px solid #f0f0f0;
}

/* ======== 错误区 ======== */
.error-area {
  text-align: center;
  padding: 30px 20px;
}

.error-msg {
  color: #cf1322;
  margin-bottom: 16px;
  font-size: 0.95em;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.error-icon {
  font-size: 1.3em;
}

.retry-btn {
  padding: 8px 20px;
  border: 1px solid #ffccc7;
  border-radius: 8px;
  background: #fff5f5;
  color: #cf1322;
  cursor: pointer;
  font-size: 0.9em;
  transition: all 0.2s;
}

.retry-btn:hover {
  background: #ffccc7;
}

/* ======== 响应式 ======== */
@media (max-width: 768px) {
  .review-controls {
    flex-direction: column;
    align-items: flex-start;
  }

  .index-cards {
    grid-template-columns: repeat(2, 1fr);
  }

  .gen-steps {
    flex-wrap: wrap;
    gap: 12px;
  }
}
</style>

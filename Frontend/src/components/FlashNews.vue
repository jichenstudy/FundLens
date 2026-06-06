<!-- 7x24 快讯组件 -->
<template>
  <div class="flash-news-container">
    <div class="section-header">
      <h3>📰 7×24 快讯</h3>
      <button class="refresh-btn" @click="fetchNews" :disabled="loading">
        <span :class="{ 'spinning': loading }">🔄</span>
      </button>
    </div>
    
    <div v-if="loading && !newsList.length" class="loading-state">
      <span class="loading-spinner"></span>
      <span>加载中...</span>
    </div>
    
    <div v-else-if="error" class="error-state">
      <span>{{ error }}</span>
      <button @click="fetchNews">重试</button>
    </div>
    
    <div v-else class="news-list">
      <div 
        v-for="(news, index) in newsList" 
        :key="index" 
        class="news-item"
        :class="{ 
          'positive': news.evaluate === '利好',
          'negative': news.evaluate === '利空',
          'clickable': !!news.third_url
        }"
        @click="openNews(news)"
        @mouseenter="showTooltip($event, index)"
        @mouseleave="hideTooltip"
      >
        <div class="news-header">
          <span class="news-time">{{ formatTime(news.publish_time) }}</span>
          <span 
            v-if="news.evaluate" 
            class="news-tag"
            :class="news.evaluate === '利好' ? 'tag-positive' : 'tag-negative'"
          >
            {{ news.evaluate }}
          </span>
        </div>
        <div class="news-content">
          {{ news.title }}
          <span v-if="news.third_url" class="news-link-icon">🔗</span>
        </div>
        <div v-if="news.related_stocks && news.related_stocks.length" class="related-stocks">
          <span 
            v-for="stock in news.related_stocks.slice(0, 5)" 
            :key="stock.code"
            class="stock-tag"
            :class="{ 
              'stock-up': stock.ratio && !stock.ratio.startsWith('-'),
              'stock-down': stock.ratio && stock.ratio.startsWith('-')
            }"
          >
            {{ stock.name }} {{ stock.ratio }}
          </span>
        </div>
      </div>
    </div>
    
    <!-- 悬浮正文 tooltip（fixed 定位，不受滚动裁切） -->
    <Teleport to="body">
      <div 
        v-if="tooltip.visible && tooltip.text" 
        class="news-tooltip"
        :style="{ left: tooltip.x + 'px', top: tooltip.y + 'px' }"
        @mouseenter="tooltipKeepAlive"
        @mouseleave="hideTooltip"
      >
        {{ tooltip.text }}
      </div>
    </Teleport>
    
    <div v-if="updateTime" class="update-time">
      更新于 {{ updateTime }}
    </div>
  </div>
</template>

<script>
import { ref, onMounted, onUnmounted, reactive } from 'vue'
import { marketAPI } from '../services/api'

export default {
  name: 'FlashNews',
  props: {
    count: {
      type: Number,
      default: 15
    },
    autoRefresh: {
      type: Boolean,
      default: true
    },
    refreshInterval: {
      type: Number,
      default: 60000 // 默认1分钟刷新
    }
  },
  setup(props) {
    const newsList = ref([])
    const loading = ref(false)
    const error = ref(null)
    const updateTime = ref('')
    let refreshTimer = null
    let hideTimer = null
    
    // Tooltip 状态
    const tooltip = reactive({
      visible: false,
      text: '',
      x: 0,
      y: 0
    })
    
    const fetchNews = async () => {
      loading.value = true
      error.value = null
      
      try {
        const response = await marketAPI.getFlashNews(props.count)
        if (response.data.success) {
          newsList.value = response.data.data
          updateTime.value = response.data.update_time
        } else {
          error.value = response.data.error || '获取快讯失败'
        }
      } catch (e) {
        error.value = '网络错误，请稍后重试'
        console.error('获取快讯失败:', e)
      } finally {
        loading.value = false
      }
    }
    
    const formatTime = (timeStr) => {
      if (!timeStr) return ''
      // 只显示时分秒
      const parts = timeStr.split(' ')
      return parts.length > 1 ? parts[1] : timeStr
    }
    
    const openNews = (news) => {
      if (news.third_url) {
        window.open(news.third_url, '_blank')
      }
    }
    
    const showTooltip = (event, index) => {
      const news = newsList.value[index]
      if (!news || !news.content_text) return
      clearTimeout(hideTimer)
      const rect = event.currentTarget.getBoundingClientRect()
      const containerWidth = event.currentTarget.parentElement.clientWidth
      // tooltip 比快讯宽 40px，居中偏移
      const tooltipWidth = Math.min(containerWidth + 40, 600)
      tooltip.x = rect.left - (tooltipWidth - rect.width) / 2
      tooltip.y = rect.bottom + 4
      tooltip.text = news.content_text
      // 延迟显示，避免快速划过时闪烁
      hideTimer = setTimeout(() => { tooltip.visible = true }, 200)
    }
    
    const hideTooltip = () => {
      clearTimeout(hideTimer)
      tooltip.visible = false
      tooltip.text = ''
    }
    
    const tooltipKeepAlive = () => {
      clearTimeout(hideTimer)
      tooltip.visible = true
    }
    
    onMounted(() => {
      fetchNews()
      if (props.autoRefresh) {
        refreshTimer = setInterval(fetchNews, props.refreshInterval)
      }
    })
    
    onUnmounted(() => {
      if (refreshTimer) {
        clearInterval(refreshTimer)
      }
    })
    
    return {
      newsList,
      loading,
      error,
      updateTime,
      fetchNews,
      formatTime,
      openNews,
      tooltip,
      showTooltip,
      hideTooltip,
      tooltipKeepAlive
    }
  }
}
</script>

<style scoped>
.flash-news-container {
  background: var(--card-bg, #fff);
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-color, #eee);
}

.section-header h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary, #333);
}

.refresh-btn {
  background: transparent;
  border: none;
  cursor: pointer;
  font-size: 16px;
  padding: 4px 8px;
  border-radius: 4px;
  transition: background 0.2s;
}

.refresh-btn:hover {
  background: var(--hover-bg, #f5f5f5);
}

.refresh-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.spinning {
  display: inline-block;
}

.news-list {
  max-height: 400px;
  overflow-y: auto;
}

.news-item {
  padding: 12px;
  border-radius: 8px;
  margin-bottom: 8px;
  background: var(--item-bg, #f9f9f9);
  transition: all 0.2s;
  border-left: 3px solid transparent;
  position: relative;
}

.news-item:hover {
  background: var(--item-hover-bg, #f0f0f0);
}

.news-item.clickable {
  cursor: pointer;
}

.news-item.clickable:hover {
  background: var(--item-hover-bg, #e8f4fd);
}

.news-item.positive {
  border-left-color: #e74c3c;
  background: rgba(231, 76, 60, 0.05);
}

.news-item.negative {
  border-left-color: #27ae60;
  background: rgba(39, 174, 96, 0.05);
}

.news-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.news-time {
  font-size: 12px;
  color: var(--text-secondary, #999);
}

.news-tag {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 500;
}

.tag-positive {
  background: rgba(231, 76, 60, 0.15);
  color: #e74c3c;
}

.tag-negative {
  background: rgba(39, 174, 96, 0.15);
  color: #27ae60;
}

.news-content {
  font-size: 14px;
  color: var(--text-primary, #333);
  line-height: 1.5;
}

.news-link-icon {
  font-size: 12px;
  margin-left: 4px;
  opacity: 0.5;
  vertical-align: middle;
}

.news-tooltip {
  position: fixed;
  z-index: 10000;
  padding: 14px 18px;
  background: #fefefe;
  border: 1px solid #d0d0d0;
  border-left: 4px solid #3b82f6;
  border-radius: 8px;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.18), 0 0 0 1px rgba(0,0,0,0.04);
  font-size: 13px;
  line-height: 1.8;
  color: #333;
  pointer-events: auto;
  white-space: pre-wrap;
  max-width: 580px;
  min-width: 300px;
  max-height: 320px;
  overflow-y: auto;
}

.related-stocks {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.stock-tag {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--tag-bg, #e8e8e8);
  color: var(--text-secondary, #666);
}

.stock-tag.stock-up {
  background: rgba(231, 76, 60, 0.1);
  color: #e74c3c;
}

.stock-tag.stock-down {
  background: rgba(39, 174, 96, 0.1);
  color: #27ae60;
}

.loading-state,
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  color: var(--text-secondary, #999);
}

.loading-spinner {
  width: 24px;
  height: 24px;
  border: 2px solid var(--border-color, #eee);
  border-top-color: var(--primary-color, #81D8CF);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin-bottom: 8px;
}

.error-state button {
  margin-top: 12px;
  padding: 6px 16px;
  background: var(--primary-color, #81D8CF);
  color: #fff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}

.update-time {
  margin-top: 12px;
  text-align: right;
  font-size: 11px;
  color: var(--text-tertiary, #bbb);
}
</style>

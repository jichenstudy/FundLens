<template>
  <div class="realtime-container">
    <div class="top-row">
      <div class="search-box">
        <input
          v-model="searchTerm"
          @input="handleSearchInput"
          @focus="showDropdown = true"
          @keyup.enter="performSearch"
          placeholder="输入基金代码或名称搜索"
          class="search-input"
        />
        <div v-if="showDropdown && searchResults.length > 0" class="search-dropdown-overlay" ref="dropdownRef">
          <div
            v-for="fund in searchResults"
            :key="fund.CODE"
            class="dropdown-item"
            :class="{ selected: isSelected(fund.CODE) }"
            @click="toggleSelectFund(fund)"
          >
            <span class="fund-code">{{ fund.CODE }}</span>
            <span class="fund-name">{{ fund.NAME }}</span>
          </div>
        </div>
      </div>
      <button class="btn btn-primary" @click="batchAddFunds" :disabled="selectedFunds.length === 0">
        添加基金
      </button>
      <div class="sort-box">
        <select v-model="sortBy" class="select-sort">
          <option value="changeDesc">收益率从高到低</option>
          <option value="todayProfitDesc">今日盈亏从高到低</option>
          <option value="todayProfitAsc">今日盈亏从低到高</option>
          <option value="totalProfitDesc">持有收益从高到低</option>
        </select>
      </div>
      <button class="btn btn-blue" @click="exportData">导出数据</button>
      <label class="btn btn-green" for="import-file">导入数据</label>
      <input id="import-file" class="hidden-file" type="file" accept="application/json" @change="importData" />
    </div>

    <!-- Tags Row -->
    <div class="selected-tags-row" v-if="selectedFunds.length > 0">
      <span v-for="fund in selectedFunds" :key="fund.CODE" class="selected-tag" @click="toggleSelectFund(fund)">
        {{ fund.NAME }} <span class="tag-close">x</span>
      </span>
    </div>

    <!-- Overview Box -->
    <div class="overview-box">
      <div class="overview-head">
        <div class="title-with-icon">📊 投资总览</div>
        <div class="meta-info">实时数据来自互联网，仅供参考。数据更新时间: {{ nowTime }}</div>
      </div>
      <div class="overview-body" v-if="hasHoldings">
        <div class="overview-grid">
          <div class="overview-cell purple" :class="{ active: pieMode === 'market' }" @click="setPieMode('market')">
            <div class="cell-label">总市值</div>
            <div class="cell-val">¥{{ totalAsset.toFixed(2) }}</div>
          </div>
          <div class="overview-cell" :class="{ active: pieMode === 'cost' }" @click="setPieMode('cost')">
            <div class="cell-label">总成本</div>
            <div class="cell-val">¥{{ totalCost.toFixed(2) }}</div>
          </div>
          <div class="overview-cell" :class="{ active: pieMode === 'profit' }" @click="setPieMode('profit')">
            <div class="cell-label">总收益</div>
            <div class="cell-val" :class="profitTotalClass">{{ totalProfitTotal >= 0 ? '+' : '' }}¥{{ totalProfitTotal.toFixed(2) }}</div>
          </div>
          <div class="overview-cell" :class="{ active: pieMode === 'returnRate' }" @click="setPieMode('returnRate')">
            <div class="cell-label">收益率</div>
            <div class="cell-val" :class="profitTotalClass">{{ totalReturnRate >= 0 ? '+' : '' }}{{ totalReturnRate.toFixed(2) }}%</div>
          </div>
          <div class="overview-cell" :class="{ active: pieMode === 'todayProfit' }" @click="setPieMode('todayProfit')">
            <div class="cell-label">今日盈亏</div>
            <div class="cell-val" :class="profitTodayClass">{{ totalProfitToday >= 0 ? '+' : '' }}¥{{ totalProfitToday.toFixed(2) }}</div>
          </div>
          <div class="overview-cell" :class="{ active: pieMode === 'todayReturn' }" @click="setPieMode('todayReturn')">
            <div class="cell-label">今日收益</div>
            <div class="cell-val" :class="profitTodayClass">{{ todayReturnRate >= 0 ? '+' : '' }}{{ todayReturnRate.toFixed(2) }}%</div>
          </div>
        </div>
        <div class="overview-pie">
          <div class="pie-title">{{ pieLabel }}</div>
          <div ref="pieChartEl" class="pie-chart-el"></div>
        </div>
      </div>
      <div v-else class="overview-grid empty-hint">
          <div class="empty-guide">
            <div class="empty-guide-icon">💼</div>
            <div class="empty-guide-title">暂未设置持仓</div>
            <div class="empty-guide-steps">
              <div class="guide-step"><span class="step-num">①</span> 在搜索框中输入基金代码或名称</div>
              <div class="guide-step"><span class="step-num">②</span> 点击「添加基金」将基金加入监控列表</div>
              <div class="guide-step"><span class="step-num">③</span> 在基金卡片上点击「录入持仓」设置持有金额和买入日期</div>
              <div class="guide-step"><span class="step-num">④</span> 系统将自动根据历史净值计算份额并实时估值</div>
            </div>
          </div>
        </div>
    </div>

    <!-- Tabs -->
    <div class="content-tabs">
      <div class="ctab" :class="{active: activeTab==='holding'}" @click="activeTab='holding'">
        👜 持仓 <span class="badge" v-if="Object.keys(holdings).length">{{ Object.keys(holdings).length }}</span>
      </div>
      <div class="ctab" :class="{active: activeTab==='watch'}" @click="activeTab='watch'">
        👁️ 自选 <span class="badge watch" v-if="funds.length">{{ funds.length }}</span>
      </div>
      <div class="ctab" :class="{active: activeTab==='rebalance'}" @click="activeTab='rebalance'">⚖️ 再平衡管理</div>
      <div class="ctab" :class="{active: activeTab==='dividend'}" @click="activeTab='dividend'">📉 红利低波</div>
    </div>

    <!-- Card Grid -->
    <div class="fund-grid" v-if="displayFunds.length > 0">
      <div v-for="fund in displayFunds" :key="fund.code" class="fund-item-card">
        <div class="card-head">
          <div class="c-title">{{ fund.name }}</div>
          <button class="btn-del" @click.stop="removeFund(fund.code)">删除</button>
        </div>
        <div class="c-tags">
          <span>{{ fund.code }}</span>
          <span class="tag red" v-if="holdings[fund.code]">持仓</span>
          <span class="tag pink">场外</span>
        </div>
        <div class="c-mid-tabs">
          <div
            class="c-tab"
            :class="{ active: true }"
          >
            📈 实时数据
          </div>
          <div
            class="c-tab"
            @click.stop="openFundDetail(fund)"
            title="打开基金详情页"
          >
            📊 基金详情
          </div>
        </div>

        <div class="c-hero">
          <div class="hero-chip" :class="getChangeClass(fund.gszzl)">{{ formatChange(fund.gszzl) }}</div>
          <div class="hero-chip" :class="getHoldingProfitTodayClass(fund)" v-if="holdings[fund.code]">
            {{ getHoldingProfitToday(fund) >= 0 ? '+' : '' }}¥{{ getHoldingProfitToday(fund).toFixed(2) }}
          </div>
        </div>

        <div class="c-holdings-area">
          <div class="c-h-head">
            <span class="c-h-title">👜 持仓信息 <span class="c-h-pen">📄 1笔</span></span>
            <div class="c-h-actions">
              <button class="btn-sm b-buy" @click.stop="openTradeModal(fund, 'buy')">买入</button>
              <button class="btn-sm b-sell" @click.stop="openTradeModal(fund, 'sell')">卖出</button>
            </div>
          </div>
          <div class="c-h-grid" v-if="holdings[fund.code]">
            <div class="grid-box">
              <div class="g-label">持有份额</div>
              <div class="g-val">{{ holdings[fund.code].share.toFixed(2) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">平均成本</div>
              <div class="g-val">{{ holdings[fund.code].cost.toFixed(4) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">当前市值</div>
              <div class="g-val">¥{{ getHoldingEstimatedAmount(fund).toFixed(2) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">持仓成本</div>
              <div class="g-val">¥{{ getCostAmount(fund).toFixed(2) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">收益金额</div>
              <div class="g-val" :class="getHoldingProfitTotalClass(fund)">
                {{ getHoldingProfitTotal(fund) >= 0 ? '+' : '' }}¥{{ getHoldingProfitTotal(fund).toFixed(2) }}
              </div>
            </div>
            <div class="grid-box">
              <div class="g-label">收益率</div>
              <div class="g-val" :class="getHoldingProfitTotalClass(fund)">
                {{ getCostAmount(fund) > 0 ? ((getHoldingProfitTotal(fund) / getCostAmount(fund)) * 100 >= 0 ? '+' : '') + ((getHoldingProfitTotal(fund) / getCostAmount(fund)) * 100).toFixed(2) + '%' : '0.00%' }}
              </div>
            </div>
          </div>
          <div class="c-h-grid empty" v-else>
            <button class="btn-sm b-buy" @click.stop="openHoldingModal(fund)">录入持仓</button>
          </div>
        </div>

        <div class="c-bottom-nav">
          <div class="bn-col">
            <div class="bn-label">单位净值</div>
            <div class="bn-val">{{ fund.dwjz || '-' }}</div>
          </div>
          <div class="bn-col">
            <div class="bn-label">估算值</div>
            <div class="bn-val" :class="getChangeClass(fund.gszzl)">{{ formatGsz(fund) }}</div>
          </div>
        </div>

        <div class="c-chart">
          <svg v-if="getFundMiniChart3m(fund).points.length > 1" viewBox="0 0 110 46" preserveAspectRatio="none" class="c-svg">
            <line class="c-axis" x1="20" y1="28" x2="106" y2="28"></line>
            <line class="c-axis" x1="20" y1="4" x2="20" y2="28"></line>
            <line
              v-for="tick in getFundMiniChart3m(fund).yTicks"
              :key="`grid-${fund.code}-${tick.y}`"
              class="c-grid"
              x1="20"
              :y1="tick.y"
              x2="106"
              :y2="tick.y"
            ></line>
            <path
              class="c-fill"
              :class="getFundMiniChart3m(fund).trendUp ? 'up' : 'down'"
              :d="getSparklineFill(getFundMiniChart3m(fund).points, 28)"
            ></path>
            <path
              class="c-line"
              :class="getFundMiniChart3m(fund).trendUp ? 'up' : 'down'"
              :d="getSparklinePath(getFundMiniChart3m(fund).points)"
            ></path>
            <text
              v-for="tick in getFundMiniChart3m(fund).yTicks"
              :key="`y-${fund.code}-${tick.y}`"
              class="c-y-label"
              x="18"
              :y="tick.y + 1"
              text-anchor="end"
            >{{ tick.label }}</text>
            <text
              v-for="tick in getFundMiniChart3m(fund).xTicks"
              :key="`x-${fund.code}-${tick.x}`"
              class="c-x-label"
              :x="tick.x"
              y="35"
              text-anchor="middle"
            >{{ tick.label }}</text>
          </svg>
          <div v-else class="spark-empty">近3个月暂无走势数据</div>
        </div>

        <div class="c-time">
          更新时间: {{ fund.gztime || '-' }} | 净值日期: {{ fund.jzrq || '-' }}
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-if="displayFunds.length === 0" class="empty-state">
      <div class="empty-state-icon">{{ funds.length === 0 ? '📭' : '🔍' }}</div>
      <div class="empty-state-title">{{ emptyTitle }}</div>
      <div class="empty-state-hint">{{ emptyHint }}</div>
    </div>

<!-- Modals retained -->
    <div v-if="holdingModal.open" class="modal-overlay" @click.self="closeHoldingModal">
      <div class="modal-box">
        <div class="modal-tabs elegant-tabs">
          <button class="modal-tab" :class="{ active: modalTab === 'set' }" @click="modalTab = 'set'">设置持仓</button>
          <button class="modal-tab" :class="{ active: modalTab === 'trade' }" @click="modalTab = 'trade'">加减仓</button>
        </div>
        <div class="fund-modal-info">
          <span class="fund-name">{{ holdingModal.fund?.name }}</span>
          <span class="fund-code">#{{ holdingModal.fund?.code }}</span>
          <div class="fund-nav-info">
            <span>上一交易日净值：</span>
            <span class="nav-value">{{ holdingModal.fund?.dwjz || '-' }}</span>
            <span class="nav-date" v-if="holdingModal.fund?.jzrq">（{{ holdingModal.fund.jzrq }}）</span>
          </div>
        </div>

        <div v-if="modalTab === 'set'">
          <div class="form-group">
            <label>持有金额 (元)</label>
            <input v-model.number="holdingForm.amount" type="number" step="any" placeholder="请输入持有金额" class="modal-input" />
          </div>
          <div class="form-group">
            <label>买入日期</label>
            <input v-model="holdingForm.buyDate" type="date" class="modal-input" :max="todayDate" />
          </div>
          <div class="modal-actions">
            <button class="btn" @click="closeHoldingModal">取消</button>
            <button class="btn btn-green" @click="saveHolding" :disabled="!holdingForm.amount">保存</button>
          </div>
        </div>

        <div v-if="modalTab === 'trade'" class="elegant-trade-box">
          <div class="trade-toggle">
            <div
              class="trade-toggle-btn buy"
              :class="{ active: tradeForm.type === 'buy' }"
              @click="tradeForm.type = 'buy'"
            >
              加仓买入
            </div>
            <div
              class="trade-toggle-btn sell"
              :class="{ active: tradeForm.type === 'sell' }"
              @click="tradeForm.type = 'sell'"
            >
              减仓卖出
            </div>
          </div>

          <div class="form-group elegant-input-group">
            <label>交易净值</label>
            <div class="input-wrapper">
              <span class="prefix">¥</span>
              <input
                v-model.number="tradeForm.nav"
                type="number"
                step="any"
                placeholder="默认使用上一交易日净值"
                class="modal-input no-border"
              />
            </div>
          </div>

          <div class="form-group elegant-input-group">
            <label>{{ tradeForm.type === 'buy' ? '加仓金额' : '减仓金额' }}</label>
            <div class="input-wrapper">
              <span class="prefix">¥</span>
              <input
                v-model.number="tradeForm.amount"
                type="number"
                step="any"
                :placeholder="tradeForm.type === 'buy' ? '请输入加仓金额' : '请输入减仓金额'"
                class="modal-input no-border highlight"
              />
            </div>
            <div class="trade-inline-hint" v-if="tradeForm.amount && getTradeNav() > 0">
              <span>折算份额 {{ (tradeForm.amount / getTradeNav()).toFixed(2) }} 份</span>
              <span>交易后总份额 {{ getTradeResultShares().toFixed(2) }} 份</span>
              <span class="warning" v-if="getTradeResultShares() < 0">份额不足</span>
            </div>
          </div>

          <div class="modal-actions elegant-actions">
            <button class="elegant-btn-cancel" @click="closeHoldingModal">取消</button>
            <button
              class="elegant-btn-confirm"
              :class="tradeForm.type"
              @click="saveTrade"
              :disabled="!tradeForm.amount || tradeForm.amount <= 0 || getTradeResultShares() < 0"
            >
              确认{{ tradeForm.type === 'buy' ? '加仓' : '减仓' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
<script>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { fundAPI } from '../services/api'

export default {
  name: 'FundRealtime',
  emits: ['view-detail'],
  setup(props, { emit }) {
    // ==================== 状态 ====================
    const funds = ref([])
    const holdings = ref({})  // { code: { share, cost } }
    const collapsedCodes = ref(new Set())
    const refreshing = ref(false)
    const refreshMs = ref(30000)
    const searchTerm = ref('')
    const searchResults = ref([])
    const selectedFunds = ref([])
    const showDropdown = ref(false)
    const username = ref('guest')
    const nowTime = ref('--:--')
    const sortBy = ref('changeDesc')
    const activeTab = ref('holding')
    const dropdownRef = ref(null)
    const searchPanelRef = ref(null)
    const pieChartEl = ref(null)
    const searchTimeoutRef = ref(null)
    const refreshTimer = ref(null)
    const timeTimer = ref(null)
    const searchLoading = ref(false)
    const todayDate = ref(new Date().toISOString().slice(0, 10))
    let pieChart = null
    const pieMode = ref('todayProfit')  // 当前饼图维度：market | cost | profit | returnRate | todayProfit | todayReturn

    // 饼图标题映射
    const pieLabel = computed(() => {
      const map = {
        market: '总市值',
        cost: '总成本',
        profit: '总收益',
        returnRate: '收益率',
        todayProfit: '今日盈亏',
        todayReturn: '今日收益'
      }
      return map[pieMode.value] || '总览'
    })

    // 持仓弹窗
    const holdingModal = ref({ open: false, fund: null })
    const holdingForm = ref({ amount: '', buyDate: todayDate.value })
    const modalTab = ref('set')
    const tradeForm = ref({ type: 'buy', amount: '', nav: '' })

    // ==================== 计算属性 ====================
    const isTradingTime = computed(() => {
      const now = new Date()
      const day = now.getDay()
      if (day === 0 || day === 6) return false
      const h = now.getHours()
      const m = now.getMinutes()
      const minutes = h * 60 + m
      // 9:30 - 11:30, 13:00 - 15:00
      return (minutes >= 570 && minutes <= 690) || (minutes >= 780 && minutes <= 900)
    })

    const metricBySort = (fund, key) => {
      if (key === 'todayProfitDesc' || key === 'todayProfitAsc') return getHoldingProfitToday(fund)
      if (key === 'totalProfitDesc') return getHoldingProfitTotal(fund)
      return typeof fund.gszzl === 'number' ? fund.gszzl : parseFloat(fund.gszzl) || 0
    }

    const sortedFunds = computed(() => {
      const list = [...funds.value]
      list.sort((a, b) => {
        const aVal = metricBySort(a, sortBy.value)
        const bVal = metricBySort(b, sortBy.value)
        if (sortBy.value === 'todayProfitAsc') return aVal - bVal
        return bVal - aVal
      })
      return list
    })

    const displayFunds = computed(() => {
      if (activeTab.value === 'watch') return sortedFunds.value
      if (activeTab.value === 'holding') {
        return sortedFunds.value.filter(f => {
          const h = holdings.value[f.code]
          return !!(h && h.share > 0)
        })
      }
      if (activeTab.value === 'rebalance') {
        return sortedFunds.value.filter(f => {
          const h = holdings.value[f.code]
          if (!h || !h.share) return false
          const amount = getHoldingEstimatedAmount(f)
          if (!amount) return false
          const diffRatio = Math.abs(getHoldingProfitTotal(f) / amount)
          return diffRatio >= 0.08
        })
      }
      if (activeTab.value === 'dividend') {
        return sortedFunds.value.filter(f => /红利|低波|价值|股息|高股息/.test(f.name || ''))
      }
      return sortedFunds.value
    })

    const emptyTitle = computed(() => {
      if (activeTab.value === 'rebalance') return '暂无需要再平衡的基金'
      if (activeTab.value === 'dividend') return '暂无匹配“红利低波”主题的基金'
      return '暂无监控基金'
    })

    const emptyHint = computed(() => {
      if (activeTab.value === 'holding') return '请先添加基金并录入持仓金额'
      if (activeTab.value === 'rebalance') return '当前持仓波动处于合理范围'
      if (activeTab.value === 'dividend') return '请添加名称包含“红利 / 低波 / 股息”等关键词基金'
      return '在上方搜索框中添加基金开始监控'
    })

    const hasHoldings = computed(() => {
      return Object.keys(holdings.value).some(code =>
        funds.value.some(f => f.code === code)
      )
    })

    const totalAsset = computed(() => {
      let total = 0
      funds.value.forEach(fund => {
        const h = holdings.value[fund.code]
        if (h && h.share) {
          total += getHoldingEstimatedAmount(fund)
        }
      })
      return total
    })

    const totalProfitToday = computed(() => {
      let total = 0
      funds.value.forEach(fund => {
        const h = holdings.value[fund.code]
        if (h && h.share) {
          total += getHoldingProfitToday(fund)
        }
      })
      return total
    })

    const totalProfitTotal = computed(() => {
      let total = 0
      funds.value.forEach(fund => {
        total += getHoldingProfitTotal(fund)
      })
      return total
    })

    const totalCost = computed(() => {
      let total = 0
      funds.value.forEach(fund => {
        total += getCostAmount(fund)
      })
      return total
    })

    // 按昨日净值计算的持仓市值（用于今日收益率分母）
    const totalYesterdayValue = computed(() => {
      let total = 0
      funds.value.forEach(fund => {
        total += getHoldingAmount(fund)
      })
      return total
    })

    const totalReturnRate = computed(() => {
      if (!totalCost.value) return 0
      return (totalProfitTotal.value / totalCost.value) * 100
    })

    const todayReturnRate = computed(() => {
      if (!totalYesterdayValue.value) return 0
      return (totalProfitToday.value / totalYesterdayValue.value) * 100
    })

    const profitTodayClass = computed(() => totalProfitToday.value >= 0 ? 'up' : 'down')
    const profitTotalClass = computed(() => totalProfitTotal.value >= 0 ? 'up' : 'down')

    // ==================== 方法 ====================
    const getChangeClass = (val) => {
      const num = typeof val === 'number' ? val : parseFloat(val)
      if (isNaN(num)) return ''
      return num > 0 ? 'up' : num < 0 ? 'down' : ''
    }

    const formatGsz = (fund) => {
      const gsz = fund.gsz || fund.dwjz
      return gsz ? parseFloat(gsz).toFixed(4) : '-'
    }

    const formatChange = (val) => {
      const num = typeof val === 'number' ? val : parseFloat(val)
      if (isNaN(num)) return '-'
      return (num >= 0 ? '+' : '') + num.toFixed(2) + '%'
    }

    // 持有金额 = 上一交易日净值 × 份额（市值参考）
    const getHoldingAmount = (fund) => {
      const h = holdings.value[fund.code]
      if (!h || !h.share) return 0
      const nav = parseFloat(fund.dwjz) || 0
      return h.share * nav
    }

    // 买入成本 = 买入成本价 × 份额（真实投入）
    const getCostAmount = (fund) => {
      const h = holdings.value[fund.code]
      if (!h || !h.share || !h.cost) return 0
      return h.share * h.cost
    }

    // 估算金额 = 估算净值 × 份额
    const getHoldingEstimatedAmount = (fund) => {
      const h = holdings.value[fund.code]
      if (!h || !h.share) return 0
      const nav = parseFloat(fund.gsz) || parseFloat(fund.dwjz) || 0
      return h.share * nav
    }

    // 今日收益 = 份额 × (估算净值 - 上一交易日净值)
    const getHoldingProfitToday = (fund) => {
      const h = holdings.value[fund.code]
      if (!h || !h.share) return 0
      const gsz = parseFloat(fund.gsz) || parseFloat(fund.dwjz) || 0
      const dwjz = parseFloat(fund.dwjz) || 0
      return h.share * (gsz - dwjz)
    }

    const getHoldingProfitTotal = (fund) => {
      const h = holdings.value[fund.code]
      if (!h || !h.share || !h.cost) return 0
      const nav = parseFloat(fund.gsz) || parseFloat(fund.dwjz) || 0
      return (nav - h.cost) * h.share
    }

    const getHoldingProfitTodayClass = (fund) => getHoldingProfitToday(fund) >= 0 ? 'up' : 'down'
    const getHoldingProfitTotalClass = (fund) => getHoldingProfitTotal(fund) >= 0 ? 'up' : 'down'

    // 根据金额和净值计算份额
    const calculateShare = (amount, nav) => {
      const a = parseFloat(amount)
      const n = parseFloat(nav)
      if (isNaN(a) || isNaN(n) || n <= 0) return 0
      return a / n
    }

    const toggleCollapse = (code) => {
      const next = new Set(collapsedCodes.value)
      if (next.has(code)) {
        next.delete(code)
      } else {
        next.add(code)
      }
      collapsedCodes.value = next
      localStorage.setItem('realtime_collapsed', JSON.stringify([...next]))
    }

    const isSelected = (code) => selectedFunds.value.some(f => f.CODE === code)

    const toggleSelectFund = (fund) => {
      const exists = selectedFunds.value.find(f => f.CODE === fund.CODE)
      if (exists) {
        selectedFunds.value = selectedFunds.value.filter(f => f.CODE !== fund.CODE)
      } else {
        selectedFunds.value = [...selectedFunds.value, fund]
        // 选中后自动清空
        searchTerm.value = ''
        searchResults.value = []
        showDropdown.value = false
      }
    }

    const mapPortfolioHoldings = (portfolio = {}) => {
      const rawList = portfolio.stock_codes_new || portfolio.stock_codes || []
      if (!Array.isArray(rawList)) return []
      return rawList.slice(0, 10).map((item, idx) => {
        if (typeof item === 'string') {
          const code = item.includes('.') ? item.split('.').pop() : item
          return {
            code,
            name: `持仓股票${idx + 1}`,
            weight: '-',
            change: null
          }
        }
        return {
          code: item.code || item.original_code || `STK${idx + 1}`,
          name: item.name || `持仓股票${idx + 1}`,
          weight: item.ratio != null ? `${item.ratio}%` : '-',
          change: null
        }
      })
    }

    // 规范化基金代码为6位字符串（防御API返回数字/截断等情况）
    const normalizeFundCode = (code) => {
      const s = String(code || '').trim()
      return /^\d{6}$/.test(s) ? s : String(code || '')
    }

    const mapFundDetailToRealtime = (detail, fallbackCode) => {
      const realtime = detail?.realtime_estimate || {}
      const basic = detail?.basic_info || {}
      const changeNum = Number(realtime.estimate_change)
      const safeCode = normalizeFundCode(fallbackCode)
      return {
        code: safeCode,
        name: realtime.name || basic.fund_name || safeCode,
        dwjz: realtime.net_worth,
        gsz: realtime.estimate_value,
        gztime: realtime.estimate_time,
        jzrq: realtime.net_worth_date,
        gszzl: Number.isFinite(changeNum) ? changeNum : 0,
        holdings: mapPortfolioHoldings(detail?.portfolio),
        netWorthTrend: Array.isArray(detail?.net_worth_trend) ? detail.net_worth_trend : [],
        totalReturnTrend: Array.isArray(detail?.total_return_trend) ? detail.total_return_trend : []
      }
    }

    const parseTrendPoint = (item) => {
      if (!item || typeof item !== 'object') return null
      const navRaw = item.net_worth ?? item.y ?? item.value
      const nav = Number(navRaw)
      if (!Number.isFinite(nav) || nav <= 0) return null

      let dateText = ''
      if (typeof item.date === 'string' && item.date) {
        dateText = item.date.slice(0, 10)
      } else if (item.x) {
        const ts = Number(item.x)
        if (Number.isFinite(ts)) {
          const d = new Date(ts)
          dateText = d.toISOString().slice(0, 10)
        }
      }
      if (!dateText) return null
      return { date: dateText, nav }
    }

    const getFundTrendSeries = (fund) => {
      // 估值卡片中的净值换算与迷你走势图统一使用净值走势，避免收益曲线导致形态异常
      if (!Array.isArray(fund?.netWorthTrend)) return []
      return fund.netWorthTrend
        .map(parseTrendPoint)
        .filter(Boolean)
        .sort((a, b) => a.date.localeCompare(b.date))
    }

    const getFundNavByDate = (fund, dateStr) => {
      const trend = getFundTrendSeries(fund)
      if (!trend.length) return parseFloat(fund?.dwjz) || 0
      const target = String(dateStr || '').slice(0, 10)
      if (!target) return parseFloat(fund?.dwjz) || trend[trend.length - 1].nav || 0

      let matched = null
      for (const point of trend) {
        if (point.date <= target) {
          matched = point
        } else {
          break
        }
      }
      return matched?.nav || parseFloat(fund?.dwjz) || trend[trend.length - 1].nav || 0
    }

    const getFundSparklinePoints = (fund) => {
      const trend = getFundTrendSeries(fund)
      if (!trend.length) return []
      const recent = trend.slice(-24)
      const min = Math.min(...recent.map(p => p.nav))
      const max = Math.max(...recent.map(p => p.nav))
      const span = max - min || 1
      return recent.map((p, i) => ({
        x: (i / (recent.length - 1 || 1)) * 100,
        y: 26 - ((p.nav - min) / span) * 22
      }))
    }

    const getSparklinePath = (points) => {
      if (!points || points.length < 2) return ''
      return points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(' ')
    }

    const getSparklineFill = (points, baseY = 30) => {
      if (!points || points.length < 2) return ''
      const line = getSparklinePath(points)
      const firstX = points[0].x.toFixed(2)
      const lastX = points[points.length - 1].x.toFixed(2)
      return `${line} L${lastX},${baseY} L${firstX},${baseY} Z`
    }

    const openFundDetail = (fund) => {
      emit('view-detail', {
        code: fund.code,
        name: fund.name
      })
    }

    const getFundSparklinePoints3m = (fund) => {
      const trend = getFundTrendSeries(fund)
      if (!trend.length) return []

      const cutoff = new Date()
      cutoff.setMonth(cutoff.getMonth() - 3)
      const cutoffText = cutoff.toISOString().slice(0, 10)

      let series = trend.filter(p => p.date >= cutoffText)
      if (series.length < 2) {
        series = trend.slice(-24)
      }
      if (series.length < 2) return []

      const min = Math.min(...series.map(p => p.nav))
      const max = Math.max(...series.map(p => p.nav))
      const span = max - min || 1
      return series.map((p, i) => ({
        x: (i / (series.length - 1 || 1)) * 100,
        y: 26 - ((p.nav - min) / span) * 22
      }))
    }

    const getFundMiniChart3m = (fund) => {
      const trend = getFundTrendSeries(fund)
      if (!trend.length) {
        return { points: [], yTicks: [], xTicks: [], trendUp: false }
      }

      const cutoff = new Date()
      cutoff.setMonth(cutoff.getMonth() - 3)
      const cutoffText = cutoff.toISOString().slice(0, 10)
      let series = trend.filter(p => p.date >= cutoffText)
      if (series.length < 2) series = trend.slice(-24)
      if (series.length < 2) {
        return { points: [], yTicks: [], xTicks: [], trendUp: false }
      }

      const startNav = series[0].nav || 1
      const pctSeries = series.map(p => ({
        date: p.date,
        pct: ((p.nav - startNav) / startNav) * 100
      }))

      const rawMin = Math.min(...pctSeries.map(p => p.pct))
      const rawMax = Math.max(...pctSeries.map(p => p.pct))
      const pad = Math.max((rawMax - rawMin) * 0.12, 0.25)
      const min = rawMin - pad
      const max = rawMax + pad
      const span = max - min || 1

      const plotLeft = 20
      const plotRight = 106
      const plotTop = 4
      const plotBottom = 28
      const plotW = plotRight - plotLeft
      const plotH = plotBottom - plotTop

      const points = pctSeries.map((p, i) => ({
        x: plotLeft + (i / (pctSeries.length - 1 || 1)) * plotW,
        y: plotBottom - ((p.pct - min) / span) * plotH
      }))

      const yTickCount = 5
      const yTicks = Array.from({ length: yTickCount }, (_, i) => {
        const ratio = i / (yTickCount - 1)
        const y = plotBottom - ratio * plotH
        const val = min + ratio * span
        return {
          y,
          label: `${val.toFixed(2)}%`
        }
      })

      const xTickCount = 6
      const xTicks = Array.from({ length: xTickCount }, (_, i) => {
        const idx = Math.min(
          pctSeries.length - 1,
          Math.round((i / (xTickCount - 1 || 1)) * (pctSeries.length - 1))
        )
        return {
          x: points[idx].x,
          label: pctSeries[idx].date.slice(5)
        }
      })

      const trendUp = pctSeries[pctSeries.length - 1].pct >= pctSeries[0].pct
      return { points, yTicks, xTicks, trendUp }
    }

    const getTrendColorClass3m = (fund) => {
      const trend = getFundTrendSeries(fund)
      if (!trend.length) return 'down'

      const cutoff = new Date()
      cutoff.setMonth(cutoff.getMonth() - 3)
      const cutoffText = cutoff.toISOString().slice(0, 10)
      let series = trend.filter(p => p.date >= cutoffText)
      if (series.length < 2) series = trend.slice(-24)
      if (series.length < 2) return 'down'

      return series[series.length - 1].nav >= series[0].nav ? 'up' : 'down'
    }

    // 搜索基金
    const performSearch = async () => {
      const keyword = String(searchTerm.value || '').trim()
      if (!keyword) {
        searchResults.value = []
        return
      }
      try {
        searchLoading.value = true
        const res = await fundAPI.searchFunds(keyword)
        const list = res?.data?.data || []
        searchResults.value = list.map(item => ({
          CODE: normalizeFundCode(item.fund_code || item.CODE || item.code),
          NAME: String(item.fund_name || item.NAME || item.name || '')
        })).filter(item => item.CODE && item.NAME)
        showDropdown.value = true

        // 与顶部搜索一致：输入6位代码时，优先命中精确项并自动选择
        if (/^\d{6}$/.test(keyword)) {
          const exact = searchResults.value.find(item => String(item.CODE) === keyword)
          if (exact) {
            selectedFunds.value = [exact]
          }
        }
      } catch (e) {
        console.error('搜索失败', e)
        searchResults.value = []
      } finally {
        searchLoading.value = false
      }
    }

    const handleSearchInput = () => {
      if (searchTimeoutRef.value) clearTimeout(searchTimeoutRef.value)
      if (!String(searchTerm.value || '').trim()) {
        searchResults.value = []
        return
      }
      searchTimeoutRef.value = setTimeout(() => performSearch(), 150)
    }

    // 通过后端接口获取基金数据
    const fetchFundData = async (code) => {
      try {
        const cachedRes = await fundAPI.getFundCompareData(code)
        return mapFundDetailToRealtime(cachedRes?.data || {}, code)
      } catch (e) {
        const res = await fundAPI.getFundDetail(code)
        return mapFundDetailToRealtime(res?.data || {}, code)
      }
    }

    // 从自选添加
    const addFundToRealtime = async (fundInfo) => {
      const code = normalizeFundCode(fundInfo.fund_code || fundInfo.code || fundInfo.CODE)
      if (!code) return

      // 已存在检查
      if (funds.value.some(f => String(f.code) === code)) {
         return
      }

      refreshing.value = true
      try {
        const data = await fetchFundData(code)
        funds.value = [data, ...funds.value]
        localStorage.setItem('realtime_funds', JSON.stringify(funds.value))
      } catch(e) {
          console.error(e)
      } finally {
          refreshing.value = false
      }
    }

    // 批量添加基金
    const batchAddFunds = async () => {
      // 允许直接输入6位代码后点"添加基金"
      if (selectedFunds.value.length === 0 && /^\d{6}$/.test(String(searchTerm.value || '').trim())) {
        await performSearch()
      }
    
      if (selectedFunds.value.length === 0) return
      refreshing.value = true
    
      try {
        const newFunds = []
        for (const f of selectedFunds.value) {
          const safeCode = normalizeFundCode(f.CODE)
          if (funds.value.some(existing => String(existing.code) === safeCode)) continue
          try {
            const data = await fetchFundData(safeCode)
            newFunds.push(data)
          } catch (e) {
            console.error(`添加基金 ${safeCode} 失败`, e)
          }
        }

        if (newFunds.length > 0) {
          const updated = [...newFunds, ...funds.value]
          funds.value = updated
          localStorage.setItem('realtime_funds', JSON.stringify(updated))
        }

        selectedFunds.value = []
        searchTerm.value = ''
        searchResults.value = []
        showDropdown.value = false
        activeTab.value = 'watch'
      } catch (e) {
        console.error('批量添加失败', e)
      } finally {
        refreshing.value = false
      }
    }

    // 刷新所有基金
    const refreshAll = async () => {
      if (refreshing.value || funds.value.length === 0) return
      refreshing.value = true

      try {
        const snapshot = [...funds.value] // 快照避免迭代中数组被替换
        const updated = []
        for (const fund of snapshot) {
          // 防御：规范化代码为6位字符串，防止历史脏数据扩散
          const safeCode = normalizeFundCode(fund.code)
          try {
            const data = await fetchFundData(safeCode)
            updated.push(data)
          } catch (e) {
            console.error(`刷新基金 ${safeCode} 失败`, e)
            updated.push(fund) // 保留旧数据
          }
        }

        funds.value = updated
        localStorage.setItem('realtime_funds', JSON.stringify(updated))
      } catch (e) {
        console.error('刷新失败', e)
      } finally {
        refreshing.value = false
        updateNowTime()
      }
    }

    // 删除基金
    const removeFund = (code) => {
      const safeCode = normalizeFundCode(code)
      funds.value = funds.value.filter(f => String(f.code) !== safeCode)
      localStorage.setItem('realtime_funds', JSON.stringify(funds.value))
      // 同步清理该基金的持仓数据
      if (holdings.value[safeCode]) {
        const newHoldings = { ...holdings.value }
        delete newHoldings[safeCode]
        holdings.value = newHoldings
        localStorage.setItem('realtime_holdings', JSON.stringify(newHoldings))
      }
      if (activeTab.value !== 'watch' && displayFunds.value.length === 0) {
        activeTab.value = 'watch'
      }
    }

    // 持仓弹窗
    const openHoldingModal = (fund) => {
      holdingModal.value = { open: true, fund }
      const h = holdings.value[fund.code]
      // 如果有现有持仓，根据份额和净值计算金额
      if (h && h.share) {
        const nav = h.cost || parseFloat(fund.dwjz) || 1
        holdingForm.value = {
          amount: (h.share * nav).toFixed(2),
          buyDate: h.buy_date || fund.jzrq || todayDate.value
        }
      } else {
        holdingForm.value = { amount: '', buyDate: fund.jzrq || todayDate.value }
      }
      // 重置加减仓表单
      modalTab.value = h && h.share ? 'trade' : 'set'
      tradeForm.value = { type: 'buy', amount: '', nav: '' }
    }

    const openTradeModal = (fund, type) => {
      openHoldingModal(fund)
      modalTab.value = 'trade'
      tradeForm.value.type = type
    }

    const closeHoldingModal = () => {
      holdingModal.value = { open: false, fund: null }
    }

    const saveHolding = () => {
      const fund = holdingModal.value.fund
      if (!fund) return

      const safeCode = normalizeFundCode(fund.code)
      const amount = parseFloat(holdingForm.value.amount)
      const buyDate = holdingForm.value.buyDate || fund.jzrq || todayDate.value
      const nav = getFundNavByDate(fund, buyDate)

      if (!amount || !nav || nav <= 0) {
        closeHoldingModal()
        return
      }

      const share = amount / nav

      const newHoldings = { ...holdings.value }
      newHoldings[safeCode] = {
        share: share,
        cost: nav,
        buy_date: buyDate
      }

      holdings.value = newHoldings
      localStorage.setItem('realtime_holdings', JSON.stringify(newHoldings))
      closeHoldingModal()
    }

    const clearHolding = () => {
      const fund = holdingModal.value.fund
      if (!fund) return

      const safeCode = normalizeFundCode(fund.code)
      const newHoldings = { ...holdings.value }
      delete newHoldings[safeCode]
      holdings.value = newHoldings
      localStorage.setItem('realtime_holdings', JSON.stringify(newHoldings))
      closeHoldingModal()
    }

    // 获取交易净值（优先使用用户输入，否则使用上一交易日净值）
    const getTradeNav = () => {
      const inputNav = parseFloat(tradeForm.value.nav)
      if (inputNav > 0) return inputNav
      return parseFloat(holdingModal.value.fund?.dwjz) || 0
    }

    // 计算交易后总份额
    const getTradeResultShares = () => {
      const nav = getTradeNav()
      const amount = parseFloat(tradeForm.value.amount) || 0
      if (nav <= 0 || amount <= 0) return holdings.value[holdingModal.value.fund?.code]?.share || 0
      const tradeShares = amount / nav
      const currentShares = holdings.value[holdingModal.value.fund?.code]?.share || 0
      return tradeForm.value.type === 'buy' ? currentShares + tradeShares : currentShares - tradeShares
    }

    // 保存加减仓交易
    // 持仓占比图表（饼图 / 正负柱状图，支持多维度切换）
    const BAR_MODES = ['profit', 'returnRate', 'todayProfit', 'todayReturn']

    const getPieFunds = () => {
      return funds.value.filter(f => {
        const h = holdings.value[f.code]
        return h && h.share && h.share > 0
      })
    }

    const getChartDataByMode = (mode) => {
      const holdingFunds = getPieFunds()
      if (holdingFunds.length === 0) return { data: [], mode }

      const raw = holdingFunds.map(f => {
        const name = f.name || f.code
        let value = 0
        switch (mode) {
          case 'market':
            value = getHoldingEstimatedAmount(f)
            break
          case 'cost':
            value = getCostAmount(f)
            break
          case 'profit':
            value = getHoldingProfitTotal(f)
            break
          case 'returnRate': {
            // 各基金收益占总收益的比重，正贡献向上，负贡献向下
            const totalAbsProfit = Math.abs(holdingFunds.reduce((sum, f2) => sum + getHoldingProfitTotal(f2), 0))
            value = totalAbsProfit > 0 ? (getHoldingProfitTotal(f) / totalAbsProfit) * 100 : 0
            break
          }
          case 'todayProfit':
            value = getHoldingProfitToday(f)
            break
          case 'todayReturn':
            value = getHoldingAmount(f) > 0 ? (getHoldingProfitToday(f) / getHoldingAmount(f)) * 100 : 0
            break
          default:
            value = getHoldingEstimatedAmount(f)
        }
        return { name, value: Number(value.toFixed(2)) }
      })

      // 饼图模式：过滤掉 0 值；柱状图模式：保留所有（包括 0）
      const isBar = BAR_MODES.includes(mode)
      const data = isBar
        ? raw.sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
        : raw.filter(item => item.value > 0)

      return { data, mode }
    }

    const getUnitAndLabel = (mode) => {
      const map = {
        market: { unit: '¥', label: '市值' },
        cost: { unit: '¥', label: '成本' },
        profit: { unit: '¥', label: '收益' },
        returnRate: { unit: '%', label: '收益占比' },
        todayProfit: { unit: '¥', label: '盈亏' },
        todayReturn: { unit: '%', label: '收益率' }
      }
      return map[mode] || { unit: '¥', label: '金额' }
    }

    const renderOverviewChart = () => {
      if (!pieChartEl.value || !hasHoldings.value) return
      if (!pieChart) {
        pieChart = echarts.init(pieChartEl.value)
      }

      const { data } = getChartDataByMode(pieMode.value)
      const isBar = BAR_MODES.includes(pieMode.value)
      const { unit, label } = getUnitAndLabel(pieMode.value)

      if (data.length === 0) return

      const colorPalette = [
        '#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de',
        '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc', '#48b8d0'
      ]

      if (isBar) {
        // ==== 垂直正负柱状图：横0线，柱子上方红色、下方蓝色 ====
        const names = data.map(d => d.name)
        const values = data.map(d => d.value)
        const absMax = Math.max(Math.abs(Math.max(...values)), Math.abs(Math.min(...values)), 1)
        const axisMax = Math.ceil(absMax * 1.3)

        pieChart.clear()
        pieChart.setOption({
          tooltip: {
            trigger: 'axis',
            axisPointer: { type: 'shadow' },
            formatter: (params) => {
              const p = params[0]
              const v = Number(p.value)
              const sign = v > 0 ? '+' : ''
              return `${p.name}<br/>${label}: ${sign}${unit}${v.toFixed(2)}`
            }
          },
          grid: { left: '8%', right: '8%', top: '6%', bottom: '8%' },
          xAxis: {
            type: 'category',
            data: names,
            axisLine: { lineStyle: { color: '#6b7280' } },
            axisTick: { show: false },
            axisLabel: { fontSize: 10, color: '#4b5563', rotate: names.length > 4 ? 25 : 0, interval: 0 }
          },
          yAxis: {
            type: 'value',
            min: -axisMax,
            max: axisMax,
            axisLabel: {
              formatter: (v) => `${v >= 0 ? '' : '-'}${unit}${Math.abs(v).toFixed(0)}`,
              fontSize: 10
            },
            splitLine: { lineStyle: { color: '#f0f0f0', type: 'dashed' } }
          },
          series: [
            {
              type: 'bar',
              data: values.map(v => ({
                value: v,
                itemStyle: {
                  color: v >= 0 ? '#dc2626' : '#16a34a',
                  borderRadius: v >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4]
                }
              })),
              barWidth: Math.max(16, Math.min(32, 280 / names.length)),
              label: {
                show: true,
                position: 'top',
                formatter: (p) => {
                  const v = Number(p.value)
                  return v !== 0 ? `${v > 0 ? '+' : ''}${unit}${v.toFixed(2)}` : ''
                },
                fontSize: 10,
                color: '#6b7280'
              },
              markLine: {
                silent: true,
                symbol: 'none',
                data: [{ yAxis: 0 }],
                lineStyle: { color: '#374151', type: 'solid', width: 1.5 },
                label: { show: false }
              }
            }
          ]
        })
      } else {
        // ==== 饼图：市值 / 成本 ====
        pieChart.clear()
        pieChart.setOption({
          color: colorPalette,
          tooltip: {
            trigger: 'item',
            formatter: (params) =>
              `${params.name}<br/>${label}: ${unit}${params.value.toFixed(2)}<br/>占比: ${params.percent}%`
          },
          series: [
            {
              type: 'pie',
              radius: ['45%', '72%'],
              center: ['50%', '52%'],
              avoidLabelOverlap: false,
              itemStyle: {
                borderRadius: 4,
                borderColor: '#fff',
                borderWidth: 2
              },
              label: {
                show: true,
                position: 'outside',
                formatter: '{b}\n{d}%',
                fontSize: 11,
                color: '#4b5563'
              },
              labelLine: {
                length: 16,
                length2: 20,
                lineStyle: { color: '#cbd5e1' }
              },
              emphasis: {
                label: { fontSize: 14, fontWeight: 'bold' },
                itemStyle: {
                  shadowBlur: 12,
                  shadowOffsetX: 0,
                  shadowColor: 'rgba(0,0,0,0.2)'
                }
              },
              data
            }
          ]
        })
      }
    }

    const setPieMode = (mode) => {
      pieMode.value = mode
      nextTick(() => renderOverviewChart())
    }

    const saveTrade = () => {
      const fund = holdingModal.value.fund
      if (!fund) return

      const amount = parseFloat(tradeForm.value.amount)
      const nav = getTradeNav()
      if (!amount || amount <= 0 || nav <= 0) return

      const tradeShares = amount / nav
      const h = holdings.value[fund.code] || { share: 0, cost: 0 }
      const newHoldings = { ...holdings.value }

      if (tradeForm.value.type === 'buy') {
        // 加仓：计算新的总份额和加权平均成本
        const newTotalShares = h.share + tradeShares
        const newAvgCost = h.share > 0
          ? (h.share * h.cost + amount) / newTotalShares
          : nav
        newHoldings[fund.code] = {
          share: newTotalShares,
          cost: newAvgCost
        }
      } else {
        // 减仓：份额减少，成本价不变
        const newTotalShares = h.share - tradeShares
        if (newTotalShares <= 0.01) {
          delete newHoldings[fund.code]
        } else {
          newHoldings[fund.code] = {
            share: newTotalShares,
            cost: h.cost
          }
        }
      }

      holdings.value = newHoldings
      localStorage.setItem('realtime_holdings', JSON.stringify(newHoldings))
      closeHoldingModal()
    }

    const saveRefreshMs = () => {
      localStorage.setItem('realtime_refresh_ms', refreshMs.value.toString())
      // 重启定时器
      startRefreshTimer()
    }

    const updateNowTime = () => {
      nowTime.value = new Date().toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
      })
    }

    const exportData = () => {
      const payload = {
        funds: funds.value,
        holdings: holdings.value,
        exportedAt: new Date().toISOString()
      }
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `fundlens-realtime-${new Date().toISOString().slice(0, 10)}.json`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    }

    const importData = async (event) => {
      const file = event?.target?.files?.[0]
      if (!file) return
      try {
        const text = await file.text()
        const parsed = JSON.parse(text)
        if (Array.isArray(parsed.funds)) {
          const normalizedFunds = parsed.funds.map(f => ({
            ...f,
            code: normalizeFundCode(f.code || f.CODE)
          }))
          funds.value = normalizedFunds
          localStorage.setItem('realtime_funds', JSON.stringify(normalizedFunds))
        }
        if (parsed.holdings && typeof parsed.holdings === 'object') {
          holdings.value = parsed.holdings
          localStorage.setItem('realtime_holdings', JSON.stringify(parsed.holdings))
        }
        refreshAll()
      } catch (error) {
        console.error('导入失败', error)
      } finally {
        event.target.value = ''
      }
    }

    const startRefreshTimer = () => {
      if (refreshTimer.value) clearInterval(refreshTimer.value)
      refreshTimer.value = setInterval(() => {
        refreshAll()
      }, refreshMs.value)
    }

    // 点击外部关闭下拉框
    const handleClickOutside = (event) => {
      if (searchPanelRef.value && !searchPanelRef.value.contains(event.target) && dropdownRef.value && !dropdownRef.value.contains(event.target)) {
        showDropdown.value = false
      }
    }

    // ==================== 生命周期 ====================
    onMounted(() => {
      // 加载本地数据
      try {
        const savedFunds = JSON.parse(localStorage.getItem('realtime_funds') || '[]')
        if (Array.isArray(savedFunds) && savedFunds.length) {
          const normalizedFunds = savedFunds.map(f => ({
            ...f,
            code: normalizeFundCode(f.code || f.CODE)
          }))
          funds.value = normalizedFunds
          if (JSON.stringify(normalizedFunds) !== JSON.stringify(savedFunds)) {
            localStorage.setItem('realtime_funds', JSON.stringify(normalizedFunds))
          }
          refreshAll()
        }

        const savedHoldings = JSON.parse(localStorage.getItem('realtime_holdings') || '{}')
        if (savedHoldings && typeof savedHoldings === 'object') {
          // 清理已删除但残留的持仓数据
          const fundCodes = new Set(savedFunds.map(f => normalizeFundCode(f.code || f.CODE)))
          const cleaned = {}
          for (const [code, h] of Object.entries(savedHoldings)) {
            const normalizedCode = normalizeFundCode(code)
            if (fundCodes.has(normalizedCode)) cleaned[normalizedCode] = h
          }
          holdings.value = cleaned
          if (Object.keys(cleaned).length !== Object.keys(savedHoldings).length) {
            localStorage.setItem('realtime_holdings', JSON.stringify(cleaned))
          }
        }

        const savedMs = parseInt(localStorage.getItem('realtime_refresh_ms') || '30000', 10)
        if (Number.isFinite(savedMs) && savedMs >= 5000) {
          refreshMs.value = savedMs
        }

        const savedCollapsed = JSON.parse(localStorage.getItem('realtime_collapsed') || '[]')
        if (Array.isArray(savedCollapsed)) {
          collapsedCodes.value = new Set(savedCollapsed)
        }
      } catch (e) {
        console.error('加载本地数据失败', e)
      }

      startRefreshTimer()
      updateNowTime()
      timeTimer.value = setInterval(updateNowTime, 60000)
      document.addEventListener('mousedown', handleClickOutside)
      const savedSortBy = localStorage.getItem('realtime_sort_by')
      if (savedSortBy) sortBy.value = savedSortBy
      const savedUser = localStorage.getItem('fundlens_user')
      if (savedUser) username.value = savedUser

      // 初始渲染饼图
      nextTick(() => renderOverviewChart())
      window.addEventListener('resize', handlePieResize)
    })

    onUnmounted(() => {
      if (refreshTimer.value) clearInterval(refreshTimer.value)
      if (timeTimer.value) clearInterval(timeTimer.value)
      document.removeEventListener('mousedown', handleClickOutside)
      window.removeEventListener('resize', handlePieResize)
      if (pieChart) {
        pieChart.dispose()
        pieChart = null
      }
    })

    const handlePieResize = () => {
      if (pieChart) pieChart.resize()
    }

    watch(sortBy, (value) => {
      localStorage.setItem('realtime_sort_by', value)
    })

    // 监听持仓和基金数据变化，重新渲染饼图
    watch([funds, holdings], () => {
      nextTick(() => renderOverviewChart())
    }, { deep: true })

    // 监听维度切换，重新渲染饼图
    watch(pieMode, () => {
      nextTick(() => renderOverviewChart())
    })

    return {
      funds,
      holdings,
      collapsedCodes,
      refreshing,
      refreshMs,
      searchTerm,
      searchResults,
      selectedFunds,
      username,
      nowTime,
      sortBy,
      activeTab,
      displayFunds,
      emptyTitle,
      emptyHint,
      addFundToRealtime,
      showDropdown,
      dropdownRef,
      searchPanelRef,
      searchLoading,
      todayDate,
      holdingModal,
      holdingForm,
      modalTab,
      tradeForm,
      isTradingTime,
      sortedFunds,
      hasHoldings,
      totalAsset,
      totalCost,
      totalYesterdayValue,
      totalProfitToday,
      totalProfitTotal,
      totalReturnRate,
      todayReturnRate,
      profitTodayClass,
      profitTotalClass,
      getChangeClass,
      formatGsz,
      formatChange,
      getHoldingAmount,
      getCostAmount,
      getHoldingEstimatedAmount,
      getHoldingProfitToday,
      getHoldingProfitTotal,
      getHoldingProfitTodayClass,
      getHoldingProfitTotalClass,
      toggleCollapse,
      isSelected,
      toggleSelectFund,
      getFundNavByDate,
      getFundSparklinePoints,
      getFundSparklinePoints3m,
      getFundMiniChart3m,
      getTrendColorClass3m,
      getSparklinePath,
      getSparklineFill,
      openFundDetail,
      handleSearchInput,
      batchAddFunds,
      refreshAll,
      removeFund,
      openHoldingModal,
      openTradeModal,
      closeHoldingModal,
      saveHolding,
      clearHolding,
      saveRefreshMs,
      exportData,
      importData,
      calculateShare,
      getTradeNav,
      getTradeResultShares,
      saveTrade,
      renderOverviewChart,
      pieChartEl,
      pieMode,
      pieLabel,
      setPieMode
    }
  }
}
</script>
<style scoped>
.realtime-container {
  background: #f5f6f8;
  padding: 16px;
  font-family: sans-serif;
  color: #333;
}
.top-row {
  display: flex;
  gap: 12px;
  align-items: center;
  background: #fff;
  padding: 12px 16px;
  border-radius: 8px;
  margin-bottom: 12px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.search-box {
  flex: 1;
  position: relative;
}
.search-input {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid #ddd;
  border-radius: 6px;
  outline: none;
}
.search-input:focus { border-color: #6075ff; border-radius: 6px;}
.search-dropdown-overlay {
  position: absolute; top: 100%; left: 0; right: 0; background: #fff; z-index: 99;
  border: 1px solid #ddd; border-radius: 6px; max-height: 200px; overflow-y: auto; margin-top: 4px;
}
.dropdown-item { padding: 8px 12px; cursor: pointer; }
.dropdown-item:hover { background: #f0f0f0; }

.btn {
  padding: 8px 16px; border: none; border-radius: 6px; cursor: pointer;
}
.btn-primary { background: #6075ff; color: #fff; }
.select-sort { padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px; }
.btn-blue { background: #1677ff; color: #fff; }
.btn-green { background: #52c41a; color: #fff; }
.hidden-file { display: none; }

.overview-box {
  background: #fff; padding: 16px; border-radius: 8px; margin-bottom: 16px;
}
.overview-head {
  display: flex; justify-content: space-between; margin-bottom: 16px; border-bottom: 1px solid #eee; padding-bottom: 12px;
}
.title-with-icon { font-weight: bold; font-size: 16px; }
.meta-info { font-size: 12px; color: #999; }
.overview-grid {
  display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; text-align: center;
}
.overview-body {
  display: flex; flex-direction: column; gap: 16px;
}
.overview-pie {
  display: flex; flex-direction: column;
  border: 1px solid #eee; border-radius: 8px; padding: 12px 0 8px;
  background: #fafbfc;
}
.pie-title {
  text-align: center; font-size: 13px; color: #6b7280; font-weight: 600; margin-bottom: 4px;
}
.pie-chart-el {
  height: 320px; width: 100%;
}
.overview-cell.purple { background: #6b46c1; color: #fff; border-radius: 6px; padding: 12px 0; cursor: pointer; transition: all 0.2s; }
.overview-cell.purple:hover { box-shadow: 0 2px 8px rgba(107,70,193,0.3); }
.overview-cell.purple.active { box-shadow: 0 0 0 2px rgba(255,255,255,0.5), 0 2px 12px rgba(107,70,193,0.4); background: #7c5cbf; }
.overview-cell { padding: 12px 0; border: 1px solid #eee; border-radius: 6px; cursor: pointer; transition: all 0.2s; }
.overview-cell:hover { border-color: #1677ff; box-shadow: 0 2px 8px rgba(22,119,255,0.12); }
.overview-cell.active { border-color: #1677ff; box-shadow: 0 0 0 2px rgba(22,119,255,0.25); background: #f0f5ff; }
.cell-label { font-size: 13px; color: #666; margin-bottom: 4px; }
.overview-cell.purple .cell-label { color: #eee; }
.cell-val { font-size: 18px; font-weight: bold; }
.overview-cell.purple .cell-val { color: #fff; }

.content-tabs { display: flex; gap: 8px; margin-bottom: 16px; }
.ctab { padding: 6px 12px; background: #eee; border-radius: 16px; font-size: 14px; cursor: pointer; }
.ctab.active { background: #fff; color: #1677ff; font-weight: bold; }

.fund-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 16px; }
.fund-item-card { background: #fff; border-radius: 10px; padding: 16px; box-shadow: 0 2px 6px rgba(0,0,0,0.05); }
.card-head { display: flex; justify-content: space-between; margin-bottom: 8px; }
.c-title { font-weight: bold; font-size: 15px; }
.btn-del { background: #ff4d4f; color: #fff; border: none; padding: 2px 8px; border-radius: 4px; font-size: 12px; cursor: pointer;}
.c-tags { display: flex; gap: 8px; font-size: 12px; color: #666; margin-bottom: 12px; }
.tag { padding: 2px 6px; border-radius: 4px; color: white;}
.tag.red { background: #ff4d4f; }
.tag.pink { background: #eb2f96; }

.c-mid-tabs { display: flex; border-bottom: 1px solid #eee; margin-bottom: 12px; }
.c-tab { flex: 1; text-align: center; padding: 8px 0; cursor: pointer; font-size: 13px; color: #666;}
.c-tab.active { color: #1677ff; border-bottom: 2px solid #1677ff; }
.c-tab:hover { color: #1677ff; background: #f7fbff; }

.c-hero { display: flex; justify-content: center; gap: 16px; margin-bottom: 16px; }
.hero-chip { padding: 4px 12px; border-radius: 4px; font-weight: bold; font-size: 16px; }
.hero-chip.up { color: #f5222d; background: #fff1f0; }
.hero-chip.down { color: #52c41a; background: #f6ffed; }

.c-holdings-area { background: #f8f9fc; border-radius: 8px; padding: 12px; margin-bottom: 16px; }
.c-h-head { display: flex; justify-content: space-between; margin-bottom: 12px; font-size: 13px; font-weight: bold; align-items: center;}
.c-h-pen { color: #1677ff; font-weight: normal; margin-left: 8px; }
.btn-sm {
  border: none;
  padding: 6px 14px;
  border-radius: 999px;
  cursor: pointer;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.2px;
  transition: all 0.18s ease;
  box-shadow: 0 2px 8px rgba(17, 24, 39, 0.12);
}
.btn-sm:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 14px rgba(17, 24, 39, 0.16);
}
.btn-sm:active {
  transform: translateY(0);
}
.b-buy { background: linear-gradient(135deg, #2d8cff 0%, #1f6bff 100%); }
.b-sell { background: linear-gradient(135deg, #ffb347 0%, #ff8f1f 100%); margin-left: 8px; }

.c-h-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.grid-box { display: flex; justify-content: space-between; font-size: 12px; }
.g-label { color: #888; } .g-val { font-weight: bold; }
.g-val.up { color: #f5222d; } .g-val.down { color: #52c41a; }

.c-bottom-nav { display: flex; justify-content: space-around; margin-bottom: 8px; }
.bn-col { text-align: center; font-size: 13px;}
.bn-label { color: #888; margin-bottom: 4px;}
.bn-val { font-weight: bold; }
.bn-val.up { color: #f5222d; } .bn-val.down { color: #52c41a; }

.c-chart {
  height: 86px;
  margin-top: 4px;
  margin-bottom: 6px;
  border: 1px solid #f2dede;
  border-radius: 6px;
  background: #fff6f6;
  overflow: hidden;
}
.c-svg { width: 100%; height: 100%; }
.c-axis { stroke: #cfd7e5; stroke-width: 0.7; }
.c-grid { stroke: #e9edf5; stroke-width: 0.55; }
.c-fill { fill: rgba(245, 34, 45, 0.14); }
.c-fill.up { fill: rgba(245, 34, 45, 0.14); }
.c-fill.down { fill: rgba(82, 196, 26, 0.14); }
.c-line { fill: none; stroke: #ea4a4a; stroke-width: 0.85; }
.c-line.up { stroke: #ea4a4a; }
.c-line.down { stroke: #33a853; }
.c-y-label { fill: #7f8897; font-size: 3.1px; }
.c-x-label { fill: #8a93a3; font-size: 2.9px; }
.spark-empty { height: 100%; display: flex; align-items: center; justify-content: center; color: #9aa0aa; font-size: 12px; }

.c-time { text-align: center; color: #ccc; font-size: 11px; }

/* 空状态和引导提示 */
.empty-hint { padding: 24px; }
.empty-guide { text-align: center; padding: 20px; }
.empty-guide-icon { font-size: 48px; margin-bottom: 12px; }
.empty-guide-title { font-size: 16px; font-weight: 700; color: #1f2937; margin-bottom: 16px; }
.empty-guide-steps { text-align: left; max-width: 560px; margin: 0 auto; }
.guide-step { padding: 8px 0; font-size: 13px; color: #4b5563; line-height: 1.7; white-space: nowrap; }
.step-num { display: inline-block; width: 24px; height: 24px; line-height: 24px; text-align: center; border-radius: 50%; background: #eff6ff; color: #2563eb; font-weight: 700; font-size: 12px; margin-right: 8px; }

.empty-state { text-align: center; padding: 48px 24px; background: #fff; border-radius: 10px; box-shadow: 0 2px 6px rgba(0,0,0,0.05); }
.empty-state-icon { font-size: 48px; margin-bottom: 12px; }
.empty-state-title { font-size: 16px; font-weight: 700; color: #1f2937; margin-bottom: 8px; }
.empty-state-hint { font-size: 13px; color: #6b7280; }

.modal-overlay { position: fixed; top:0; left:0; right:0; bottom:0; background: rgba(0,0,0,0.5); display: flex; align-items: center; justify-content: center; z-index: 1000;}
.modal-box { background: #fff; padding: 20px; border-radius: 10px; width: 420px; }
.modal-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-bottom: 14px;
}
.modal-tab {
  border: none;
  background: transparent;
  color: #6b7484;
  font-size: 14px;
  font-weight: 700;
  padding: 10px 0;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
}
.form-group { margin-bottom: 12px; } .modal-input { width: 100%; padding: 8px; box-sizing: border-box;}
.up { color: #f5222d !important; } .down { color: #52c41a !important; }

/* Elegant Modal Styles */
.elegant-tabs {
  background: #f4f6fb;
  border-radius: 8px;
  padding: 4px;
}
.elegant-tabs .modal-tab {
  background: transparent;
  color: #666;
  font-weight: 600;
  transition: all 0.2s;
  padding: 9px 0;
  border: none;
}
.elegant-tabs .modal-tab.active {
  background: #fff;
  color: #1677ff;
  box-shadow: 0 2px 6px rgba(22, 119, 255, 0.18);
  border-radius: 6px;
  font-weight: 700;
}
.elegant-trade-box {
  padding-top: 16px;
}
.trade-toggle {
  display: flex;
  background: #f4f7fb;
  border: 1px solid #e4e9f2;
  border-radius: 10px;
  margin-bottom: 20px;
  overflow: hidden;
  padding: 3px;
}
.trade-toggle-btn {
  flex: 1;
  text-align: center;
  padding: 9px 0;
  font-size: 13px;
  font-weight: 700;
  color: #7f8794;
  cursor: pointer;
  transition: all 0.2s;
  border-radius: 8px;
}
.trade-toggle-btn.buy.active {
  background: #e9f2ff;
  color: #1677ff;
  box-shadow: 0 2px 6px rgba(22, 119, 255, 0.22);
}
.trade-toggle-btn.sell.active {
  background: #fff3e8;
  color: #f57c00;
  box-shadow: 0 2px 6px rgba(245, 124, 0, 0.2);
}
.elegant-input-group label {
  font-size: 13px; color: #555; margin-bottom: 8px; font-weight: 600; display: block;
}
.elegant-input-group .input-wrapper {
  display: flex; align-items: center; background: #fff; border: 1px solid #d9d9d9; border-radius: 8px; padding: 0 16px; transition: all 0.3s;
}
.elegant-input-group .input-wrapper:focus-within {
  border-color: #1677ff; box-shadow: 0 0 0 2px rgba(22, 119, 255, 0.1); background: #fafafa;
}
.elegant-input-group .prefix {
  color: #888; font-size: 16px; margin-right: 8px; font-weight: bold;
}
.elegant-input-group .modal-input.no-border {
  border: none; outline: none; box-shadow: none; font-size: 15px; padding: 12px 0; flex: 1; background: transparent; width: 100%; box-sizing: border-box;
}
.elegant-input-group .modal-input.highlight {
  font-weight: bold; color: #222; font-size: 16px;
}
.elegant-actions {
  margin-top: 24px; display: flex; gap: 12px; justify-content: flex-end; padding-top: 16px; border-top: 1px solid #f0f0f0;
}
.elegant-btn-cancel {
  background: #f0f2f5; color: #666; font-weight: bold; padding: 10px 24px; border-radius: 6px; border: none; cursor: pointer; transition: background 0.2s;
}
.elegant-btn-cancel:hover { background: #e5e8ea; }
.elegant-btn-confirm {
  font-weight: bold; color: #fff; border: none; padding: 10px 32px; border-radius: 6px; cursor: pointer; transition: opacity 0.2s;
}
.elegant-btn-confirm.buy { background: #1677ff; }
.elegant-btn-confirm.buy:hover { opacity: 0.85; }
.elegant-btn-confirm.sell { background: #f5222d; }
.elegant-btn-confirm.sell:hover { opacity: 0.85; }

.trade-inline-hint {
  margin-top: 8px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #667085;
}

.trade-inline-hint .warning {
  color: #f5222d;
  font-weight: 600;
}

/* 响应式：窄屏缩小字号，保持横向排列 */
@media (max-width: 900px) {
  .overview-grid {
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
  }
  .overview-cell {
    padding: 10px 6px;
  }
  .cell-val {
    font-size: 15px;
  }
  .pie-chart-el {
    height: 260px;
  }
}
@media (max-width: 560px) {
  .overview-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .pie-chart-el {
    height: 220px;
  }
}
</style>

# -*- coding: utf-8 -*-
"""
市场复盘服务模块

职责：
1. 获取大盘指数数据（上证、深证、创业板等）
2. 获取市场涨跌统计、板块排行
3. 搜索市场新闻
4. 使用AI生成每日市场复盘报告
5. 存储到数据库，每个日期只生成一次
"""

import logging
import time
import threading
from datetime import datetime
from typing import Optional, Dict, Any, List

from config import get_config
from database import SessionLocal
from models import MarketReview
from ai_service import get_ai_service

logger = logging.getLogger(__name__)


class MarketReviewService:
    """
    市场复盘服务

    功能：
    1. 获取市场概览数据
    2. 搜索市场新闻
    3. 调用 AI 生成复盘报告
    4. 持久化存储
    """

    # 异步分析锁，防止同一日期并发分析
    _analysis_locks: Dict[str, threading.Lock] = {}
    _locks_lock = threading.Lock()

    def __init__(self):
        self.config = get_config()
        self._cache = {}

    def _get_analysis_lock(self, date_str: str) -> threading.Lock:
        """获取指定日期的分析锁"""
        with self._locks_lock:
            if date_str not in self._analysis_locks:
                self._analysis_locks[date_str] = threading.Lock()
            return self._analysis_locks[date_str]

    def _update_step(self, review: MarketReview, step: int, message: str):
        """更新分析步骤状态到数据库"""
        try:
            db = SessionLocal()
            db_review = db.query(MarketReview).filter(MarketReview.date == review.date).first()
            if db_review:
                db_review.current_step = step
                db_review.step_message = message
                db_review.status = 'running'
                db.commit()
            db.close()
        except Exception as e:
            logger.error(f"[市场复盘] 更新步骤状态失败: {e}")

    def get_market_data(self, date_str: str) -> Dict[str, Any]:
        """
        获取市场盘面数据

        Returns:
            {
                'indices': [...],       # 主要指数行情
                'statistics': {...},    # 涨跌统计
                'sectors': {...},       # 板块涨跌榜
                'success': bool
            }
        """
        result = {
            'indices': [],
            'statistics': {},
            'sectors': {'top': [], 'bottom': []},
            'success': False
        }

        try:
            from market_data_service import get_market_data_service
            md = get_market_data_service()
        except Exception as e:
            logger.error(f"[市场复盘] 无法加载 MarketDataService: {e}")
            return result

        # ========== 1. 指数行情 ==========
        try:
            from fund_master_service import get_fund_master_service
            fm = get_fund_master_service()
            fm_data = fm.get_market_index()  # 返回 {success, data:[{name,price,change_pct,market,raw_change},...]}
            if fm_data and fm_data.get('data'):
                code_map = {
                    '上证指数': '000001', '深证成指': '399001', '创业板指': '399006',
                    '中小100': '399005', '上证50': '000016', '沪深300': '000300',
                }
                for item in fm_data['data']:
                    if item.get('market') != 'A股':
                        continue  # 只取A股指数，过滤港股/美股
                    price_str = item.get('price', '0')
                    try:
                        current = float(price_str) if price_str and price_str != '-' else 0.0
                    except ValueError:
                        current = 0.0
                    result['indices'].append({
                        'code': code_map.get(item.get('name', ''), ''),
                        'name': item.get('name', ''),
                        'current': current,
                        'change': item.get('raw_change', 0),
                        'change_pct': item.get('raw_change', 0),
                        'open': 0, 'high': 0, 'low': 0, 'prev_close': 0,
                        'volume': 0, 'amount': 0, 'amplitude': 0,
                    })
                logger.info(f"[市场复盘] FundMasterService 获取到 {len(result['indices'])} 个A股指数")
        except Exception as e:
            logger.error(f"[市场复盘] 指数行情获取失败: {e}")

        # ========== 2. 涨跌统计 ==========
        try:
            breadth = md.get_market_breadth()
            result['statistics'] = {
                'up_count': breadth.get('up_count', 0),
                'down_count': breadth.get('down_count', 0),
                'flat_count': breadth.get('flat_count', 0),
                'limit_up_count': breadth.get('limit_up', 0),
                'limit_down_count': breadth.get('limit_down', 0),
                'total_amount': 0,
            }
            logger.info(f"[市场复盘] 涨:{result['statistics']['up_count']} 跌:{result['statistics']['down_count']} 涨停:{result['statistics']['limit_up_count']} 跌停:{result['statistics']['limit_down_count']}")
        except Exception as e:
            logger.warning(f"[市场复盘] 涨跌统计获取失败: {e}")

        # ========== 2.5 两市成交额 ==========
        try:
            vol_data = fm.get_a_volume_7days()
            if vol_data and vol_data.get('data'):
                today_entry = vol_data['data'][0]  # 最新一天
                total_str = today_entry.get('total', '0亿')
                try:
                    result['statistics']['total_amount'] = round(float(total_str.replace('亿', '')), 2)
                except ValueError:
                    result['statistics']['total_amount'] = 0
                logger.info(f"[市场复盘] 今日两市成交额: {result['statistics']['total_amount']}亿")
        except Exception as e:
            logger.warning(f"[市场复盘] 成交额获取失败: {e}")

        # ========== 3. 板块涨跌榜 ==========
        try:
            sector_data = fm.get_sector_rank(limit=200)
            if sector_data and sector_data.get('data'):
                sectors = sector_data['data']  # 已按涨跌幅降序排列
                logger.info(f"[市场复盘] 板块总数: {len(sectors)}（数据{'真实' if len(sectors) > 20 else '可能为兜底假数据'}）")
                result['sectors']['top'] = [
                    {'name': s['name'], 'change_pct': s.get('raw_change', 0)}
                    for s in sectors[:5]
                ]
                # bottom 取末尾5个且与 top 去重，避免数据量<10时重叠
                top_names = {s['name'] for s in result['sectors']['top']}
                result['sectors']['bottom'] = [
                    {'name': s['name'], 'change_pct': s.get('raw_change', 0)}
                    for s in sectors[-5:] if s['name'] not in top_names
                ]
                logger.info(f"[市场复盘] 领涨: {[s['name'] for s in result['sectors']['top']]}")
                logger.info(f"[市场复盘] 领跌: {[s['name'] for s in result['sectors']['bottom']]}")
        except Exception as e:
            logger.warning(f"[市场复盘] 板块数据获取失败: {e}")

        result['success'] = len(result['indices']) > 0
        return result

    def search_news(self) -> List[Dict]:
        """搜索市场新闻"""
        from search_service import get_search_service
        search_service = get_search_service()

        if not search_service or not search_service.is_available:
            logger.warning("[市场复盘] 搜索服务不可用")
            return []

        all_news = []
        today = datetime.now()
        month_str = f"{today.year}年{today.month}月"

        search_queries = [
            f"A股 大盘 复盘 {month_str}",
            f"股市 行情 今日 {month_str}",
            f"A股 市场 热点 板块 {month_str}",
        ]

        try:
            logger.info("[市场复盘] 开始搜索市场新闻...")
            for query in search_queries:
                try:
                    response = search_service.search(query, max_results=3)
                    if response and response.results:
                        for r in response.results:
                            news_item = {
                                'title': r.title or '',
                                'snippet': r.snippet or '',
                                'url': r.url or '',
                                'source': r.source or '',
                            }
                            # 去重
                            if news_item['title'] and not any(n.get('title') == news_item['title'] for n in all_news):
                                all_news.append(news_item)
                        logger.info(f"[市场复盘] 搜索 '{query}' 获取 {len(response.results)} 条结果")
                except Exception as e:
                    logger.warning(f"[市场复盘] 搜索 '{query}' 失败: {e}")

            logger.info(f"[市场复盘] 共获取 {len(all_news)} 条新闻")
        except Exception as e:
            logger.error(f"[市场复盘] 搜索新闻失败: {e}")

        return all_news

    def generate_review_report(self, market_data: Dict, news: List[Dict]) -> Optional[str]:
        """使用 AI 生成市场复盘报告"""
        ai_service = get_ai_service()
        if not ai_service or not ai_service.is_available():
            logger.warning("[市场复盘] AI服务不可用，使用模板生成")
            return self._generate_template_report(market_data, news)

        prompt = self._build_review_prompt(market_data, news)

        try:
            logger.info("[市场复盘] 调用AI生成复盘报告...")
            result = ai_service._call_llm_simple(prompt, "")
            if result:
                logger.info(f"[市场复盘] AI报告生成成功，长度: {len(result)} 字符")
                return result.strip()
            else:
                logger.warning("[市场复盘] AI返回为空，使用模板")
                return self._generate_template_report(market_data, news)
        except Exception as e:
            logger.error(f"[市场复盘] AI生成报告失败: {e}")
            return self._generate_template_report(market_data, news)

    def _build_review_prompt(self, market_data: Dict, news: List[Dict]) -> str:
        """构建复盘报告Prompt"""
        today = datetime.now().strftime('%Y-%m-%d')

        # 指数信息
        indices_text = ""
        for idx in market_data.get('indices', []):
            direction = "↑" if idx.get('change_pct', 0) > 0 else "↓" if idx.get('change_pct', 0) < 0 else "-"
            indices_text += f"- {idx['name']}: {idx['current']:.2f} ({direction}{abs(idx['change_pct']):.2f}%)\n"

        # 板块信息
        top_sectors = market_data.get('sectors', {}).get('top', [])
        bottom_sectors = market_data.get('sectors', {}).get('bottom', [])
        top_text = ", ".join([f"{s['name']}({s['change_pct']:+.2f}%)" for s in top_sectors[:3]])
        bottom_text = ", ".join([f"{s['name']}({s['change_pct']:+.2f}%)" for s in bottom_sectors[:3]])

        # 统计信息
        stats = market_data.get('statistics', {})
        up_count = stats.get('up_count', 0)
        down_count = stats.get('down_count', 0)
        flat_count = stats.get('flat_count', 0)
        limit_up = stats.get('limit_up_count', 0)
        limit_down = stats.get('limit_down_count', 0)
        total_amount = stats.get('total_amount', 0)

        # 新闻信息
        news_text = ""
        for i, n in enumerate(news[:6], 1):
            title = (n.get('title', '') or '')[:50]
            snippet = (n.get('snippet', '') or '')[:100]
            news_text += f"{i}. {title}\n   {snippet}\n"

        prompt = f"""你是一位专业的A股市场分析师，请根据以下数据生成一份简洁的市场复盘报告。

【重要】输出要求：
- 必须输出纯 Markdown 文本格式
- 禁止输出 JSON 格式
- 禁止输出代码块
- emoji 仅在标题处少量使用（每个标题最多1个）

---

# 今日市场数据

## 日期
{today}

## 主要指数
{indices_text if indices_text else "暂无指数数据（接口异常）"}

## 市场概况
- 上涨: {up_count} 家 | 下跌: {down_count} 家 | 平盘: {flat_count} 家
- 涨停: {limit_up} 家 | 跌停: {limit_down} 家
- 两市成交额: {total_amount:.2f} 亿元

## 板块表现
领涨: {top_text if top_text else "暂无数据"}
领跌: {bottom_text if bottom_text else "暂无数据"}

## 市场新闻
{news_text if news_text else "暂无相关新闻"}

{"注意：由于行情数据获取失败，请主要根据【市场新闻】进行定性分析和总结，不要编造具体的指数点位。" if not indices_text else ""}

---

# 输出格式模板（请严格按此格式输出）

## 📊 {today} 市场复盘

### 一、市场总结
（2-3句话概括今日市场整体表现，包括指数涨跌、成交量变化）

### 二、指数点评
（分析上证、深证、创业板等各指数走势特点）

### 三、资金动向
（解读成交额变化的含义）

### 四、热点解读
（分析领涨领跌板块背后的逻辑和驱动因素）

### 五、后市展望
（结合当前走势和新闻，给出明日市场预判）

### 六、风险提示
（需要关注的风险点）

---

请直接输出复盘报告内容，不要输出其他说明文字。
"""
        return prompt

    def _generate_template_report(self, market_data: Dict, news: List[Dict]) -> str:
        """使用模板生成复盘报告（无AI时的备选方案）"""
        today = datetime.now().strftime('%Y-%m-%d')

        # 判断市场走势
        indices = market_data.get('indices', [])
        sh_index = next((i for i in indices if '上证' in i.get('name', '')), None)
        if sh_index:
            pct = sh_index.get('change_pct', 0)
            if pct > 1:
                mood = "强势上涨"
            elif pct > 0:
                mood = "小幅上涨"
            elif pct > -1:
                mood = "小幅下跌"
            else:
                mood = "明显下跌"
        else:
            mood = "震荡整理"

        # 指数行情
        indices_text = ""
        for idx in indices[:4]:
            direction = "↑" if idx.get('change_pct', 0) > 0 else "↓" if idx.get('change_pct', 0) < 0 else "-"
            indices_text += f"- **{idx['name']}**: {idx['current']:.2f} ({direction}{abs(idx['change_pct']):.2f}%)\n"

        # 板块
        top_sectors = market_data.get('sectors', {}).get('top', [])
        bottom_sectors = market_data.get('sectors', {}).get('bottom', [])
        top_text = "、".join([s['name'] for s in top_sectors[:3]]) or "暂无数据"
        bottom_text = "、".join([s['name'] for s in bottom_sectors[:3]]) or "暂无数据"

        stats = market_data.get('statistics', {})

        report = f"""## 📊 {today} 市场复盘

### 一、市场总结
今日A股市场整体呈现**{mood}**态势。

### 二、主要指数
{indices_text}

### 三、涨跌统计
| 指标 | 数值 |
|------|------|
| 上涨家数 | {stats.get('up_count', '-')} |
| 下跌家数 | {stats.get('down_count', '-')} |
| 涨停 | {stats.get('limit_up_count', '-')} |
| 跌停 | {stats.get('limit_down_count', '-')} |
| 两市成交额 | {stats.get('total_amount', 0):.2f}亿 |

### 四、板块表现
- **领涨**: {top_text}
- **领跌**: {bottom_text}

### 五、风险提示
市场有风险，投资需谨慎。以上数据仅供参考，不构成投资建议。

---
*复盘时间: {datetime.now().strftime('%H:%M')}*
"""
        return report

    def get_review(self, date_str: Optional[str] = None) -> Optional[Dict]:
        """
        查询市场复盘报告

        Args:
            date_str: 日期 YYYY-MM-DD，不传则返回最新

        Returns:
            复盘数据字典，如果不存在返回 None
        """
        db = SessionLocal()
        try:
            if date_str:
                review = db.query(MarketReview).filter(
                    MarketReview.date == date_str
                ).first()
            else:
                # 返回最新的一条已完成记录
                review = db.query(MarketReview).filter(
                    MarketReview.status == 'completed'
                ).order_by(MarketReview.date.desc()).first()

            if review:
                import json
                return {
                    'id': review.id,
                    'date': review.date,
                    'status': review.status,
                    'current_step': review.current_step,
                    'step_message': review.step_message,
                    'report_text': review.report_text,
                    'indices': json.loads(review.indices_json) if review.indices_json else [],
                    'statistics': json.loads(review.market_statistics_json) if review.market_statistics_json else {},
                    'sectors': json.loads(review.sectors_json) if review.sectors_json else {'top': [], 'bottom': []},
                    'news': json.loads(review.news_json) if review.news_json else [],
                    'error_message': review.error_message,
                    'created_time': review.created_time.strftime('%Y-%m-%d %H:%M:%S') if review.created_time else '',
                    'updated_time': review.updated_time.strftime('%Y-%m-%d %H:%M:%S') if review.updated_time else '',
                }
            return None
        except Exception as e:
            logger.error(f"[市场复盘] 查询报告失败: {e}")
            return None
        finally:
            db.close()

    def get_available_dates(self) -> List[str]:
        """获取所有已有复盘报告的日期列表"""
        db = SessionLocal()
        try:
            reviews = db.query(MarketReview.date).filter(
                MarketReview.status == 'completed'
            ).order_by(MarketReview.date.desc()).all()
            return [r[0] for r in reviews]
        except Exception as e:
            logger.error(f"[市场复盘] 查询日期列表失败: {e}")
            return []
        finally:
            db.close()

    def check_review_exists(self, date_str: str) -> bool:
        """检查指定日期是否已有复盘数据"""
        db = SessionLocal()
        try:
            exists = db.query(MarketReview).filter(
                MarketReview.date == date_str
            ).first()
            return exists is not None
        finally:
            db.close()

    def run_daily_review_async(self, date_str: str, force: bool = False):
        """异步执行市场复盘分析"""
        lock = self._get_analysis_lock(date_str)

        def _run():
            with lock:
                self._do_analyze(date_str, force)

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()

    def _get_or_create_review_record(self, date_str: str) -> Optional[MarketReview]:
        """获取或创建复盘记录"""
        db = SessionLocal()
        try:
            review = db.query(MarketReview).filter(
                MarketReview.date == date_str
            ).first()

            if not review:
                review = MarketReview(
                    date=date_str,
                    status='pending',
                    current_step=0,
                )
                db.add(review)
                db.commit()
                db.refresh(review)
            return review
        except Exception as e:
            logger.error(f"[市场复盘] 创建记录失败: {e}")
            db.rollback()
            return None
        finally:
            db.close()

    def _do_analyze(self, date_str: str, force: bool = False):
        """执行市场复盘分析的核心逻辑"""
        import json

        logger.info(f"========== 开始市场复盘分析 ({date_str}) force={force} ==========")

        # 获取或创建记录
        review = self._get_or_create_review_record(date_str)
        if not review:
            logger.error("[市场复盘] 无法创建记录")
            return

        # 如果已完成，非强制跳过
        if not force and review.status == 'completed' and review.report_text:
            logger.info(f"[市场复盘] {date_str} 已有报告，跳过")
            return

        try:
            # Step 1: 获取市场数据
            self._update_step(review, 1, "正在获取市场盘面数据...")
            market_data = self.get_market_data(date_str)

            # 校验数据有效性：指数数据为空则终止
            if not market_data.get('success'):
                logger.error(f"[市场复盘] 市场数据获取失败（指数为空），终止分析")
                db = SessionLocal()
                try:
                    db_review = db.query(MarketReview).filter(MarketReview.date == date_str).first()
                    if db_review:
                        db_review.status = 'error'
                        db_review.error_message = '市场数据获取失败，请稍后重试重新分析'
                        db_review.step_message = '数据源暂不可用'
                        db.commit()
                finally:
                    db.close()
                return

            # Step 2: 搜索新闻
            self._update_step(review, 2, "正在搜索市场新闻...")
            news = self.search_news()

            # Step 3: AI生成报告
            self._update_step(review, 3, "AI正在生成复盘报告...")
            report = self.generate_review_report(market_data, news)

            # Step 4: 保存结果
            self._update_step(review, 4, "正在保存报告...")

            db = SessionLocal()
            try:
                db_review = db.query(MarketReview).filter(MarketReview.date == date_str).first()
                if db_review:
                    db_review.status = 'completed'
                    db_review.current_step = 4
                    db_review.step_message = '报告已生成'
                    db_review.report_text = report
                    db_review.indices_json = json.dumps(market_data.get('indices', []), ensure_ascii=False)
                    db_review.market_statistics_json = json.dumps(market_data.get('statistics', {}), ensure_ascii=False)
                    db_review.sectors_json = json.dumps(market_data.get('sectors', {}), ensure_ascii=False)
                    db_review.news_json = json.dumps(news, ensure_ascii=False)
                    db_review.updated_time = datetime.now()
                    db.commit()
                    logger.info(f"[市场复盘] {date_str} 报告已保存")
            except Exception as e:
                logger.error(f"[市场复盘] 保存报告失败: {e}")
                db.rollback()
            finally:
                db.close()

            logger.info(f"========== 市场复盘分析完成 ({date_str}) ==========")

        except Exception as e:
            logger.error(f"[市场复盘] 分析过程出错: {e}")

            db = SessionLocal()
            try:
                db_review = db.query(MarketReview).filter(MarketReview.date == date_str).first()
                if db_review:
                    db_review.status = 'error'
                    db_review.error_message = str(e)
                    db_review.step_message = '分析出错'
                    db.commit()
            finally:
                db.close()


# 单例
_review_service_instance: Optional[MarketReviewService] = None


def get_review_service() -> MarketReviewService:
    global _review_service_instance
    if _review_service_instance is None:
        _review_service_instance = MarketReviewService()
    return _review_service_instance

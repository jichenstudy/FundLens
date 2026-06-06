# -*- coding: UTF-8 -*-
"""
Fund-Master 核心功能服务模块
移植自 fund-master/fund.py，提供实时市场数据获取能力
包含：7x24快讯、行业板块排行、实时金价、历史金价、A股成交量、上证指数、市场指数汇总
"""

import datetime
import json
import time
import threading
import logging
import requests
import urllib3

# 尝试导入 akshare
try:
    import akshare as ak
    import pandas as pd
    AKSHARE_AVAILABLE = True
except ImportError:
    AKSHARE_AVAILABLE = False
    pd = None
    ak = None

try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    curl_requests = None

urllib3.disable_warnings()

logger = logging.getLogger(__name__)

class FundMasterService:
    """Fund-Master 核心数据服务"""
    
    # 内存缓存（带过期时间）
    _cache = {}
    _cache_lock = threading.Lock()
    
    # 缓存过期时间配置（秒）
    CACHE_TTL = {
        'flash_news': 60,           # 快讯 1分钟
        'sector_rank': 300,         # 板块排行 5分钟
        'market_index': 60,         # 市场指数 1分钟
        'gold_realtime': 60,        # 实时金价 1分钟
        'gold_history': 3600,       # 历史金价 1小时
        'a_volume_7days': 300,      # 7日成交量 5分钟
        'sse_30min': 60,            # 上证30分钟 1分钟
    }
    
    def __init__(self):
        # 主 Session：绕过系统代理，避免 RemoteDisconnected
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.proxies = {"http": None, "https": None}
        # 东方财富专用 Session（更激进的重试 + 绕过代理）
        self.eastmoney_session = requests.Session()
        self.eastmoney_session.trust_env = False
        self.eastmoney_session.proxies = {"http": None, "https": None}
        self.eastmoney_session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
        })
        self.baidu_session = None
        self._init_baidu_session()
    
    def _init_baidu_session(self):
        """初始化百度股市通会话（使用 curl_cffi 绕过反爬）"""
        if CURL_CFFI_AVAILABLE:
            self.baidu_session = curl_requests.Session(impersonate="chrome")
            self.baidu_session.headers = {
                "accept": "application/vnd.finance-web.v1+json",
                "accept-language": "zh-CN,zh;q=0.9",
                "origin": "https://gushitong.baidu.com",
                "referer": "https://gushitong.baidu.com/",
                "sec-ch-ua": '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
            }
            # 预热会话
            try:
                self.baidu_session.get(
                    "https://gushitong.baidu.com/index/ab-000001",
                    headers={"user-agent": self.baidu_session.headers["user-agent"]},
                    timeout=10, 
                    verify=False
                )
            except Exception:
                pass
        else:
            # 降级使用普通 requests
            self.baidu_session = self.session
    
    def _get_cache(self, key: str):
        """获取缓存数据"""
        with self._cache_lock:
            if key in self._cache:
                data, expire_time = self._cache[key]
                if time.time() < expire_time:
                    return data
                else:
                    del self._cache[key]
        return None
    
    def _set_cache(self, key: str, data, ttl_key: str):
        """设置缓存数据"""
        with self._cache_lock:
            ttl = self.CACHE_TTL.get(ttl_key, 60)
            self._cache[key] = (data, time.time() + ttl)
    
    # ==================== 7x24 快讯 ====================
    def get_flash_news(self, count: int = 20) -> dict:
        """
        获取7x24小时快讯
        数据源：百度股市通
        
        Args:
            count: 获取快讯数量，默认20条
            
        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = f'flash_news_{count}'
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        
        try:
            url = f"https://finance.pae.baidu.com/selfselect/expressnews?rn={count}&pn=0&tag=A股&finClientType=pc"
            response = self.baidu_session.get(url, timeout=10, verify=False)
            
            if response.json().get("ResultCode") == "0":
                news_list = response.json()["Result"]["content"]["list"]
                result = []
                
                for item in news_list:
                    evaluate = item.get("evaluate", "")
                    title = item.get("title", "")
                    if not title and item.get("content", {}).get("items"):
                        title = item["content"]["items"][0].get("data", "")
                    
                    publish_time = item.get("publish_time", "")
                    if publish_time:
                        publish_time = datetime.datetime.fromtimestamp(
                            int(publish_time)
                        ).strftime("%Y-%m-%d %H:%M:%S")
                    
                    # 相关股票
                    entities = item.get("entity", [])
                    related_stocks = [
                        {
                            "code": e.get("code", "").strip(),
                            "name": e.get("name", "").strip(),
                            "ratio": e.get("ratio", "").strip()
                        }
                        for e in entities if e.get("code")
                    ]
                    
                    # 完整正文（用于悬浮展示）
                    content_items = item.get("content", {}).get("items", [])
                    content_text = "\n".join([
                        ci.get("data", "") for ci in content_items if ci.get("data")
                    ])
                    
                    result.append({
                        "title": title,
                        "evaluate": evaluate,  # 利好/利空/空
                        "publish_time": publish_time,
                        "related_stocks": related_stocks,
                        "third_url": item.get("third_url", ""),
                        "content_text": content_text,
                    })
                
                data = {
                    "success": True,
                    "data": result,
                    "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                self._set_cache(cache_key, data, 'flash_news')
                return data
            
            return {"success": False, "error": "获取快讯失败", "data": []}
        
        except Exception as e:
            return {"success": False, "error": str(e), "data": []}
    
    # ==================== 行业板块排行 ====================
    def _safe_float(self, value, default=0.0):
        """安全地将值转换为浮点数"""
        try:
            return float(value) if value else default
        except (ValueError, TypeError):
            return default
    
    def _safe_int(self, value, default=0):
        """安全地将值转换为整数"""
        try:
            return int(value) if value else default
        except (ValueError, TypeError):
            return default

    def get_sector_rank(self, limit: int = 200) -> dict:
        """
        获取行业板块排行（按涨跌幅排序）
        数据源：同花顺（主）+ 东方财富（备选）

        Args:
            limit: 返回板块数量，默认200

        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = f'sector_rank_{limit}'
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        # ========== 主数据源：同花顺 ==========
        result = self._get_sector_rank_ths(limit)
        if result:
            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            self._set_cache(cache_key, data, 'sector_rank')
            return data

        # ========== 备选数据源：东方财富 ==========
        result = self._get_sector_rank_eastmoney(limit)
        if result:
            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            self._set_cache(cache_key, data, 'sector_rank')
            return data

        return {"success": False, "error": "板块排行数据获取失败(主备数据源均不可用)", "data": []}

    def _get_sector_rank_ths(self, limit: int = 200) -> list:
        """
        同花顺行业板块接口（主数据源）
        返回数据列: 序号, 板块, 涨跌幅(%), 总成交量, 总成交额, 净流入,
                    上涨家数, 下跌家数, 均价, 领涨股, 最新价, 涨跌幅(%)
        
        内置重试机制：最多3次，应对间歇性401认证失败。
        每次重试使用新Session重新获取cookies，采用递增延迟。
        """
        MAX_RETRIES = 3
        
        for attempt in range(1, MAX_RETRIES + 1):
            result = self._fetch_ths_page(limit)
            if result:
                return result
            
            if attempt < MAX_RETRIES:
                wait_sec = 2 ** (attempt - 1)  # 1s, 2s, 4s 指数退避
                logger.warning(
                    f"[板块排行] 同花顺第{attempt}次尝试失败，"
                    f"{wait_sec}秒后进行第{attempt + 1}次重试..."
                )
                import time as time_mod
                time_mod.sleep(wait_sec)
        
        logger.error("[板块排行] 同花顺接口3次重试全部失败")
        return []

    def _fetch_ths_page(self, limit: int = 200) -> list:
        """
        单次同花顺板块数据获取（由重试机制调用）
        创建全新Session → 访问首页获取cookies → 等待cookie生效 → 请求AJAX数据
        """
        result = []
        try:
            from bs4 import BeautifulSoup
            from io import StringIO
            import pandas as pd

            session = requests.Session()
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Cache-Control": "no-cache",
            })
            session.trust_env = False
            session.proxies = {"http": None, "https": None}

            # 先访问首页，获取必要的 cookies
            home_url = "https://q.10jqka.com.cn/thshy/"
            logger.info(f"[板块排行] 访问同花顺首页: {home_url}")
            home_resp = session.get(home_url, timeout=15, verify=False, allow_redirects=True)
            logger.info(f"[板块排行] 首页状态: {home_resp.status_code}, cookies: {list(session.cookies.keys())}")

            # 首页访问后稍作等待，确保 cookies 生效
            import time as time_mod
            time_mod.sleep(0.5)

            # 获取第一页数据（统一使用 HTTPS，携带 Referer）
            base_url = "https://q.10jqka.com.cn/thshy/index/field/199112/order/desc/page/{page}/ajax/1/"
            session.headers.update({
                "Referer": home_url,
                "X-Requested-With": "XMLHttpRequest",
            })
            response = session.get(base_url.format(page=1), timeout=15, verify=False)

            if response.status_code != 200:
                logger.warning(f"[板块排行] 同花顺 HTTP {response.status_code}")
                return result

            # 解析 HTML 表格
            soup = BeautifulSoup(response.text, "lxml")

            # 检查是否还有更多页
            page_info = soup.find(name="span", attrs={"class": "page_info"})
            total_pages = 1
            if page_info:
                try:
                    total_pages = int(page_info.text.split("/")[1])
                except (IndexError, ValueError):
                    total_pages = 1

            # 解析第一页
            tables = pd.read_html(StringIO(response.text))
            if not tables:
                logger.warning("[板块排行] 同花顺未找到表格数据")
                return result

            big_df = tables[0]

            # 如果有更多页，继续获取
            for page in range(2, total_pages + 1):
                if len(big_df) >= limit:
                    break
                page_url = base_url.format(page=page)
                r = session.get(page_url, timeout=15, verify=False)
                if r.status_code == 200:
                    page_tables = pd.read_html(StringIO(r.text))
                    if page_tables:
                        big_df = pd.concat(objs=[big_df, page_tables[0]], ignore_index=True)

            # 列名映射：兼容同花顺返回的不同列名格式
            # 示例列名: 序号, 板块, 涨跌幅(%), 总成交量（万手）, 总成交额（亿元）, 净流入（亿元）, 上涨家数, 下跌家数, 均价, 领涨股, 最新价, 涨跌幅(%).1
            # akshare版本: 序号, 板块, 涨跌幅, 总成交量, 总成交额, 净流入, 上涨家数, 下跌家数, 均价, 领涨股, 领涨股-最新价, 领涨股-涨跌幅

            # 找到涨跌幅列（兼容 "涨跌幅(%)" 和 "涨跌幅"）
            col_change = next((c for c in big_df.columns if '涨跌幅' in str(c) and c != big_df.columns[-1]), None)
            if col_change is None:
                logger.warning(f"[板块排行] 找不到涨跌幅列, 列名: {list(big_df.columns)}")
                return result

            # 找到净流入列
            col_inflow = next((c for c in big_df.columns if '净流入' in str(c)), None)

            # 找到领涨股票列
            col_leader = next((c for c in big_df.columns if '领涨' in str(c) and '涨跌' not in str(c) and '价' not in str(c)), None)

            # 找到领涨股涨跌幅列（通常是最后一列）
            col_leader_pct = next((c for c in big_df.columns if '涨跌幅' in str(c) and c != col_change), None)

            # 找到板块名称列
            col_name = next((c for c in big_df.columns if '板块' in str(c)), None)
            if col_name is None:
                logger.warning(f"[板块排行] 找不到板块名列, 列名: {list(big_df.columns)}")
                return result

            # 数值化涨跌幅并排序
            big_df[col_change] = pd.to_numeric(big_df[col_change], errors='coerce')
            big_df = big_df.dropna(subset=[col_change])
            big_df = big_df.sort_values(by=col_change, ascending=False)

            for _, row in big_df.head(limit).iterrows():
                raw_change = self._safe_float(row.get(col_change, 0))

                # 净流入（同花顺返回的是亿元）
                raw_inflow = self._safe_float(row.get(col_inflow, 0)) if col_inflow else 0
                if abs(raw_inflow) >= 1:
                    inflow_str = f"{round(raw_inflow, 2)}亿"
                elif abs(raw_inflow) > 0:
                    inflow_str = f"{round(raw_inflow * 10000, 2)}万"
                else:
                    inflow_str = "0亿"

                sector = {
                    "name": str(row.get(col_name, '')),
                    "change_pct": f"{raw_change}%",
                    "main_inflow": inflow_str,
                    "small_inflow": "-",
                    "small_inflow_pct": "-",
                    "raw_change": raw_change,
                    "raw_main_inflow": raw_inflow * 100000000,  # 转为元
                    # 额外信息
                    "leader": str(row.get(col_leader, '')) if col_leader else '',
                    "leader_pct": f"{self._safe_float(row.get(col_leader_pct, 0))}%" if col_leader_pct else '',
                    "up_count": 0,
                    "down_count": 0,
                    "amount": "",
                }
                result.append(sector)

            logger.info(f"[板块排行] 同花顺获取到 {len(result)} 个板块")

        except ImportError as e:
            logger.error(f"[板块排行] 缺少依赖: {e}，请安装: pip install beautifulsoup4 lxml pandas")
        except Exception as e:
            logger.error(f"[板块排行] 同花顺接口异常: {e}", exc_info=True)

        return result

    def _get_sector_rank_eastmoney(self, limit: int = 200) -> list:
        """
        东方财富 - 获取行业板块排行（备选数据源）
        """
        result = []
        try:
            url = "https://push2his.eastmoney.com/api/qt/clist/get"
            params = {
                "cb": "",
                "fid": "f62",
                "po": "1",
                "pz": "50",
                "pn": "1",
                "np": "1",
                "fltt": "2",
                "invt": "2",
                "ut": "8dec03ba335b81bf4ebdf7b29ec27d15",
                "fs": "m:90 s:4",
                "fields": "f12,f14,f2,f3,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87,f204,f205,f124,f1,f13"
            }
            headers = {
                "Referer": "https://fund.eastmoney.com/daogou/",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=10, verify=False)
            resp_data = response.json()

            if resp_data and resp_data.get("data") and resp_data["data"].get("diff"):
                for bk in resp_data["data"]["diff"]:
                    main_inflow = self._safe_float(bk.get("f62", 0))
                    main_inflow_str = f"{round(main_inflow / 100000000, 2)}亿" if main_inflow else "0亿"
                    small_inflow = self._safe_float(bk.get("f84", 0))
                    small_inflow_str = f"{round(small_inflow / 100000000, 2)}亿" if small_inflow else "0亿"
                    change_pct = self._safe_float(bk.get('f3', 0))
                    small_inflow_pct = self._safe_float(bk.get('f87', 0))

                    result.append({
                        "name": bk.get("f14", ""),
                        "change_pct": f"{change_pct}%",
                        "main_inflow": main_inflow_str,
                        "small_inflow": small_inflow_str,
                        "small_inflow_pct": f"{round(small_inflow_pct, 2)}%",
                        "raw_change": change_pct,
                        "raw_main_inflow": main_inflow,
                        "leader": bk.get("f204", ""),
                        "leader_pct": "",
                        "up_count": 0,
                        "down_count": 0,
                        "amount": ""
                    })

                result.sort(key=lambda x: x['raw_change'], reverse=True)
                logger.info(f"[板块排行] 东方财富接口获取到 {len(result)} 个板块")

        except Exception as e:
            logger.warning(f"[板块排行] 东方财富接口失败: {e}")

        return result
    
    # ==================== 市场指数汇总 ====================
    def get_market_index(self) -> dict:
        """
        获取市场指数汇总（A股主要指数 + 全球指数）
        数据源：东方财富（更稳定）
        
        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        import time
        cache_key = 'market_index'
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        
        max_retries = 2
        retry_delay = 1
        
        for attempt in range(max_retries):
            try:
                # 使用东方财富 API 获取主要指数
                # A股主要指数
                a_share_indices = [
                    ("1.000001", "上证指数", "A股"),
                    ("0.399001", "深证成指", "A股"),
                    ("1.000300", "沪深300", "A股"),
                    ("0.399006", "创业板指", "A股"),
                    ("1.000016", "上证50", "A股"),
                    ("0.399005", "中小100", "A股"),
                ]
                
                # 全球主要指数
                global_indices = [
                    ("100.HSI", "恒生指数", "港股"),
                    ("100.HSCEI", "国企指数", "港股"),
                    ("100.NDX", "纳斯达克", "美股"),
                    ("100.DJIA", "道琼斯", "美股"),
                    ("100.SPX", "标普500", "美股"),
                ]
                
                all_indices = a_share_indices + global_indices
                codes = ",".join([idx[0] for idx in all_indices])
                
                url = "https://push2his.eastmoney.com/api/qt/ulist.np/get"
                params = {
                    "fltt": "2",
                    "invt": "2", 
                    "fields": "f2,f3,f4,f12,f14",
                    "secids": codes,
                    "_": str(int(time.time() * 1000))
                }
                headers = {
                    "Referer": "https://quote.eastmoney.com/",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
                }
                
                response = self.eastmoney_session.get(url, params=params, headers=headers, timeout=15, verify=False)
                response.raise_for_status()  # 检查HTTP状态码
                resp_data = response.json()
                
                result = []
                if resp_data.get("data") and resp_data["data"].get("diff"):
                    idx_map = {idx[0].split(".")[1]: (idx[1], idx[2]) for idx in all_indices}
                    
                    for item in resp_data["data"]["diff"]:
                        code = item.get("f12", "")
                        name_market = idx_map.get(code)
                        if name_market:
                            # 安全转换数值类型
                            price = self._safe_float(item.get("f2", 0))
                            change_pct = self._safe_float(item.get("f3", 0))
                            
                            # 格式化价格
                            price_str = f"{price:.2f}" if price else "-"
                            
                            # 格式化涨跌幅
                            change_pct_str = f"{'+' if change_pct >= 0 else ''}{change_pct:.2f}%"
                            
                            result.append({
                                "name": name_market[0],
                                "price": price_str,
                                "change_pct": change_pct_str,
                                "market": name_market[1],
                                "raw_change": change_pct
                            })
                
                # 如果东方财富也失败，尝试新浪财经作为备选
                if not result:
                    result = self._get_market_index_sina()
                
                if result:
                    data = {
                        "success": True,
                        "data": result,
                        "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }
                    self._set_cache(cache_key, data, 'market_index')
                    return data
                
                return {"success": False, "error": "获取指数数据失败", "data": []}
            
            except requests.exceptions.RequestException as e:
                # 网络相关错误，进行重试
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    continue
                # 重试后仍然失败，尝试新浪财经作为备选
                result = self._get_market_index_sina()
                if result:
                    data = {
                        "success": True,
                        "data": result,
                        "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }
                    self._set_cache(cache_key, data, 'market_index')
                    return data
                return {"success": False, "error": f"网络请求失败: {str(e)}", "data": []}
            except Exception as e:
                # 其他未知错误
                return {"success": False, "error": f"获取指数数据异常: {str(e)}", "data": []}
    
    def _get_market_index_sina(self) -> list:
        """
        新浪财经备选数据源 - 获取A股+港股+美股指数
        当东方财富 API 不可用时自动切换
        """
        result = []
        
        # 指数代码映射：新浪代码 -> (名称, 市场)
        index_codes = [
            ("s_sh000001", "上证指数", "A股"),
            ("s_sz399001", "深证成指", "A股"),
            ("s_sh000300", "沪深300", "A股"),
            ("s_sz399006", "创业板指", "A股"),
            ("s_sh000016", "上证50", "A股"),
            ("s_sz399005", "中小100", "A股"),
            ("rt_hkHSI", "恒生指数", "港股"),
            ("rt_hkHSCEI", "国企指数", "港股"),
            ("gb_$dji", "道琼斯", "美股"),
            ("gb_$ixic", "纳斯达克", "美股"),
            ("gb_$inx", "标普500", "美股"),
        ]
        
        try:
            codes = ",".join([c[0] for c in index_codes])
            url = f"https://hq.sinajs.cn/list={codes}"
            headers = {
                "Referer": "https://finance.sina.com.cn/",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            response = self.session.get(url, headers=headers, timeout=15, verify=False)
            response.encoding = "gbk"
            lines = response.text.strip().split("\n")
            
            for i, line in enumerate(lines):
                if i >= len(index_codes):
                    break
                name, market = index_codes[i][1], index_codes[i][2]
                try:
                    # 新浪数据格式: var hq_str_XXX="字段1,字段2,..."
                    data_str = line.split('"')[1] if '"' in line else ""
                    parts = data_str.split(",")
                    if len(parts) < 3:
                        continue
                    
                    if market == "港股":
                        # rt_hkHSI: code,name,current,high,low,open,prev_close,change,change_pct,...
                        # parts[2]=current_price, parts[8]=change_pct
                        price_val = parts[2]
                        change_pct_val = parts[8] if len(parts) > 8 else "0"
                    elif market == "美股":
                        # gb_dji: name,price,change_pct,time,...
                        # parts[1]=price, parts[2]=change_pct(含%)
                        price_val = parts[1]
                        change_pct_val = parts[2].replace("%", "") if len(parts) > 2 else "0"
                    else:
                        # s_sh000001: name,current,change_amount,change_pct,volume,amount
                        # parts[1]=price, parts[3]=change_pct
                        price_val = parts[1] if len(parts) > 1 else "0"
                        change_pct_val = parts[3] if len(parts) > 3 else "0"
                    
                    price = self._safe_float(price_val)
                    change_pct = self._safe_float(change_pct_val)
                    
                    price_str = f"{price:.2f}" if price else "-"
                    change_pct_str = f"{'+' if change_pct >= 0 else ''}{change_pct:.2f}%" if change_pct != 0 else "0.00%"
                    
                    result.append({
                        "name": name,
                        "price": price_str,
                        "change_pct": change_pct_str,
                        "market": market,
                        "raw_change": change_pct
                    })
                except (IndexError, ValueError):
                    continue
        except Exception as e:
            print(f"[Sina backup] 获取指数失败: {e}")
        
        return result
    
    # ==================== 实时贵金属价格 ====================
    def get_gold_realtime(self) -> dict:
        """
        获取实时贵金属价格
        数据源：金投网/集金号
        
        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = 'gold_realtime'
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        
        try:
            headers = {
                "accept": "*/*",
                "referer": "https://quote.cngold.org/gjs/gjhj.html",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36"
            }
            
            url = "https://api.jijinhao.com/quoteCenter/realTime.htm"
            params = {
                "codes": "JO_71,JO_92233,JO_92232,JO_75",
                "_": str(int(time.time() * 1000))
            }
            
            response = self.session.get(url, headers=headers, params=params, timeout=10, verify=False)
            raw = response.text.replace("var quote_json = ", "")
            data = json.loads(raw)
            
            result = []
            if data:
                code_map = {
                    "JO_71": "黄金T+D",
                    "JO_92233": "国际黄金",
                    "JO_92232": "国际白银",
                    "JO_75": "白银T+D"
                }
                
                for code in ["JO_71", "JO_92233", "JO_92232"]:
                    if code in data:
                        d = data[code]
                        update_time = ""
                        if d.get("time"):
                            update_time = datetime.datetime.fromtimestamp(
                                d["time"] / 1000
                            ).strftime("%Y-%m-%d %H:%M:%S")
                        
                        result.append({
                            "name": d.get("showName", code_map.get(code, code)),
                            "price": round(d.get("q63", 0), 2),
                            "change": round(d.get("q70", 0), 2),
                            "change_pct": f"{round(d.get('q80', 0), 2)}%",
                            "open": round(d.get("q1", 0), 2),
                            "high": round(d.get("q3", 0), 2),
                            "low": round(d.get("q4", 0), 2),
                            "prev_close": round(d.get("q2", 0), 2),
                            "update_time": update_time,
                            "unit": d.get("unit", "")
                        })
            
            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            self._set_cache(cache_key, data, 'gold_realtime')
            return data
        
        except Exception as e:
            return {"success": False, "error": str(e), "data": []}
    
    # ==================== 黄金历史价格 ====================
    def get_gold_history(self, days: int = 10) -> dict:
        """
        获取黄金历史价格
        数据源：金投网/集金号
        
        Args:
            days: 获取天数，默认10天
            
        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = f'gold_history_{days}'
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        
        try:
            headers = {
                "accept": "*/*",
                "referer": "https://quote.cngold.org/gjs/swhj_zghj.html",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
            }
            
            # 中国黄金基础金价
            url = "https://api.jijinhao.com/quoteCenter/history.htm"
            params = {
                "code": "JO_52683",
                "style": "3",
                "pageSize": str(days),
                "needField": "128,129,70",
                "currentPage": "1",
                "_": int(time.time() * 1000)
            }
            response = self.session.get(url, headers=headers, params=params, timeout=10, verify=False)
            data1 = json.loads(response.text.replace("var quote_json = ", ""))["data"]
            
            # 周大福金价
            params["code"] = "JO_42660"
            response = self.session.get(url, headers=headers, params=params, timeout=10, verify=False)
            data2 = json.loads(response.text.replace("var quote_json = ", ""))["data"]
            
            result = []
            for i in range(len(data1)):
                gold = data1[i]
                t = gold.get("time", 0)
                date = datetime.datetime.fromtimestamp(t / 1000).strftime("%Y-%m-%d") if t else ""
                
                gold2 = data2[i] if i < len(data2) else {}
                
                result.append({
                    "date": date,
                    "china_gold_price": gold.get("q1", "N/A"),
                    "china_gold_change": str(gold.get("q70", "N/A")),
                    "zhoudafu_price": gold2.get("q1", "N/A"),
                    "zhoudafu_change": str(gold2.get("q70", "N/A"))
                })
            
            # 按日期倒序（最新的在前）
            result = result[::-1]
            
            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            self._set_cache(cache_key, data, 'gold_history')
            return data
        
        except Exception as e:
            return {"success": False, "error": str(e), "data": []}
    
    # ==================== 近7日A股成交量 ====================
    def get_a_volume_7days(self) -> dict:
        """
        获取近7日A股成交量（沪深北三市）
        数据源：百度股市通
        
        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = 'a_volume_7days'
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        
        try:
            url = "https://finance.pae.baidu.com/sapi/v1/metrictrend"
            params = {
                "financeType": "index",
                "market": "ab",
                "code": "000001",
                "targetType": "market",
                "metric": "amount",
                "finClientType": "pc"
            }
            
            response = self.baidu_session.get(url, params=params, timeout=10, verify=False)
            
            if str(response.json().get("ResultCode")) == "0":
                trend = response.json()["Result"]["trend"]
                result = []
                
                # 近8天的日期（包括今天）
                today = datetime.datetime.now()
                dates = [(today - datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(8)]
                
                for date in dates:
                    total = trend[0]
                    sh = trend[1]
                    sz = trend[2]
                    bj = trend[3]
                    
                    total_data = [x for x in total["content"] if x["marketDate"] == date]
                    sh_data = [x for x in sh["content"] if x["marketDate"] == date]
                    sz_data = [x for x in sz["content"] if x["marketDate"] == date]
                    bj_data = [x for x in bj["content"] if x["marketDate"] == date]
                    
                    if total_data and sh_data and sz_data and bj_data:
                        result.append({
                            "date": date,
                            "total": total_data[0]["data"]["amount"] + "亿",
                            "shanghai": sh_data[0]["data"]["amount"] + "亿",
                            "shenzhen": sz_data[0]["data"]["amount"] + "亿",
                            "beijing": bj_data[0]["data"]["amount"] + "亿"
                        })
                
                data = {
                    "success": True,
                    "data": result,
                    "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                self._set_cache(cache_key, data, 'a_volume_7days')
                return data
            
            return {"success": False, "error": "获取成交量数据失败", "data": []}
        
        except Exception as e:
            return {"success": False, "error": str(e), "data": []}
    
    # ==================== 市场指数分时数据 ====================
    def _get_tencent_intraday(self, code: str) -> list:
        """
        获取腾讯财经分时数据
        code: sh000001 (上证), sz399001 (深证), sh000300 (沪深300)
        """
        try:
            url = "https://web.ifzq.gtimg.cn/appstock/app/minute/query"
            params = {
                "code": code,
                "_": int(time.time() * 1000)
            }
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://gu.qq.com/"
            }
            
            response = self.session.get(url, params=params, headers=headers, timeout=10)
            data = response.json()
            
            # 解析数据结构: data -> code -> data -> data
            if data and data.get("code") == 0:
                stock_data = data.get("data", {}).get(code, {})
                minute_data = stock_data.get("data", {}).get("data", [])
                qt_data = stock_data.get("qt", {}).get(code, [])
                
                # 获取昨收价用于计算涨跌幅
                pre_close = 0
                if qt_data and len(qt_data) >= 5:
                    try:
                        pre_close = float(qt_data[4])
                    except:
                        pass
                
                if not pre_close and "prec" in stock_data.get("data", {}):
                     try:
                        pre_close = float(stock_data["data"]["prec"])
                     except:
                        pass
                
                result = []
                for point in minute_data:
                    # 格式: "0930 3350.12 12345 67890" (时间 价格 交易量 成交额)
                    parts = point.split(" ")
                    if len(parts) >= 2:
                        raw_time = parts[0]
                        time_str = f"{raw_time[:2]}:{raw_time[2:]}" # 0930 -> 09:30
                        price = float(parts[1])
                        
                        # 计算涨跌
                        change = 0
                        change_pct = "0.00%"
                        if pre_close:
                            change = round(price - pre_close, 2)
                            pct = (change / pre_close) * 100
                            change_pct = f"{round(pct, 2)}%"
                        
                        # 成交量处理 (腾讯返回的是手，不是金额或股数，这里简单处理)
                        volume = "-"
                        if len(parts) >= 3:
                            volume = parts[2]
                            
                        result.append({
                            "time": time_str,
                            "price": str(price),
                            "change": f"{'+' if change > 0 else ''}{change}",
                            "change_pct": change_pct,
                            "volume": volume
                        })
                return result
            return []
        except Exception as e:
            print(f"Error fetching tencent intraday for {code}: {e}")
            return []

    def get_indices_intraday(self) -> dict:
        """
        获取多指数分时数据（上证、深证、沪深300、创业板指、中小100、上证50）
        使用腾讯财经作为数据源
        
        Returns:
            dict: {'sh': [], 'sz': [], 'hs300': [], 'cyb': [], 'zxx': [], 'sz50': [], 'update_time': str}
        """
        cache_key = 'indices_intraday'
        cached = self._get_cache(cache_key)
        if cached:
            return cached
            
        sh_data = self._get_tencent_intraday("sh000001")
        sz_data = self._get_tencent_intraday("sz399001")
        hs300_data = self._get_tencent_intraday("sh000300")
        cyb_data = self._get_tencent_intraday("sz399006")
        zxx_data = self._get_tencent_intraday("sz399005")
        sz50_data = self._get_tencent_intraday("sh000016")
        
        data = {
            "success": True,
            "data": {
                "sh": sh_data,
                "sz": sz_data,
                "hs300": hs300_data,
                "cyb": cyb_data,
                "zxx": zxx_data,
                "sz50": sz50_data
            },
            "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self._set_cache(cache_key, data, 'sse_30min') # 复用 sse_30min 的 TTL (1分钟)
        return data

    def get_sse_30min(self) -> dict:
        """
        获取上证指数分时数据（兼容旧接口，但提供全天数据）
        """
        # 直接复用新的分时数据获取逻辑，但只返回上证数据
        full_data = self.get_indices_intraday()
        if full_data["success"]:
            return {
                "success": True,
                "data": full_data["data"]["sh"],
                "update_time": full_data["update_time"]
            }
        return {"success": False, "error": "获取上证指数数据失败", "data": []}
    
    # ==================== 汇总数据接口 ====================
    def get_market_overview(self) -> dict:
        """
        获取市场概览（汇总所有关键数据）
        
        Returns:
            dict: 包含所有市场数据的汇总
        """
        return {
            "success": True,
            "market_index": self.get_market_index(),
            "gold_realtime": self.get_gold_realtime(),
            "sector_rank": self.get_sector_rank(limit=200),
            "a_volume_7days": self.get_a_volume_7days(),
            "sse_30min": self.get_sse_30min(),
            "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }


# 全局单例
_fund_master_service = None

def get_fund_master_service() -> FundMasterService:
    """获取 FundMasterService 单例"""
    global _fund_master_service
    if _fund_master_service is None:
        _fund_master_service = FundMasterService()
    return _fund_master_service

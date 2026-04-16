import os
import time
import random
import requests
from typing import List, Dict, Any
from tavily import TavilyClient
from firecrawl import FirecrawlApp
from dotenv import load_dotenv
from models import SearchResult
from utils import normalize_url

load_dotenv()

class SearchTool:
    def __init__(self):
        self.client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

    def search_jobs(self, query: str, max_results: int = 3) -> List[SearchResult]:
        """Search for job results using Tavily, returning structured info."""
        # 降低单次搜索结果数量，减少并发抓取压力
        response = self.client.search(
            query=query,
            search_depth="advanced",
            max_results=max_results
        )
        
        results = []
        for result in response.get('results', []):
            normalized_url = normalize_url(result['url'])
            results.append(SearchResult(
                url=normalized_url,
                title=result['title'],
                content=result.get('content', '')
            ))
        return results

class ScraperTool:
    def __init__(self):
        # 初始化 Firecrawl
        firecrawl_key = os.getenv("FIRECRAWL_API_KEY")
        if not firecrawl_key:
            raise ValueError("FIRECRAWL_API_KEY 未在环境变量中设置")
        self.app = FirecrawlApp(api_key=firecrawl_key)
        
        # 初始化 Tavily 用于搜索兜底
        tavily_key = os.getenv("TAVILY_API_KEY")
        if not tavily_key:
            raise ValueError("TAVILY_API_KEY 未在环境变量中设置")
        self.tavily_client = TavilyClient(api_key=tavily_key)

    def scrape_jd(self, url: str) -> str:
        """抓取岗位描述页面并返回 Markdown 内容 (通用稳定模式)"""
        if url.lower().endswith('.pdf'):
            return ""

        try:
            # 使用通用的抓取参数
            result = self.app.scrape(url, formats=['markdown'])
            
            content = ""
            if hasattr(result, 'markdown') and result.markdown:
                content = result.markdown
            elif isinstance(result, dict) and 'markdown' in result:
                content = result['markdown']
            
            # 基础内容校验
            if content and len(content) > 200:
                return content
            
            return ""
        except Exception as e:
            print(f"Firecrawl API Error for {url}: {e}")
            return ""

    def extract_links_from_search_page(self, url: str) -> List[str]:
        """如果是搜索列表页，从中提取具体的详情页链接"""
        print(f"[Link Extractor]: 检测到列表页，尝试提取深层链接: {url}")
        try:
            # 使用 crawl 模式提取子页面链接，设置极小的 limit
            # 在 Boss 直聘的场景下，搜索页的 job_detail 链接通常包含 /job_detail/
            result = self.app.crawl(
                url, 
                limit=10,
                include_paths=['/job_detail/.*', '/jobs/detail/.*', '.*/l_.*'], # 匹配常见的详情页路径
                max_discovery_depth=1
            )
            
            # 注意: crawl 返回的是一个 CrawlJob 对象，在 v2 中它可能是异步的。
            # 但 SDK 提供了 get_crawl_status 等方法。
            # 如果我们想要同步结果，可能需要轮询，或者使用 firecrawl-py 提供的同步方式。
            # 实际上 v4.x 的 crawl 默认可能是异步启动的。
            
            # 尝试获取结果（如果它是同步的，或者我们能直接拿到 data）
            if isinstance(result, dict) and 'data' in result:
                return [normalize_url(doc.get('url')) for doc in result['data'] if doc.get('url')]
            elif hasattr(result, 'data') and result.data:
                return [normalize_url(doc.url) for doc in result.data if hasattr(doc, 'url')]
                
            # 如果是异步的，我们需要轮询结果
            if hasattr(result, 'id'):
                print(f"[Link Extractor]: 正在轮询 Crawl 任务结果 (ID: {result.id})...")
                import time
                for _ in range(30): # 最多等待 60 秒
                    status = self.app.get_crawl_status(result.id)
                    if status.get('status') == 'completed':
                        return [normalize_url(doc.get('url')) for doc in status.get('data', []) if doc.get('url')]
                    if status.get('status') == 'failed':
                        break
                    time.sleep(2)
            
            return []
        except Exception as e:
            print(f"[Link Extractor Error]: {e}")
            return []

# Singleton instances
search_tool = SearchTool()
scraper_tool = ScraperTool()

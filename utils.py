import os
from typing import List, Dict, Any
import json

import re

def normalize_url(url: str) -> str:
    """归一化招聘网站 URL，特别是将 Boss 直聘的移动端链接转换为 PC 端链接"""
    if not url:
        return url
        
    # 强制统一使用 https
    url = url.replace("http://", "https://")
    
    # 1. 处理 Boss 直聘 (zhipin.com)
    if "bosszhipin.com" in url or "zhipin.com" in url:
        # 尝试保留原始 URL 中的关键参数 (sid, ka)，它们能降低触发验证的概率
        query_part = ""
        if "?" in url:
            query_part = url.split("?")[1]
            # 只保留对 Boss 有用的参数
            important_params = ["sid", "ka", "lid", "expectId"]
            filtered_params = []
            for p in query_part.split("&"):
                if any(p.startswith(ip + "=") for ip in important_params):
                    filtered_params.append(p)
            query_part = "?" + "&".join(filtered_params) if filtered_params else ""

        # 匹配 Job ID (通常是 16-24 位的 base64 字符串，可能包含 ~~)
        # 移动端格式: m.bosszhipin.com/zhaopin/ID/ 或 m.bosszhipin.com/job_detail/ID.html
        # PC端格式: www.zhipin.com/job_detail/ID.html
        
        job_id_match = re.search(r'/(?:zhaopin|job_detail|jobs)/([a-zA-Z0-9\-_~]+)', url)
        if job_id_match:
            job_id = job_id_match.group(1).replace(".html", "")
            # 过滤掉非 Job ID 的路径 (如 'search', 'list' 等)
            if job_id not in ["search", "list", "index", "web", "geek", "lp"]:
                # 拼接成稳定的 PC 端详情页链接，并带上原始参数
                return f"https://www.zhipin.com/job_detail/{job_id}.html{query_part}"
        
        # 如果没匹配到 ID，至少把域名换成 www
        return url.replace("m.bosszhipin.com", "www.zhipin.com")

    # 2. 其他网站的通用清理 (去掉多余的 tracking 参数，但保留 Boss 的)
    tracking_params = ["sid", "reference", "code", "from", "source", "ka"]
    # 对于非 Boss 网站，可以清理这些参数
    for param in tracking_params:
        url = re.sub(f'[?&]{param}=[^&]*', '', url)
        
    return url

def save_jobs_to_json(jobs: List[Any], filename: str = "jobs.json"):
    """保存采集到的职位到 JSON 文件 (按照要求的输出格式)"""
    data = []
    for job in jobs:
        data.append({
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "salary": job.salary,
            "tech_tags": job.tech_tags,
            "requirements": job.requirements,
            "source": job.source,
            "job_url": job.job_url
        })
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"\n--- 任务完成: 已保存 {len(data)} 条职位信息至 {filename} ---")

def validate_api_keys() -> List[str]:
    """检查必要的 API Key 是否已配置"""
    required_keys = ["OPENAI_API_KEY", "TAVILY_API_KEY", "FIRECRAWL_API_KEY"]
    return [key for key in required_keys if not os.getenv(key)]

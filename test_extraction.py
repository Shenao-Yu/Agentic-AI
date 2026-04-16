import os
import sys
from dotenv import load_dotenv
from typing import List

# 添加当前目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents import process_url_node
from models import AgentState, SearchResult
from utils import validate_api_keys

# 加载环境变量
load_dotenv()

def test_urls(urls: List[str]):
    """测试指定的 URL 列表，验证判定和提取逻辑"""
    
    # 验证 API Key
    missing_keys = validate_api_keys()
    if missing_keys:
        print(f"错误: 缺少必要的 API Key: {missing_keys}")
        return

    # 构造初始测试状态
    state: AgentState = {
        "target_sites": [],
        "queries": [],
        "query_idx": 0,
        "search_results": [
            # 模拟一个搜索结果摘要，用于触发兜底逻辑测试
            SearchResult(
                url=urls[0],
                title="AI实习生/Agent算法工程师招聘",
                content="【校招/实习】大模型应用开发实习生，公司：某互联网大厂。要求熟悉 LLM, RAG, Agent。薪资 400/天。"
            )
        ],
        "pending_urls": urls,
        "collected_jobs": [],
        "seen_urls": set(),
        "collected_count": 0,
        "target_count": len(urls),
        "current_iteration": 0,
        "max_iterations": 1,
        "feedback_analysis": "测试模式：直接验证指定 URL"
    }

    print("="*50)
    print(f"   AI Engineer 岗位提取测试 (共 {len(urls)} 个链接)")
    print("="*50)

    # 直接运行处理节点
    result = process_url_node(state)

    print("\n" + "="*50)
    print(f"   测试结果汇总")
    print("="*50)
    print(f"输入链接数: {len(urls)}")
    print(f"成功判定并提取数: {len(result['collected_jobs'])}")
    
    if result["collected_jobs"]:
        print("\n[成功提取的岗位详情]:")
        for i, job in enumerate(result["collected_jobs"]):
            print(f"\n{i+1}. {job.title} @ {job.company}")
            print(f"   地点: {job.location} | 薪资: {job.salary}")
            print(f"   技术标签: {', '.join(job.tech_tags)}")
            print(f"   判定依据 (Reasoning): {job.reasoning}")
            print(f"   核心要求: {job.requirements}")
            print(f"   URL: {job.job_url}")
            print("-" * 30)
    else:
        print("\n[警告]: 未能从提供的链接中提取到符合条件的岗位。")
        print("请检查：1. 链接是否为详情页；2. 网页抓取是否成功；3. 判定逻辑是否匹配（大模型关键词 2 个以上 + 校招特征）。")

if __name__ == "__main__":
    # 你可以在这里修改或增加想要测试的 URL
    test_list = [
    #   "https://www.zhipin.com/job_detail/b374f12683f155e90nd43Nq9EFNS.html?pk=cpc_job_index_shanghai&ka=rcmd_list_job_0&lid=d13652fe-1cc1-4104-b847-e8e7b8ce181b.f1:common.eyJzZXNzaW9uSWQiOiI0OWQ4ODI2Ni0zOTk4LTQ5NTAtOTY5OC05NDYxYTMxZTRkZDkiLCJyY2RCelR5cGUiOiJmMV9ncmNkIn0.1&sessionId=49d88266-3998-4950-9698-9461a31e4dd9"
        # "https://www.nowcoder.com/jobs/detail/417822?deliverSource=21&pageSource=5021&channel=mainSiteSearch" 
        "https://xiaoyuan.zhaopin.com/job/CC134743140J40831229307?refcode=4430&srccode=443001&jobSourceType=2&actionid=da650f30-ec8e-4e78-9372-0b293d148a64", # 示例 Boss 链接
    ]
    
    # 如果通过命令行传入参数，则使用命令行参数
    if len(sys.argv) > 1:
        test_list = sys.argv[1:]
    
    test_urls(test_list)

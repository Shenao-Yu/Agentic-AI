import os
from dotenv import load_dotenv
from graph import build_graph
from models import AgentState
from utils import save_jobs_to_json, validate_api_keys

# 加载环境变量
load_dotenv()

def main():
    # 验证 API Key
    missing_keys = validate_api_keys()
    if missing_keys:
        print(f"错误: 缺少必要的 API Key: {missing_keys}")
        print("请在 .env 文件中进行配置。")
        return

    # 初始化状态
    initial_state = {
        "target_sites": [],
        "queries": [],
        "query_idx": 0,
        "search_results": [],
        "pending_urls": [],
        "collected_jobs": [],
        "seen_urls": set(),
        "collected_count": 0,
        "target_count": 50,    # 目标 50 个岗位
        "current_iteration": 0,
        "max_iterations": 30,  # 增加最大迭代次数，允许扩大范围搜索
        "feedback_analysis": "开始首次搜寻任务。",
        "no_link_rounds": 0
    }

    # 构建并运行图
    app = build_graph()
    
    print("="*50)
    print("   AI Engineer 岗位自动化搜寻系统 (ReAct 版)")
    print("="*50)
    
    final_state = app.invoke(initial_state)
    
    # 保存结果
    if final_state["collected_jobs"]:
        save_jobs_to_json(final_state["collected_jobs"])
        
        print(f"\n[预览前 {len(final_state['collected_jobs'])} 个岗位]:")
        for i, job in enumerate(final_state["collected_jobs"]):
            print(f"{i+1}. {job.title} | {job.company} | {job.location}")
            print(f"   薪资: {job.salary}")
            print(f"   技术栈: {', '.join(job.tech_tags)}")
            print(f"   链接: {job.job_url}")
            print("-" * 30)
    else:
        print("\n[System]: 未搜寻到符合条件的岗位，请检查搜索策略或 API 配置。")

if __name__ == "__main__":
    main()

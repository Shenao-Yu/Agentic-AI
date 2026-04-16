from langgraph.graph import StateGraph, END
from models import AgentState
from agents import planner_agent, browser_agent, url_filter_node, process_url_node

def should_continue(state: AgentState) -> str:
    """决定是继续搜索、重新规划还是结束"""
    
    # 1. 达到目标数量
    if state["collected_count"] >= state["target_count"]:
        print(f"\n[System]: 已达到目标数量 ({state['collected_count']}/{state['target_count']})，任务完成。")
        return END
    
    # 2. 达到最大迭代次数
    if state["current_iteration"] >= state["max_iterations"]:
        print(f"\n[System]: 已达到最大迭代次数 ({state['current_iteration']})，停止搜索。")
        return END
        
    # 3. 如果当前关键词还没搜完，继续搜下一个词
    if state["query_idx"] < len(state["queries"]):
        return "browser"
    else:
        # 4. 当前批次词用完了，但数量还没够，回 planner 重新规划
        print(f"\n[System]: 当前批次关键词已搜完，但岗位数不足，触发重新规划...")
        return "planner"

def build_graph():
    """构建优化后的 AI Engineer 岗位搜寻系统 (包含链接嗅探过滤)"""
    workflow = StateGraph(AgentState)
    
    # 添加节点
    workflow.add_node("planner", planner_agent)
    workflow.add_node("browser", browser_agent)
    workflow.add_node("filter", url_filter_node)
    workflow.add_node("processor", process_url_node)
    
    # 设置入口
    workflow.set_entry_point("planner")
    
    # 设置边
    workflow.add_edge("planner", "browser")
    workflow.add_edge("browser", "filter")
    workflow.add_edge("filter", "processor")
    
    # 条件跳转
    workflow.add_conditional_edges(
        "processor",
        should_continue,
        {
            "browser": "browser",
            "planner": "planner",
            END: END
        }
    )
    
    return workflow.compile()

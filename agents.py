import os
from typing import List, Dict, Any, Optional, Set
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from models import AgentState, JobInfo, SearchResult, EvaluationResult, UrlFilterResult, ExtractionResult
from tools import search_tool, scraper_tool
from utils import normalize_url
from pydantic import BaseModel, Field

# Initialize LLM with Qwen/DashScope support
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL_NAME", "gpt-4o"),
    openai_api_base=os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1"),
    temperature=0
)

# --- Structured Outputs ---

class PlannerAction(BaseModel):
    reasoning: str = Field(description="思考过程 (Thought): 分析当前进度和反馈，决定下一步行动")
    queries: List[str] = Field(description="构造的极度精准搜索 Query 列表 (每个网站一个 Query)")

# --- Agent Nodes ---

def planner_agent(state: AgentState) -> Dict[str, Any]:
    """规划师 (Planner Agent): 负责关键词生成与搜索范围动态调整"""
    
    # 定义核心技术字段
    tech_keywords = ["大模型", "应用开发", "ai", "agent", "RAG", "Infra", "LLM", "算法工程师"]
    
    # 检测进度
    feedback = state.get('feedback_analysis', '')
    collected = state['collected_count']
    target = state['target_count']
    no_link_rounds = state.get("no_link_rounds", 0)
    
    # 动态调整策略指令（分层约束）
    expansion_instruction = ""
    if no_link_rounds >= 6:
        expansion_instruction = (
            "你已连续多轮未获得有效链接，进入【二级降级策略】。\n"
            "1. 进一步放宽关键词：加入 Python 开发 + LangChain、Java + LLM 应用、全栈工程师 + Next.js。\n"
            "2. 不再只搜岗位，改为“AI 初创公司/AI 创业公司 + 校招/实习 + 招聘”，再根据公司名反查岗位。"
        )
    elif no_link_rounds >= 3:
        expansion_instruction = (
            "你已连续 3 轮未获得有效链接，进入【一级扩展策略】。\n"
            "1. 增加网站：前程无忧(51job.com)、猎聘(liepin.com)、中国公共招聘网(chinajob.gov.cn)、知名企业校招官网。\n"
            "2. 放宽关键词：机器学习、生成式AI、智能体、AI算法工程师、机器学习工程师、数据算法专家、后端开发工程师(AI方向)。"
        )
    elif collected < target * 0.3: # 进度低于 30%
        expansion_instruction = "当前进度缓慢，请尝试扩大搜索范围，并减少关键词约束（优先单技术词 + 校招/实习）。"
    elif collected < target: # 进度在 30%-100% 之间
        expansion_instruction = "目前已有一定收获，请继续在牛客、智联等高转化率网站深挖，或尝试不同的技术词组合。"

    prompt = f"""
    你是一个资深的 AI Engineer 岗位自动化搜寻系统的规划师。你的核心使命是自主规划搜索路径，达成收集 {target} 个岗位的目标。
    
    当前状态:
    - 已收集岗位数: {collected} / {target}
    - 当前迭代次数: {state['current_iteration']}
    - 连续无有效链接轮次: {no_link_rounds}
    - 上一次反馈分析: {feedback}
    
    {expansion_instruction}
    
    任务目标:
    1. 构造 6 个高价值搜索 Query（默认）。
    2. 正常阶段优先覆盖: 牛客网 (nowcoder.com), 智联招聘 (zhaopin.com), 应届生求职网 (yingjiesheng.com)。
    3. 扩展阶段可加入: 前程无忧(51job.com), 猎聘(liepin.com), 中国公共招聘网(chinajob.gov.cn), 企业校招官网。
    
    Query 构造要求:
    - 每个 Query 针对一个网站或一个公司线索。
    - 示例: "site:liepin.com 机器学习工程师 校招"
    - 示例: "AI 初创公司 校招 招聘"
    - 确保 Query 包含角色或技术词 + 身份词（校招/实习/2025届/2026届）。
    
    请按照 ReAct 范式进行思考，并输出 Action。
    ### 思考模版 (ReAct)：
    Thought: 
    1. 分析进度：目前还差多少个？
    2. 分析反馈：上一轮为什么失败？是否遇到了反爬？
    3. 调整方向：是继续深入当前网站，还是需要切换站点或泛化关键词？
    Action: 输出符合上述要求的 JSON 格式 QueryList。
    """
    
    structured_planner = llm.with_structured_output(PlannerAction)
    action = structured_planner.invoke([SystemMessage(content=prompt)])
    
    # 强制确保 Query 均匀分布
    print(f"\n[Planner Thought]: {action.reasoning}")
    
    return {
        "queries": action.queries, # 直接使用 LLM 生成的精准 Query 列表
        "query_idx": 0,
        "current_iteration": state["current_iteration"] + 1
    }

def browser_agent(state: AgentState) -> Dict[str, Any]:
    """搜索专家 (Browser Agent): 执行单个精准搜索并获取少量结果 (max_results=3)"""
    
    if state["query_idx"] >= len(state["queries"]):
        return {"search_results": []}
        
    query = state["queries"][state["query_idx"]]
    print(f"\n[Browser Agent]: 正在执行精准搜索 ({state['query_idx']+1}/{len(state['queries'])}) -> '{query}'")
    
    try:
        # 限制单次结果数量为 3，降低反爬压力
        results = search_tool.search_jobs(query, max_results=3)
        # 过滤已见过的 URL
        new_results = [r for r in results if r.url not in state["seen_urls"]]
        print(f"[Browser Agent]: 发现 {len(new_results)} 个新链接")
        
        return {
            "search_results": new_results,
            "seen_urls": set([r.url for r in results]),
            "query_idx": state["query_idx"] + 1
        }
    except Exception as e:
        print(f"[Browser Agent Error]: {e}")
        return {"query_idx": state["query_idx"] + 1, "search_results": []}

def url_filter_node(state: AgentState) -> Dict[str, Any]:
    """链接嗅探器 (URL Filter Node): 在抓取前评估链接价值"""
    
    if not state.get("search_results"):
        return {
            "pending_urls": [],
            "no_link_rounds": state.get("no_link_rounds", 0) + 1
        }
        
    print(f"\n[URL Filter]: 正在评估 {len(state['search_results'])} 个链接的潜在价值...")
    
    results_str = "\n".join([f"- URL: {r.url}\n  Title: {r.title}\n  Summary: {r.content[:200]}" for r in state["search_results"]])
    
    prompt = f"""
    你是一个高效的链接过滤助手。以下是 Tavily 搜索返回的职位搜索结果列表。
    
    你的任务是判断哪些链接最像是真实的“招聘职位详情页”，而不是“网站入口”、“职位列表页”或“无关文章”。
    
    标准：
    1. 标题或摘要包含具体的职位名称和公司名。
    2. 摘要中提到具体的技能要求、薪资或“职位描述”。
    3. 过滤掉：首页 (index), 搜索结果页 (search), 列表页 (jobs), 登录页 (login)。
    
    搜索结果列表：
    {results_str}
    
    请输出你认为值得进一步调用昂贵的爬虫工具进行深度抓取的 URL 列表。
    """
    
    structured_filter = llm.with_structured_output(UrlFilterResult)
    filter_res = structured_filter.invoke([SystemMessage(content=prompt)])
    
    # 建立一个从规范化路径到完整原始 URL 的映射，防止 LLM 丢弃关键参数
    url_map = {normalize_url(r.url): r.url for r in state["search_results"]}
    
    normalized_urls = []
    for url in filter_res.urls_to_scrape:
        norm_url = normalize_url(url)
        # 优先使用带参数的原始 URL
        original_url = url_map.get(norm_url, url)
        normalized_urls.append(normalize_url(original_url))
    
    print(f"[URL Filter]: 评估完成。从 {len(state['search_results'])} 个链接中筛选出 {len(normalized_urls)} 个高价值链接。")
    print(f"[URL Filter Reasoning]: {filter_res.reasoning}")
    
    return {
        "pending_urls": normalized_urls,
        "no_link_rounds": 0 if normalized_urls else state.get("no_link_rounds", 0) + 1
    }

def is_search_page(url: str) -> bool:
    """判定 URL 是否为搜索列表页"""
    search_patterns = [
        "query=", "search", "list", "jobs?city", "web/geek/jobs",
        "city-", "/zhaopin/", "/jobs/", "zp", "l_sh"
    ]
    # 如果是具体的 .html 结尾通常是详情页，但 liepin 的列表页也有可能不带 .html
    # 详情页通常包含具体的职位 ID
    is_list = any(p in url.lower() for p in search_patterns)
    if ".html" in url.lower() and "job" in url.lower():
        # 带有 .html 且包含 job 的通常是详情页，即使匹配到了 list 关键词也可能是详情
        return False
    return is_list

def process_url_node(state: AgentState) -> Dict[str, Any]:
    """详情页处理专家: 抓取、评估并提取结构化信息 (回归最简稳定流)"""
    
    new_jobs = []
    
    # 将 pending_urls 转换为待处理列表
    urls_to_process = list(state["pending_urls"])
    processed_urls = set()
    
    print(f"[Queue]: 开始处理 {len(urls_to_process)} 个待抓取链接...")

    while urls_to_process:
        if state["collected_count"] + len(new_jobs) >= state["target_count"]:
            break
            
        url = urls_to_process.pop(0)
        if url in processed_urls:
            continue
        processed_urls.add(url)
        
        # 1. 深度链接预处理：如果是搜索页，先提取链接
        if is_search_page(url):
            detail_urls = scraper_tool.extract_links_from_search_page(url)
            if detail_urls:
                normalized_detail_urls = [normalize_url(u) for u in detail_urls]
                print(f"[Link Extractor]: 从列表页提取出 {len(normalized_detail_urls)} 个子链接。")
                urls_to_process.extend(normalized_detail_urls)
                continue 
        
        print(f"\n--- 正在深度抓取: {url} ---")
        
        # 使用通用的抓取逻辑
        markdown_content = scraper_tool.scrape_jd(url)
        
        # 简单清洗：去除多余的空行和空白字符，防止输入过大导致 LLM 输出异常
        if markdown_content:
            markdown_content = "\n".join([line.strip() for line in markdown_content.split("\n") if line.strip()])
        
        if not markdown_content or len(markdown_content) < 200:
            print(f"[Scraper]: 内容获取失败或过短，跳过: {url}")
            continue
            
        # 智能筛选逻辑
        eval_prompt = f"""
        你是一个资深 AI 架构师。请分析以下 Job Description (JD)，判定其是否符合“大模型相关岗位”且属于“校招/实习”范畴。
        
        JD 内容:
        {markdown_content[:3000]}
        
        判定规则：
        1. 大模型相关判定：出现 [算法工程师、大模型、人工智能、AI、agent、应用开发、infra、agent语言模型、LLM、RAG、深度学习] 中的 2 个或以上。
        2. 校招/实习判定：包含 [实习生、校招、校园招聘、应届生、2025届、2026届] 或包含实习薪资特征（如 xxx/天）。
        
        请给出你的判定结果和推理理由。
        """
        
        try:
            eval_llm = llm.with_structured_output(EvaluationResult)
            eval_res = eval_llm.invoke([SystemMessage(content=eval_prompt)])
        except Exception as e:
            print(f"[Evaluator Error]: LLM 返回结果解析失败 (可能由于内容过长或格式错误): {e}")
            continue
        
        if eval_res.is_ai_engineer and eval_res.is_intern_or_new_grad:
            print(f"[Evaluator]: 符合! 推理: {eval_res.reasoning}")
            
            try:
                extract_prompt = f"请从以下 JD 中提取结构化信息：\n{markdown_content[:3000]}"
                extract_llm = llm.with_structured_output(ExtractionResult)
                ext_res = extract_llm.invoke([SystemMessage(content=extract_prompt)])
                
                job = JobInfo(
                    title=ext_res.title,
                    company=ext_res.company,
                    location=ext_res.location,
                    salary=ext_res.salary,
                    tech_tags=ext_res.tech_tags,
                    requirements=ext_res.requirements,
                    source=ext_res.source or "未知",
                    job_url=normalize_url(url),
                    is_ai_engineer=True,
                    is_intern_or_new_grad=True,
                    reasoning=eval_res.reasoning
                )
                new_jobs.append(job)
                print(f"[Extraction]: 已提取 -> {job.title} @ {job.company}")
            except Exception as e:
                print(f"[Extraction Error]: 结构化提取失败: {e}")
                continue
        else:
            print(f"[Evaluator]: 不符合。原因: {eval_res.reasoning}")

    if new_jobs:
        feedback = f"本轮成功采集 {len(new_jobs)} 个岗位。过滤逻辑有效。"
    else:
        feedback = "本轮未发现符合条件的岗位。可能链接过滤过于严格，或搜索 Query 需要调整。"

    return {
        "collected_jobs": new_jobs,
        "collected_count": state["collected_count"] + len(new_jobs),
        "feedback_analysis": f"{feedback} 连续无有效链接轮次: {state.get('no_link_rounds', 0)}",
        "pending_urls": [],
        "search_results": [] # 任务完成后清空搜索结果
    }

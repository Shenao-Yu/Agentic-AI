from typing import List, TypedDict, Annotated, Optional, Set, Dict, Any
from pydantic import BaseModel, Field
import operator

class UrlFilterResult(BaseModel):
    urls_to_scrape: List[str] = Field(description="经过评估后，认为极有可能是招聘详情页且值得抓取的 URL 列表")
    reasoning: str = Field(description="过滤逻辑的简要说明")

class ExtractionResult(BaseModel):
    title: str = Field(description="职位名称")
    company: str = Field(description="公司名称")
    location: Optional[str] = Field(description="工作地点")
    salary: Optional[str] = Field(description="薪资范围")
    tech_tags: List[str] = Field(description="技术关键词 (如 LLM/CV/NLP/推荐系统)")
    requirements: str = Field(description="岗位核心技能摘要 (50-100字)")
    source: str = Field(description="招聘网站来源")

class JobInfo(BaseModel):
    """要求的输出格式: <title:职位名称>,<company:公司名称>,<location:工作地点>,<salary:薪资范围>,<tech_tags:技术关键词>,<requirements:岗位核心技能摘要>,<source:招聘网站>,<job_url:岗位链接>"""
    title: str = Field(description="职位名称")
    company: str = Field(description="公司名称")
    location: Optional[str] = Field(description="工作地点")
    salary: Optional[str] = Field(description="薪资范围")
    tech_tags: List[str] = Field(description="技术关键词 (如 LLM/CV/NLP/推荐系统)")
    requirements: str = Field(description="岗位核心技能摘要")
    source: str = Field(description="招聘网站 (如 Boss直聘, 拉勾, 猎聘等)")
    job_url: str = Field(description="岗位链接")
    
    # Internal fields for filtering
    is_ai_engineer: bool = Field(description="是否符合 AI Engineer 岗位")
    is_intern_or_new_grad: bool = Field(description="是否属于校招或实习范畴")
    reasoning: str = Field(description="筛选判定的推理过程")

class EvaluationResult(BaseModel):
    is_ai_engineer: bool = Field(description="是否符合 AI Engineer 岗位")
    is_intern_or_new_grad: bool = Field(description="是否属于校招或实习 (2025/2026届)")
    reasoning: str = Field(description="评价该岗位的理由，包括核心技能判定")
    target_job_title: Optional[str] = Field(description="如果是从包含多个岗位的摘要中判定，请指明匹配的具体岗位名称")
    target_company: Optional[str] = Field(description="如果是从包含多个岗位的摘要中判定，请指明匹配的具体公司名称")

class SearchResult(BaseModel):
    """Tavily 搜索结果的结构"""
    url: str
    title: str
    content: str  # 摘要内容

class AgentState(TypedDict):
    """系统的有状态管理"""
    # 目标招聘网站列表
    target_sites: List[str]
    # 当前待搜索的关键词
    queries: List[str]
    # 关键词索引
    query_idx: int
    # 待过滤的搜索结果 (包含标题和摘要)
    search_results: List[SearchResult]
    # 经过过滤后，确定值得抓取的 URL
    pending_urls: List[str]
    # 已处理并成功收集的职位 (Annotated operator.add 会自动累加 List)
    collected_jobs: Annotated[List[JobInfo], operator.add]
    # 已见过的 URL，用于去重
    seen_urls: Annotated[Set[str], operator.or_]
    # 当前收集总数
    collected_count: int
    # 目标总数
    target_count: int
    # 当前迭代次数
    current_iteration: int
    # 最大迭代次数
    max_iterations: int
    # 反馈信息，用于 ReAct 范式的 Reason 环节
    feedback_analysis: str
    # 连续无有效链接轮次（用于分层降级搜索策略）
    no_link_rounds: int

#### demo该项目基于 LangGraph 构建了一个高度自动化的、具备自我演进能力的 多智能体协作流，它可以自动帮助用户搜索、筛选、整理岗位信息。

### 1. 使用的 Agent 范式：ReAct + Stateful Graph
    系统并非简单的线性脚本，而是结合了 ReAct (Reasoning and Acting) 范式与 有状态图 (Stateful Graph) 架构：

- ReAct 范式 ：在 planner_agent 中表现最为明显。Planner 不仅仅输出搜索词，它还包含一个 reasoning （思考）字段。它会分析当前的采集进度（如：已收集 8/50），根据反馈（如：Boss直聘反爬严重）进行推理，然后决定“Action”（如：切换到牛客网并放宽关键词）。
- 分层降级策略 ：系统实现了一套自动化的 策略降级 逻辑。当连续 3 次或 6 次搜不到结果时，Agent 会自主决定进入“紧急模式”，通过放宽技术栈要求和“公司反查岗位”等非常规手段来达成目标。
### 2. Agent 调度机制
    调度核心位于 graph.py ，通过 LangGraph 的状态机 进行精准控制：
1. 节点定义 (Nodes) ：
   - planner : 任务规划，负责生成 Query。
   - browser : 搜寻执行，获取 URL。
   - filter : 链接嗅探，通过摘要过滤无效链接。
   - processor : 详情页处理，负责抓取、评估、提取。
1. 有状态传递 (State Management) ：
   - 所有 Agent 共享一个 AgentState 对象。这意味着 processor 发现的困难（反爬、无果）会通过 feedback_analysis 实时传递回 planner ，形成 闭环反馈 。
2. 条件路由 (Conditional Routing) ：
   - 在 graph.py:L14-L26 中， should_continue 函数充当调度中心。它会根据 collected_count （是否满 50 条）和 current_iteration （是否达到迭代上限）来决定是返回 planner 重新规划，还是直接结束流程。
### 3. 调用的核心工具 (Tools)
系统集成了两套高效的第三方工具链，在 tools.py 中定义：

- Tavily AI (SearchTool) ：
  - 用途 ：不仅用于搜索 URL，还用于获取页面的 Content Snippet（摘要） 。
  - 高级功能 ：在详情页抓取失败时，系统会利用 Tavily 搜索 URL 本身来获取“快照摘要”作为兜底输入。
- Firecrawl (ScraperTool) ：
  - 用途 ：深度抓取。它能将复杂的招聘网页直接转换为干净的 Markdown 。
  - 自愈功能 ：在 tools.py:L94-L112 中，当识别到列表页时，它会调用 crawl 模式自动提取深层的详情页链接。
- LLM Structured Output (Internal Tool) ：
  - 系统大量使用了 llm.with_structured_output 。这实际上是将大模型当作一个高精度的解析工具 ，用于 Pydantic 模型的验证，确保最终输出的 jobs.json 格式绝对统一。

 ### 优化点：
1. 当搜索到的岗位数据量不足50时agent可自主继续检索：
  系统通过 LangGraph 的有状态循环 (Stateful Loop) 实现：

- 状态判定 ：在 graph.py:L14-L26 的 should_continue 函数中，系统会实时检查 collected_count 。
- 自动回溯 ：如果当前已采集的岗位数不足 50（ target_count ），且未达到最大迭代次数（ max_iterations ），工作流会自动将控制权交还给 planner 节点。
- 闭环反馈 ： planner 会根据上一轮的 feedback_analysis （反馈分析）重新规划，生成一批全新的 Query 进入下一轮搜寻。
2.大模型可自动从JD中抽取技术栈标签：
利用了 LLM 的 结构化输出 (Structured Output) 能力：

- 定义模型 ：在 agents.py:L40-L48 中定义了 ExtractionResult Pydantic 模型，其中包含 tech_tags: List[str] 字段。
- 语义提取 ：在 agents.py:L242-L245 中，系统将抓取到的 Markdown 全文交给大模型。大模型会基于其预训练知识，自动识别并从非结构化文本中提取出如 PyTorch 、 LLM 、 RAG 等技术关键词，并封装进 JSON 格式返回。

3.该多agent工作流可实现自主优化关键词：

- 动态扩放 ：在 agents.py:L35-L41 中，如果进度低于 30%，Planner 会收到指令主动 减少关键词约束 （如去掉复杂的后缀，只留核心词）。
- 策略降级 ：如果连续 6 轮无果，Planner 会自动切换关键词方向，从“算法工程师”降级为 Python + LangChain 或 Java + LLM 等更宽泛的组合，以确保能搜到岗位。

4.多网站切换策略，一个网站失败后自动切换另外一个：


- 多网站并行规划 ： planner_agent 每次会生成 4-6 个 Query，并均匀分配给不同的站点（如 site:nowcoder.com, site:zhaopin.com）。
- 自动切换 ：当某个站点（如 Boss直聘）因为反爬导致 process_url_node 频繁跳过时， no_link_rounds （连续失败计数）会累加。一旦达到阈值，Planner 就会在下一轮 Action 中 彻底更换目标网站 （如转向猎聘、拉勾或实习僧）。

5.自动生成岗位技能画像，LLM可自主提炼岗位的核心技能要求：

- 画像提炼 ：在 agents.py:L46 的 ExtractionResult 模型中包含 requirements 字段，描述为“岗位核心技能摘要 (50-100字)”。
- 模型生成 ：大模型在提取信息时，会深度阅读 JD 全文，将繁杂的岗位描述浓缩为一段精炼的“技能画像”，并最终保存到 jobs.json 的 requirements 字段中。
# AI Engineer Job Search Agent

这是一个基于 **LangGraph** 和 **Multi-Agent** 协作架构的 AI Engineer 岗位自动化搜寻系统。

## 🚀 核心功能

- **多智能体协作**：采用 Planner, Browser, Evaluator, Extraction 四个 Agent 协同工作。
- **ReAct 范式**：Planner 具备自我推理能力，根据搜索反馈动态调整策略。
- **自动降级扩搜**：当高精准岗位不足时，自动放宽关键词并引入更多招聘平台（牛客、智联、应届生求职网、猎聘、前程无忧等）。
- **智能语义筛选**：基于 LLM 判定 JD 是否符合“大模型相关”及“校招/实习”标准。
- **结构化输出**：自动提取职位、公司、技术栈、薪资及岗位要求。

## 🛠️ 技术栈

- **框架**: LangGraph, LangChain
- **模型**: GPT-4o / Qwen-Plus (OpenAI 兼容接口)
- **搜索**: Tavily AI
- **抓取**: Firecrawl

## 📦 安装与运行

1. **环境准备**:
   ```bash
   conda activate TraeAI-4
   # 或
   pip install -r requirements.txt
   ```

2. **配置 API Key**:
   复制 `.env.example` 为 `.env` 并填写你的 Key：
   - `OPENAI_API_KEY` (或阿里千问 Key)
   - `TAVILY_API_KEY`
   - `FIRECRAWL_API_KEY`

3. **运行搜寻**:
   ```bash
   python main.py
   ```

## 📄 输出格式

搜寻结果将保存为 `jobs.json`，格式如下：
```json
{
  "title": "AI 算法实习生",
  "company": "字节跳动",
  "location": "北京",
  "salary": "400-500/天",
  "tech_tags": ["LLM", "PyTorch", "RAG"],
  "requirements": "熟悉大模型微调与 RAG 架构...",
  "source": "牛客网",
  "job_url": "..."
}
```

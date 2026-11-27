# TriageFlow — 开源项目维护助手（MVP 骨架）

用 **Jev（System One 快决策）+ LangGraph（Agent 编排）+ LLM Wiki（知识沉淀）** 自动分诊 GitHub Issue。
"交警 + 专家"架构：Jev 做高频分诊/打分，置信度门禁兜底，Agent 编排多步处理，解决的问题沉淀成越用越聪明的知识库。

> 当前为 **mock 模式**：零 key、零外部依赖即可跑通全链路。拿到 Jev key 后改 `.env` 即切真实模型，上层代码零改动。

> 2026-11-27：Actions Demo 已发布到 `huang678910/-`，44 项本地回归测试与 7 个云端验收场景通过，运行证据见 [CLOUD_ACCEPTANCE.md](CLOUD_ACCEPTANCE.md)。GitHub App 与后台尚未开始；真实 Jev 接入暂缓。

## Actions Demo

工作流位于项目根目录的 `.github/workflows/triageflow.yml`，支持新建 Issue 自动触发与手动运行。真实 GitHub REST 请求使用运行时 token，Jev 保持 mock；无确认来源时仅保存草稿，有确认知识且通过门禁才自动回复。

部署准备、标签清单、草稿附件、知识页格式、只读开关与验收步骤见 [ACTIONS_DEMO.md](ACTIONS_DEMO.md)。Actions 仅使用 `data/confirmed_wiki/` 中维护者手动确认的知识页，现有 `data/wiki/` 示例不参与线上回复。

## 快速开始

```bash
# 1. 跑分诊 demo（mock，无需任何 key）
python -m triageflow.main

# 2. 跑评测（对照黄金标注算准确率/门禁分布）
python -m triageflow.eval.run_eval

# 本地回归测试（使用 Python 标准库，无需新增依赖）
python -m unittest discover -s triageflow/tests -v

# 3.（可选）装 langgraph 启用真实图编排；不装则自动降级为等价顺序执行
pip install -r triageflow/requirements.txt
```

## 目录结构

```
triageflow/
├── config.py          # 配置（环境变量，带默认值）
├── main.py            # CLI 入口：端到端 demo
├── actions.py         # Actions 单 Issue 入口与受限写入
├── jev/
│   ├── questions.py   # 三问定义（issue_type/severity/needs_human）
│   ├── client.py      # 统一入口：mock / Netlify / OpenRouter / 官方
│   └── mock.py        # 规则引擎模拟 Jev，返回与真实完全一致的结构
├── triage/
│   ├── schema.py      # Issue / TriageResult / Action
│   └── gate.py        # 置信度三档门禁（项目灵魂）
├── wiki/
│   ├── store.py       # 带 frontmatter 的 markdown 知识页
│   └── compiler.py    # 入库编译 + 命中检索（知识飞轮）
├── agent/
│   ├── graph.py       # LangGraph 编排（含无依赖降级）
│   └── reply.py       # 回复起草
├── github/
│   ├── adapter.py     # 本地 mock 数据源与动作计划
│   └── client.py      # Actions 真实 GitHub REST 请求
├── eval/
│   ├── gold.json      # 黄金标注
│   └── run_eval.py    # 评测脚本
├── tests/             # 门禁、编排、Actions、GitHub 客户端回归测试
└── data/              # sample_issues / wiki / confirmed_wiki / drafts / reports
```

## 置信度三档门禁（核心设计）

| 条件 | 动作 | 说明 |
|---|---|---|
| needs_human ≥ 0.7 | 🔴 转人工 | 安全/数据丢失/情绪，Jev 判需人工 |
| 命中知识库且无需人工 | 🟢 自动回复 | 引用候选知识页；命中后仍执行分诊 |
| 置信度 ≥ 0.8 | 🟢 自动回复 | 高置信 |
| 置信度 ∈ [0.6,0.8) | 🟡 存草稿 | 待维护者确认（半自动模式） |
| 置信度 < 0.6 | 🔴 转人工 | 宁可不答不可乱答 |

上表是本地 CLI 的动作路由。Actions 入口另外执行公开仓库与单 Issue 准入、响应字段校验、bot 评论去重、只读开关和写操作白名单；高置信但无确认来源时降级为草稿。去重范围与限制见使用说明。

普通分诊不会将回复自动编译入库；确认已解决及解法来源的入库流程待设计。现有 `data/wiki/` 中两页是早期模板示例，不能作为真实解决方案或模型效果的证据。评测目前仍为 6 条 mock 样本，含噪声弃权的特殊计分口径。

## 切换到真实 Jev

把 `.env.example` 复制为 `.env`，按注释填一种后端（买 key 后）：

```ini
JEV_MODE=openrouter
JEV_BASE_URL=https://openrouter.ai/api
JEV_API_KEY=sk-or-...
```

然后重跑 `python -m triageflow.eval.run_eval`，对比 mock 与真实 Jev 的分诊差异，回填 PRD 待决问题 Q1（Jev 中文准确率）。

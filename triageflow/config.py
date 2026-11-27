"""全局配置：从环境变量读取，带合理默认值，零配置即可用 mock 跑通。"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except Exception:
    pass

ROOT = Path(__file__).parent

# --- Jev ---
JEV_MODE = os.getenv("JEV_MODE", "mock")          # mock | netlify | openrouter | typesafe
JEV_BASE_URL = os.getenv("JEV_BASE_URL", "").rstrip("/")
JEV_API_KEY = os.getenv("JEV_API_KEY", "")
JEV_PROXY_KEY = os.getenv("JEV_PROXY_KEY", "")
JEV_MODEL = os.getenv("JEV_MODEL", "jev-latest")

# --- GitHub ---
GITHUB_MODE = os.getenv("GITHUB_MODE", "mock")    # mock | real
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

# --- 置信度三档门禁 ---
GATE_AUTO = float(os.getenv("GATE_AUTO", "0.8"))   # >= 自动执行
GATE_DRAFT = float(os.getenv("GATE_DRAFT", "0.6"))  # >= 存草稿待确认；否则转人工

# --- 路径 ---
WIKI_DIR = ROOT / "data" / "wiki"
ACTIONS_WIKI_DIR = ROOT / "data" / "confirmed_wiki"
SAMPLE_ISSUES = ROOT / "data" / "sample_issues.json"
DRAFTS_DIR = ROOT / "data" / "drafts"
REPORTS_DIR = ROOT / "data" / "reports"

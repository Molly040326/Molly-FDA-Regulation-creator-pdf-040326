from __future__ import annotations

import os
import io
import re
import json
import time
import uuid
import shutil
import zipfile
import hashlib
import datetime as dt
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

# Optional imports
try:
    import yaml
except Exception:
    yaml = None  # type: ignore

try:
    import pandas as pd
except Exception:
    pd = None  # type: ignore

try:
    import altair as alt
except Exception:
    alt = None  # type: ignore

try:
    from PIL import Image
except Exception:
    Image = None  # type: ignore

try:
    import pytesseract
except Exception:
    pytesseract = None  # type: ignore

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None  # type: ignore

try:
    from pdf2image import convert_from_path
except Exception:
    convert_from_path = None  # type: ignore

# Provider SDKs (optional)
try:
    from openai import OpenAI
except Exception:
    OpenAI = None  # type: ignore

try:
    from google import genai  # google-genai
except Exception:
    genai = None  # type: ignore

try:
    import anthropic
except Exception:
    anthropic = None  # type: ignore

import requests


# -------------------------
# Constants / Configuration
# -------------------------

APP_TITLE_EN = "Artistic Agentic Flow"
APP_TITLE_ZH = "藝術代理工作流"

ENV_KEYS = {
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",  # alternatively GOOGLE_API_KEY in some setups
    "anthropic": "ANTHROPIC_API_KEY",
    "grok": "GROK_API_KEY",      # alternatively XAI_API_KEY; keep configurable in Settings
}

MODEL_CATALOG = {
    "openai": ["gpt-4o-mini", "gpt-4.1-mini"],
    "gemini": ["gemini-2.5-flash", "gemini-3-flash-preview", "gemini-2.5-flash-lite"],
    "anthropic": [
        # Keep flexible; user can add in Settings. Examples:
        "claude-3-5-sonnet-latest",
        "claude-3-5-haiku-latest",
    ],
    "grok": ["grok-4-fast-reasoning", "grok-3-mini"],
}

MODEL_PROVIDER_HINTS = {}
for p, models in MODEL_CATALOG.items():
    for m in models:
        MODEL_PROVIDER_HINTS[m] = p

DEFAULT_IGNORES = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".cache", ".idea", ".vscode"
}

OCR_LANG_CHOICES = {
    "English (eng)": "eng",
    "Traditional Chinese (chi_tra)": "chi_tra",
    "Simplified Chinese (chi_sim)": "chi_sim",
    "Japanese (jpn)": "jpn",
}

UI_LANG = ["English", "繁體中文"]
THEME_MODES = ["Light", "Dark"]

PAINTER_STYLES = [
    "Monet (Impressionist Mist)",
    "Van Gogh (Impasto Night)",
    "Picasso (Cubist Blocks)",
    "Dali (Surreal Melt)",
    "Klimt (Gilded Ornament)",
    "Hokusai (Ukiyo-e Wave)",
    "Frida Kahlo (Folk Vivid)",
    "Rothko (Color Field)",
    "Pollock (Action Splatter)",
    "Vermeer (Candle Contrast)",
    "Caravaggio (Chiaroscuro Noir)",
    "Turner (Luminous Storm)",
    "Matisse (Cutout Bold)",
    "Rembrandt (Warm Depth)",
    "Magritte (Clean Paradox)",
    "Warhol (Pop Neon)",
    "Basquiat (Neo-Expression)",
    "Georgia O’Keeffe (Desert Bloom)",
    "Edward Hopper (Quiet Urban)",
    "Cyber-Brush (Synthwave Hybrid)",
]

# Minimal style token packs (CSS vars). Keep lightweight for Streamlit.
STYLE_TOKENS = {
    "Monet (Impressionist Mist)": dict(accent="#5DADE2", accent2="#82E0AA", bg="#F7FBFF", panel="#FFFFFF"),
    "Van Gogh (Impasto Night)": dict(accent="#F1C40F", accent2="#2E86C1", bg="#0B1020", panel="#121A33"),
    "Picasso (Cubist Blocks)": dict(accent="#E74C3C", accent2="#3498DB", bg="#F6F6F6", panel="#FFFFFF"),
    "Dali (Surreal Melt)": dict(accent="#8E44AD", accent2="#F39C12", bg="#0E0B12", panel="#161020"),
    "Klimt (Gilded Ornament)": dict(accent="#D4AF37", accent2="#7DCEA0", bg="#111111", panel="#1A1A1A"),
    "Hokusai (Ukiyo-e Wave)": dict(accent="#2E86C1", accent2="#F5B041", bg="#F2FAFF", panel="#FFFFFF"),
    "Frida Kahlo (Folk Vivid)": dict(accent="#E74C3C", accent2="#27AE60", bg="#FFF7F0", panel="#FFFFFF"),
    "Rothko (Color Field)": dict(accent="#B03A2E", accent2="#1F618D", bg="#0F0F10", panel="#161617"),
    "Pollock (Action Splatter)": dict(accent="#AF7AC5", accent2="#F7DC6F", bg="#101215", panel="#171A1F"),
    "Vermeer (Candle Contrast)": dict(accent="#F5CBA7", accent2="#1F618D", bg="#0D0E12", panel="#141623"),
    "Caravaggio (Chiaroscuro Noir)": dict(accent="#E67E22", accent2="#BDC3C7", bg="#050607", panel="#101114"),
    "Turner (Luminous Storm)": dict(accent="#F39C12", accent2="#5DADE2", bg="#0D1117", panel="#121A24"),
    "Matisse (Cutout Bold)": dict(accent="#E74C3C", accent2="#2ECC71", bg="#FCFCFC", panel="#FFFFFF"),
    "Rembrandt (Warm Depth)": dict(accent="#D35400", accent2="#F5CBA7", bg="#0F0B08", panel="#18110C"),
    "Magritte (Clean Paradox)": dict(accent="#34495E", accent2="#E74C3C", bg="#F7F9FB", panel="#FFFFFF"),
    "Warhol (Pop Neon)": dict(accent="#FF2D95", accent2="#00D1FF", bg="#090A0F", panel="#12131A"),
    "Basquiat (Neo-Expression)": dict(accent="#F1C40F", accent2="#E74C3C", bg="#111216", panel="#1A1C22"),
    "Georgia O’Keeffe (Desert Bloom)": dict(accent="#C0392B", accent2="#27AE60", bg="#FFFBF4", panel="#FFFFFF"),
    "Edward Hopper (Quiet Urban)": dict(accent="#2E4053", accent2="#AAB7B8", bg="#0F1216", panel="#171B20"),
    "Cyber-Brush (Synthwave Hybrid)": dict(accent="#7C4DFF", accent2="#00E5FF", bg="#070712", panel="#101027"),
}

I18N = {
    "English": {
        "title": APP_TITLE_EN,
        "nav_dashboard": "Dashboard",
        "nav_agents": "Agents",
        "nav_pipeline": "Pipeline",
        "nav_brain": "Brain",
        "nav_notes": "AI Note Keeper",
        "nav_directory": "Directory & OCR",
        "nav_skill": "Skill Runner",
        "nav_officer": "Officer Tools",
        "nav_settings": "Settings",
        "theme_mode": "Theme",
        "language": "Language",
        "style": "Painter Style",
        "jackpot": "Jackslot",
        "provider_status": "Provider Status",
        "configured_env": "Configured via Environment",
        "missing_key": "Missing key",
        "session_key": "Session key set",
        "key_input": "Enter API key (stored in session only)",
        "clear_session_key": "Clear session key",
        "model": "Model",
        "prompt": "Prompt",
        "input": "Input",
        "output": "Output",
        "run": "Run",
        "approve_next": "Approve as Next Input",
        "edit_output": "Edit output",
        "view": "View",
        "text_view": "Text",
        "markdown_view": "Markdown",
        "render_preview": "Preview",
        "logs": "Logs",
        "export_logs": "Export logs",
        "export_bundle": "Export session bundle",
        "transform_to_md": "Transform to Markdown",
        "tools": "Tools",
        "ai_formatting": "AI Formatting",
        "ai_keywords": "AI Keywords",
        "ai_entities": "AI Entities (20)",
        "ai_chat": "AI Chat",
        "ai_summary": "AI Summary",
        "ai_magic_action": "AI Magic: Action Forge",
        "ai_magic_consistency": "AI Magic: Consistency Guardian",
        "dir_mode": "Directory source",
        "dir_mode_path": "Directory Path (local/container)",
        "dir_mode_zip": "Upload zip (recommended on HF Spaces)",
        "scan_dir": "Scan directory",
        "download_md": "Download Markdown",
        "pdf_ocr": "PDF OCR",
        "pages": "Pages",
        "languages": "OCR Languages",
        "ocr_run": "Run OCR",
        "skill_desc": "Skill description",
        "skill_prompt": "Skill prompt template (optional)",
        "doc_input": "Document input",
        "skill_execute": "Execute skill",
        "skill_composer": "WOW: Skill Composer",
        "skill_qa": "WOW: Skill QA Harness",
        "skill_multipass": "WOW: Skill Multi-Pass Transformer",
        "space_fs_note": "On Hugging Face Spaces, local machine paths are not accessible. Upload a zip instead.",
    },
    "繁體中文": {
        "title": APP_TITLE_ZH,
        "nav_dashboard": "儀表板",
        "nav_agents": "代理（逐步執行）",
        "nav_pipeline": "管線（批次流程）",
        "nav_brain": "大腦（聊天）",
        "nav_notes": "AI 筆記管家",
        "nav_directory": "目錄掃描與 OCR",
        "nav_skill": "技能執行器",
        "nav_officer": "稽核工具",
        "nav_settings": "設定",
        "theme_mode": "主題",
        "language": "語言",
        "style": "畫家風格",
        "jackpot": "隨機抽風格（Jackslot）",
        "provider_status": "供應商狀態",
        "configured_env": "已由環境變數設定",
        "missing_key": "缺少金鑰",
        "session_key": "已設定工作階段金鑰",
        "key_input": "輸入 API 金鑰（僅存於 session）",
        "clear_session_key": "清除 session 金鑰",
        "model": "模型",
        "prompt": "提示詞",
        "input": "輸入",
        "output": "輸出",
        "run": "執行",
        "approve_next": "核准作為下一步輸入",
        "edit_output": "編輯輸出",
        "view": "檢視",
        "text_view": "文字",
        "markdown_view": "Markdown",
        "render_preview": "預覽",
        "logs": "紀錄",
        "export_logs": "匯出紀錄",
        "export_bundle": "匯出工作階段包",
        "transform_to_md": "轉換為 Markdown",
        "tools": "工具",
        "ai_formatting": "AI 格式化",
        "ai_keywords": "AI 關鍵字",
        "ai_entities": "AI 實體（20）",
        "ai_chat": "AI 聊天",
        "ai_summary": "AI 摘要",
        "ai_magic_action": "AI 魔法：行動鍛造",
        "ai_magic_consistency": "AI 魔法：一致性守護",
        "dir_mode": "目錄來源",
        "dir_mode_path": "貼上目錄路徑（本機/容器）",
        "dir_mode_zip": "上傳 zip（HF Spaces 建議）",
        "scan_dir": "掃描目錄",
        "download_md": "下載 Markdown",
        "pdf_ocr": "PDF OCR",
        "pages": "頁數",
        "languages": "OCR 語言",
        "ocr_run": "執行 OCR",
        "skill_desc": "技能描述",
        "skill_prompt": "技能提示模板（可選）",
        "doc_input": "文件輸入",
        "skill_execute": "執行技能",
        "skill_composer": "WOW：技能組裝器",
        "skill_qa": "WOW：技能 QA 測試台",
        "skill_multipass": "WOW：技能多階段轉換",
        "space_fs_note": "在 Hugging Face Spaces 上無法存取你本機電腦的路徑；請改用上傳 zip。",
    },
}


# -------------------------
# Utility / State
# -------------------------

def now_iso() -> str:
    return dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

def stable_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:12]

def ensure_session_defaults() -> None:
    ss = st.session_state
    ss.setdefault("lang", "English")
    ss.setdefault("theme_mode", "Dark")
    ss.setdefault("style", "Cyber-Brush (Synthwave Hybrid)")
    ss.setdefault("jackpot_seed", 0)

    ss.setdefault("session_keys", {})  # provider -> key (session only)
    ss.setdefault("provider_last_error", {})  # provider -> msg
    ss.setdefault("logs", [])  # list of dict
    ss.setdefault("job_queue", 0)

    ss.setdefault("agents_config", None)
    ss.setdefault("agent_chain", [])  # list of step dicts (runtime overrides)
    ss.setdefault("agent_input", "")
    ss.setdefault("agent_outputs", {})  # step_id -> output text
    ss.setdefault("agent_outputs_view", {})  # step_id -> "text"/"markdown"
    ss.setdefault("agent_approved_output", "")  # current handoff text

    ss.setdefault("notes_raw", "")
    ss.setdefault("notes_md", "")
    ss.setdefault("notes_view", "markdown")  # markdown/text
    ss.setdefault("notes_chat_history", [])

    ss.setdefault("dir_workspace_root", os.path.abspath("./workspace"))
    ss.setdefault("dir_scan_root", "")
    ss.setdefault("dir_scan_md", "")
    ss.setdefault("dir_scan_excluded", [])
    ss.setdefault("dir_found_pdfs", [])
    ss.setdefault("ocr_outputs", {})  # pdf_path -> md

    ss.setdefault("skills", [])  # list of skill dicts
    ss.setdefault("active_skill_id", None)

    ss.setdefault("settings_grok_base_url", "https://api.x.ai/v1")  # OpenAI-compatible default for Grok
    ss.setdefault("settings_grok_env_name", ENV_KEYS["grok"])  # allow override to XAI_API_KEY
    ss.setdefault("settings_anthropic_models", MODEL_CATALOG["anthropic"])

def t(key: str) -> str:
    lang = st.session_state.get("lang", "English")
    return I18N.get(lang, I18N["English"]).get(key, key)

def log_event(kind: str, message: str, meta: Optional[dict] = None) -> None:
    meta = meta or {}
    evt = {
        "id": str(uuid.uuid4()),
        "ts": now_iso(),
        "kind": kind,
        "message": message,
        "meta": meta,
    }
    st.session_state.logs.insert(0, evt)

def set_provider_error(provider: str, msg: str) -> None:
    st.session_state.provider_last_error[provider] = msg
    log_event("error", f"{provider}: {msg}", {"provider": provider})

def clear_provider_error(provider: str) -> None:
    if provider in st.session_state.provider_last_error:
        del st.session_state.provider_last_error[provider]

def get_env_key(provider: str) -> Optional[str]:
    if provider == "grok":
        env_name = st.session_state.get("settings_grok_env_name", ENV_KEYS["grok"])
        return os.environ.get(env_name)
    if provider == "gemini":
        return os.environ.get(ENV_KEYS["gemini"]) or os.environ.get("GOOGLE_API_KEY")
    return os.environ.get(ENV_KEYS.get(provider, ""))

def get_effective_key(provider: str) -> Optional[str]:
    env_key = get_env_key(provider)
    if env_key:
        return env_key
    return st.session_state.session_keys.get(provider)

def provider_status(provider: str) -> Tuple[str, str]:
    # returns (level, text)
    key = get_effective_key(provider)
    last_err = st.session_state.provider_last_error.get(provider)
    if key and not last_err:
        return ("ok", t("configured_env") if get_env_key(provider) else t("session_key"))
    if key and last_err:
        return ("warn", last_err)
    return ("bad", t("missing_key"))

def is_hf_spaces() -> bool:
    return bool(os.environ.get("SPACE_ID") or os.environ.get("HF_SPACE_ID") or os.environ.get("SYSTEM") == "spaces")


# -------------------------
# WOW UI Styling
# -------------------------

def inject_css() -> None:
    style = st.session_state.get("style", "Cyber-Brush (Synthwave Hybrid)")
    theme_mode = st.session_state.get("theme_mode", "Dark")
    tokens = STYLE_TOKENS.get(style, STYLE_TOKENS["Cyber-Brush (Synthwave Hybrid)"])

    accent = tokens["accent"]
    accent2 = tokens["accent2"]
    bg = tokens["bg"]
    panel = tokens["panel"]

    # Streamlit theme is limited; we use CSS to simulate a tokenized look.
    # Keep CSS conservative to avoid breaking Streamlit internals.
    base_bg = "#FAFAFB" if theme_mode == "Light" else bg
    base_panel = "#FFFFFF" if theme_mode == "Light" else panel
    base_text = "#111318" if theme_mode == "Light" else "#E9ECF2"
    muted = "#586174" if theme_mode == "Light" else "#A8B0C0"

    css = f"""
    <style>
      :root {{
        --wow-accent: {accent};
        --wow-accent2: {accent2};
        --wow-bg: {base_bg};
        --wow-panel: {base_panel};
        --wow-text: {base_text};
        --wow-muted: {muted};
        --wow-border: rgba(120, 130, 160, 0.25);
      }}

      .stApp {{
        background: radial-gradient(1200px 600px at 20% 0%, rgba(124,77,255,0.14), transparent 60%),
                    radial-gradient(900px 500px at 90% 10%, rgba(0,229,255,0.10), transparent 50%),
                    var(--wow-bg);
        color: var(--wow-text);
      }}

      .block-container {{
        padding-top: 1.2rem;
        padding-bottom: 2.2rem;
      }}

      /* Panels */
      div[data-testid="stVerticalBlockBorderWrapper"] > div {{
        border: 1px solid var(--wow-border);
        background: color-mix(in srgb, var(--wow-panel) 92%, transparent);
        border-radius: 14px;
      }}

      /* Headers */
      h1, h2, h3 {{
        letter-spacing: 0.2px;
      }}

      /* Links */
      a {{
        color: var(--wow-accent2) !important;
      }}

      /* Buttons accent */
      .stButton > button {{
        border-radius: 12px;
        border: 1px solid var(--wow-border);
      }}
      .stButton > button:has(span:contains("Run")) {{
        border-color: color-mix(in srgb, var(--wow-accent) 55%, var(--wow-border));
      }}

      /* Code blocks */
      pre {{
        border-radius: 12px;
        border: 1px solid var(--wow-border);
      }}

      /* Metrics */
      div[data-testid="stMetric"] {{
        border: 1px solid var(--wow-border);
        border-radius: 14px;
        padding: 10px 12px;
        background: color-mix(in srgb, var(--wow-panel) 96%, transparent);
      }}

      /* Small chips */
      .wow-chip {{
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        border: 1px solid var(--wow-border);
        font-size: 12px;
        color: var(--wow-muted);
        margin-right: 6px;
      }}
      .wow-ok {{ color: #14B8A6; border-color: rgba(20,184,166,0.35); }}
      .wow-warn {{ color: #F59E0B; border-color: rgba(245,158,11,0.35); }}
      .wow-bad {{ color: #EF4444; border-color: rgba(239,68,68,0.35); }}

      /* Editor labels */
      label, .stMarkdown, .stTextArea, .stSelectbox {{
        color: var(--wow-text);
      }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


# -------------------------
# Agents YAML
# -------------------------

def default_agents_config() -> dict:
    return {
        "version": "2.0.0",
        "agents": [
            {
                "id": "ingest",
                "name": "Ingest & Normalize",
                "description": "Normalize input into clean markdown with headings and bullet points.",
                "default_model": "gpt-4o-mini",
                "prompt": (
                    "You are a precise technical editor.\n"
                    "Normalize the following content into clean Markdown.\n"
                    "Rules:\n"
                    "- Preserve meaning, do not invent facts.\n"
                    "- Use headings, bullet points, and tables when helpful.\n"
                    "- Keep it concise.\n\n"
                    "CONTENT:\n{{input}}\n"
                ),
                "output_type": "markdown",
            },
            {
                "id": "extract",
                "name": "Extract Key Entities",
                "description": "Extract top entities with context.",
                "default_model": "gemini-2.5-flash",
                "prompt": (
                    "From the content below, extract 20 entities.\n"
                    "Return a Markdown table with columns: Entity | Type | Context snippet | Why it matters | Follow-up question.\n"
                    "CONTENT:\n{{input}}\n"
                ),
                "output_type": "markdown",
            },
            {
                "id": "summary",
                "name": "Executive Summary",
                "description": "Produce an executive summary and action items.",
                "default_model": "claude-3-5-haiku-latest",
                "prompt": (
                    "Write an executive summary in Markdown.\n"
                    "Include sections:\n"
                    "1) TL;DR\n2) Key Points\n3) Action Items\n4) Risks & Unknowns\n\n"
                    "CONTENT:\n{{input}}\n"
                ),
                "output_type": "markdown",
            },
        ],
    }

def load_agents_yaml(path: str = "agents.yaml") -> dict:
    if yaml is None:
        cfg = default_agents_config()
        log_event("warn", "pyyaml not installed; using default agents config.", {"path": path})
        return cfg

    if not os.path.exists(path):
        cfg = default_agents_config()
        log_event("info", "agents.yaml not found; using default agents config.", {"path": path})
        return cfg

    try:
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        if "agents" not in cfg:
            raise ValueError("agents.yaml missing 'agents' key")
        log_event("info", "Loaded agents.yaml", {"path": path, "agent_count": len(cfg.get("agents", []))})
        return cfg
    except Exception as e:
        cfg = default_agents_config()
        set_provider_error("system", f"Failed to load agents.yaml; using defaults. Error: {e}")
        return cfg


# -------------------------
# LLM Calls (Unified)
# -------------------------

@dataclass
class LLMResult:
    text: str
    meta: dict

def infer_provider(model: str) -> str:
    return MODEL_PROVIDER_HINTS.get(model, "openai")

def render_prompt(template: str, input_text: str) -> str:
    return template.replace("{{input}}", input_text)

def llm_call(provider: str, model: str, prompt: str, temperature: float = 0.2) -> LLMResult:
    """
    Provider adapters:
    - openai: OpenAI SDK if available
    - gemini: google-genai SDK if available
    - anthropic: anthropic SDK if available
    - grok: OpenAI-compatible endpoint via requests (default)
    """
    clear_provider_error(provider)

    key = get_effective_key(provider)
    if not key:
        raise RuntimeError(f"{provider} API key not configured")

    t0 = time.time()

    if provider == "openai":
        if OpenAI is None:
            raise RuntimeError("OpenAI SDK not installed (pip install openai)")
        client = OpenAI(api_key=key)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant that outputs exactly what the user requested."},
                {"role": "user", "content": prompt},
            ],
            temperature=temperature,
        )
        text = resp.choices[0].message.content or ""
        meta = {
            "provider": provider,
            "model": model,
            "latency_s": round(time.time() - t0, 3),
            "usage": getattr(resp, "usage", None).model_dump() if getattr(resp, "usage", None) else None,
        }
        return LLMResult(text=text, meta=meta)

    if provider == "gemini":
        if genai is None:
            raise RuntimeError("google-genai SDK not installed (pip install google-genai)")
        client = genai.Client(api_key=key)
        resp = client.models.generate_content(
            model=model,
            contents=prompt,
            config={"temperature": temperature},
        )
        text = getattr(resp, "text", "") or ""
        meta = {
            "provider": provider,
            "model": model,
            "latency_s": round(time.time() - t0, 3),
        }
        return LLMResult(text=text, meta=meta)

    if provider == "anthropic":
        if anthropic is None:
            raise RuntimeError("anthropic SDK not installed (pip install anthropic)")
        client = anthropic.Anthropic(api_key=key)
        msg = client.messages.create(
            model=model,
            max_tokens=2000,
            temperature=temperature,
            system="You are a helpful assistant that outputs exactly what the user requested.",
            messages=[{"role": "user", "content": prompt}],
        )
        # anthropic content is list of blocks
        text = ""
        try:
            text = "".join([blk.text for blk in msg.content if hasattr(blk, "text")])
        except Exception:
            text = str(msg.content)
        meta = {"provider": provider, "model": model, "latency_s": round(time.time() - t0, 3)}
        return LLMResult(text=text, meta=meta)

    if provider == "grok":
        # Default: OpenAI-compatible chat endpoint
        base_url = st.session_state.get("settings_grok_base_url", "https://api.x.ai/v1").rstrip("/")
        url = f"{base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a helpful assistant that outputs exactly what the user requested."},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
        }
        r = requests.post(url, headers=headers, data=json.dumps(payload), timeout=90)
        if r.status_code >= 400:
            raise RuntimeError(f"Grok HTTP {r.status_code}: {r.text[:3000]}")
        data = r.json()
        text = data["choices"][0]["message"]["content"]
        meta = {
            "provider": provider,
            "model": model,
            "latency_s": round(time.time() - t0, 3),
            "usage": data.get("usage"),
            "base_url": base_url,
        }
        return LLMResult(text=text, meta=meta)

    raise RuntimeError(f"Unsupported provider: {provider}")


# -------------------------
# Markdown / Note Utilities
# -------------------------

def highlight_keywords_markdown(md: str, keyword_groups: List[Tuple[str, str]]) -> str:
    """
    keyword_groups: [(keywords_csv, color_hex), ...]
    Simple HTML mark approach for Streamlit rendering.
    """
    out = md
    for kws_csv, color in keyword_groups:
        kws = [k.strip() for k in re.split(r"[,\n]+", kws_csv) if k.strip()]
        for kw in sorted(kws, key=len, reverse=True):
            # Whole-word-ish boundary; safe for CJK as well (will match substring)
            pattern = re.compile(re.escape(kw), re.IGNORECASE)
            out = pattern.sub(lambda m: f"<span style='background:{color}; padding:1px 4px; border-radius:6px;'>{m.group(0)}</span>", out)
    return out

def md_download_button(label: str, filename: str, content: str, mime: str = "text/markdown") -> None:
    st.download_button(
        label=label,
        file_name=filename,
        data=content.encode("utf-8"),
        mime=mime,
        use_container_width=True,
    )

def workspace_paths() -> Tuple[str, str]:
    root = st.session_state.get("dir_workspace_root", os.path.abspath("./workspace"))
    scans = os.path.join(root, "scans")
    ocr = os.path.join(root, "ocr")
    os.makedirs(scans, exist_ok=True)
    os.makedirs(ocr, exist_ok=True)
    return scans, ocr


# -------------------------
# Directory Scan / OCR
# -------------------------

def should_exclude(name: str, ignores: set) -> bool:
    if name.startswith("."):
        return True
    return name in ignores

def scan_directory_to_markdown(root_path: str, ignores: set) -> Tuple[str, List[dict], List[str], List[str]]:
    """
    Returns: (markdown, stats_rows, excluded_paths, pdf_paths)
    """
    excluded: List[str] = []
    pdfs: List[str] = []
    ext_counts: Dict[str, int] = {}
    file_count = 0
    folder_count = 0

    lines = []
    lines.append(f"# Directory Inventory")
    lines.append("")
    lines.append(f"- Root: `{root_path}`")
    lines.append(f"- Scanned at: `{now_iso()}`")
    lines.append("")

    def walk(path: str, depth: int = 0) -> None:
        nonlocal file_count, folder_count
        try:
            entries = sorted(os.listdir(path))
        except Exception as e:
            excluded.append(f"{path} (unreadable: {e})")
            return

        for name in entries:
            if should_exclude(name, ignores):
                excluded.append(os.path.join(path, name))
                continue
            full = os.path.join(path, name)
            prefix = "  " * depth + "- "
            if os.path.isdir(full):
                folder_count += 1
                lines.append(f"{prefix}**{name}/**")
                walk(full, depth + 1)
            else:
                file_count += 1
                ext = os.path.splitext(name)[1].lower() or "(no_ext)"
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
                lines.append(f"{prefix}{name}")
                if ext == ".pdf":
                    pdfs.append(full)

    walk(root_path, 0)

    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Total folders: **{folder_count}**")
    lines.append(f"- Total files: **{file_count}**")
    lines.append("")

    rows = [{"extension": k, "count": v} for k, v in sorted(ext_counts.items(), key=lambda x: (-x[1], x[0]))]
    if rows:
        lines.append("| Extension | Count |")
        lines.append("|---|---:|")
        for r in rows:
            lines.append(f"| `{r['extension']}` | {r['count']} |")
        lines.append("")

    lines.append("## Excluded (hidden/common ignores)")
    lines.append("")
    if excluded:
        for p in excluded[:5000]:
            lines.append(f"- `{p}`")
        if len(excluded) > 5000:
            lines.append(f"- ... truncated, total excluded: {len(excluded)}")
    else:
        lines.append("- (none)")

    return "\n".join(lines), rows, excluded, pdfs

def extract_pdf_text_first_pages(pdf_path: str, pages: int) -> str:
    if PdfReader is None:
        raise RuntimeError("pypdf not installed (pip install pypdf)")
    reader = PdfReader(pdf_path)
    out = []
    for i in range(min(pages, len(reader.pages))):
        try:
            txt = reader.pages[i].extract_text() or ""
        except Exception:
            txt = ""
        out.append(f"## Page {i+1}\n\n{txt.strip()}\n")
    return "\n".join(out).strip()

def ocr_pdf_first_pages(pdf_path: str, pages: int, langs: List[str]) -> str:
    if pytesseract is None or Image is None:
        raise RuntimeError("pytesseract and pillow required for OCR (pip install pytesseract pillow)")
    if convert_from_path is None:
        raise RuntimeError("pdf2image required for OCR rendering (pip install pdf2image)")

    lang = "+".join(langs) if langs else "eng"

    # pdf2image uses poppler under the hood; on some environments poppler is needed.
    # This function will raise if poppler is missing.
    images = convert_from_path(pdf_path, first_page=1, last_page=pages)
    parts = []
    for idx, img in enumerate(images, start=1):
        txt = pytesseract.image_to_string(img, lang=lang)
        parts.append(f"## Page {idx}\n\n{txt.strip()}\n")
    return "\n".join(parts).strip()

def build_pdf_ocr_markdown(pdf_path: str, pages: int, langs: List[str], ocr_text_by_page_md: str, summary: Optional[str] = None) -> str:
    name = os.path.basename(pdf_path)
    header = [
        f"# OCR Result: {name}",
        "",
        f"- Source: `{pdf_path}`",
        f"- Pages processed: **{pages}**",
        f"- OCR languages: `{'+'.join(langs) if langs else 'eng'}`",
        f"- Generated at: `{now_iso()}`",
        "",
    ]
    body = [ocr_text_by_page_md, ""]
    if summary:
        body += ["## Summary", "", summary.strip(), ""]
    return "\n".join(header + body).strip()


# -------------------------
# UI Components
# -------------------------

def ui_header_controls() -> None:
    col1, col2, col3, col4 = st.columns([2.3, 1.0, 1.2, 1.1], vertical_alignment="center")
    with col1:
        st.markdown(f"## {t('title')}")
        st.markdown(
            f"<span class='wow-chip'>v2.0.0</span>"
            f"<span class='wow-chip'>Streamlit</span>"
            f"<span class='wow-chip'>{st.session_state.get('style')}</span>",
            unsafe_allow_html=True,
        )
    with col2:
        st.selectbox(t("theme_mode"), THEME_MODES, key="theme_mode")
        st.selectbox(t("language"), UI_LANG, key="lang")
    with col3:
        st.selectbox(t("style"), PAINTER_STYLES, key="style")
    with col4:
        if st.button(t("jackpot"), use_container_width=True):
            st.session_state.jackpot_seed += 1
            idx = (int(time.time()) + st.session_state.jackpot_seed) % len(PAINTER_STYLES)
            st.session_state.style = PAINTER_STYLES[idx]
            log_event("ui", "Jackslot style selected", {"style": st.session_state.style})

def ui_status_bar() -> None:
    providers = ["openai", "gemini", "anthropic", "grok"]
    chips = []
    for p in providers:
        level, text = provider_status(p)
        css = "wow-ok" if level == "ok" else ("wow-warn" if level == "warn" else "wow-bad")
        chips.append(f"<span class='wow-chip {css}'>{p.upper()}: {text}</span>")
    chips.append(f"<span class='wow-chip'>Jobs: {st.session_state.get('job_queue', 0)}</span>")
    st.markdown("".join(chips), unsafe_allow_html=True)


# -------------------------
# Pages
# -------------------------

def page_dashboard() -> None:
    st.subheader(t("nav_dashboard"))

    logs = st.session_state.logs
    total = len(logs)
    errors = sum(1 for e in logs if e["kind"] == "error")
    runs = sum(1 for e in logs if e["kind"] == "run")
    success = sum(1 for e in logs if e["kind"] == "run_ok")
    avg_latency = None
    latencies = [e["meta"].get("latency_s") for e in logs if e["kind"] == "run_ok" and isinstance(e.get("meta", {}).get("latency_s"), (int, float))]
    if latencies:
        avg_latency = round(sum(latencies) / len(latencies), 3)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Events", total)
    c2.metric("Runs", runs)
    c3.metric("Success", success)
    c4.metric("Errors", errors)

    c5, c6, c7 = st.columns(3)
    c5.metric("Avg latency (s)", avg_latency if avg_latency is not None else "—")
    c6.metric("Theme", st.session_state.get("theme_mode"))
    c7.metric("Language", st.session_state.get("lang"))

    st.markdown("---")

    if pd is not None and alt is not None and logs:
        df = pd.DataFrame(logs)
        df["ts"] = pd.to_datetime(df["ts"])
        df["date"] = df["ts"].dt.floor("min")
        by_kind = df.groupby(["date", "kind"]).size().reset_index(name="count")

        st.markdown("### Timeline")
        chart = (
            alt.Chart(by_kind)
            .mark_line(point=True)
            .encode(
                x="date:T",
                y="count:Q",
                color="kind:N",
                tooltip=["date:T", "kind:N", "count:Q"],
            )
            .properties(height=240)
        )
        st.altair_chart(chart, use_container_width=True)

    st.markdown("### " + t("logs"))
    with st.expander("Filters", expanded=False):
        kinds = sorted(list({e["kind"] for e in logs})) if logs else []
        selected = st.multiselect("Kinds", kinds, default=kinds)
        query = st.text_input("Search", value="")
    filtered = []
    for e in logs:
        if selected and e["kind"] not in selected:
            continue
        blob = (e["message"] or "") + " " + json.dumps(e.get("meta", {}), ensure_ascii=False)
        if query and query.lower() not in blob.lower():
            continue
        filtered.append(e)

    for e in filtered[:200]:
        st.markdown(f"- `{e['ts']}` **{e['kind']}** — {e['message']}")

    colA, colB = st.columns(2)
    with colA:
        if st.button(t("export_logs"), use_container_width=True):
            log_event("ui", "Export logs requested")
        md_download_button(t("download_md"), "logs.json", json.dumps(logs, indent=2, ensure_ascii=False), mime="application/json")

    with colB:
        # Simple session bundle: logs + primary artifacts
        bundle = {
            "exported_at": now_iso(),
            "ui": {"lang": st.session_state.lang, "theme": st.session_state.theme_mode, "style": st.session_state.style},
            "logs": logs,
            "notes_md": st.session_state.get("notes_md", ""),
            "directory_md": st.session_state.get("dir_scan_md", ""),
            "ocr_outputs": st.session_state.get("ocr_outputs", {}),
        }
        md_download_button(t("export_bundle"), "session_bundle.json", json.dumps(bundle, indent=2, ensure_ascii=False), mime="application/json")

def page_agents() -> None:
    st.subheader(t("nav_agents"))

    if st.session_state.agents_config is None:
        st.session_state.agents_config = load_agents_yaml("agents.yaml")
        st.session_state.agent_chain = st.session_state.agents_config.get("agents", [])

    chain = st.session_state.agent_chain
    if not chain:
        st.info("No agents defined.")
        return

    st.markdown("### " + t("input"))
    st.session_state.agent_input = st.text_area(
        t("input"),
        value=st.session_state.agent_input,
        height=180,
        label_visibility="collapsed",
        placeholder="Paste your input here...",
    )

    st.session_state.agent_approved_output = st.session_state.agent_input

    st.markdown("---")
    st.markdown("### Agent Steps (run one-by-one with editable handoff)")

    for idx, agent in enumerate(chain):
        step_id = agent.get("id", f"step_{idx}")
        step_name = agent.get("name", step_id)
        output_type = agent.get("output_type", "text")
        default_model = agent.get("default_model", "gpt-4o-mini")
        default_prompt = agent.get("prompt", "CONTENT:\n{{input}}")

        st.session_state.agent_outputs.setdefault(step_id, "")
        st.session_state.agent_outputs_view.setdefault(step_id, "markdown" if output_type == "markdown" else "text")

        with st.expander(f"{idx+1}. {step_name}", expanded=(idx == 0)):
            st.caption(agent.get("description", ""))

            col1, col2 = st.columns([1.2, 1.0])
            with col1:
                model = st.selectbox(
                    t("model"),
                    options=sum(MODEL_CATALOG.values(), []),
                    index=(sum(MODEL_CATALOG.values(), []).index(default_model) if default_model in sum(MODEL_CATALOG.values(), []) else 0),
                    key=f"agent_model_{step_id}",
                )
            with col2:
                temperature = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key=f"agent_temp_{step_id}")

            prompt_template = st.text_area(
                t("prompt"),
                value=st.session_state.get(f"agent_prompt_{step_id}", default_prompt),
                height=180,
                key=f"agent_prompt_{step_id}",
            )

            st.markdown("#### Input to this agent")
            st.code(st.session_state.agent_approved_output[:4000] + ("..." if len(st.session_state.agent_approved_output) > 4000 else ""))

            run_col, view_col = st.columns([1.0, 1.0])
            with run_col:
                if st.button(t("run"), key=f"run_{step_id}", use_container_width=True):
                    provider = infer_provider(model)
                    final_prompt = render_prompt(prompt_template, st.session_state.agent_approved_output)

                    log_event("run", f"Agent run: {step_name}", {"step_id": step_id, "provider": provider, "model": model})
                    st.session_state.job_queue += 1
                    try:
                        res = llm_call(provider=provider, model=model, prompt=final_prompt, temperature=temperature)
                        st.session_state.agent_outputs[step_id] = res.text
                        log_event("run_ok", f"Agent ok: {step_name}", {**res.meta, "step_id": step_id})
                    except Exception as e:
                        set_provider_error(provider, str(e))
                        log_event("run_fail", f"Agent failed: {step_name}", {"step_id": step_id, "provider": provider, "model": model})
                    finally:
                        st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

            with view_col:
                st.session_state.agent_outputs_view[step_id] = st.radio(
                    t("view"),
                    options=[t("text_view"), t("markdown_view")],
                    index=1 if st.session_state.agent_outputs_view[step_id] == "markdown" else 0,
                    horizontal=True,
                    key=f"view_{step_id}",
                )
                st.session_state.agent_outputs_view[step_id] = "markdown" if st.session_state.agent_outputs_view[step_id] == t("markdown_view") else "text"

            st.markdown("#### " + t("output"))
            edited = st.text_area(
                t("edit_output"),
                value=st.session_state.agent_outputs[step_id],
                height=220,
                key=f"out_{step_id}",
            )
            st.session_state.agent_outputs[step_id] = edited

            if st.session_state.agent_outputs_view[step_id] == "markdown":
                st.markdown("#### " + t("render_preview"))
                st.markdown(edited, unsafe_allow_html=True)
            else:
                st.code(edited)

            if st.button(t("approve_next"), key=f"approve_{step_id}", use_container_width=True):
                st.session_state.agent_approved_output = edited
                log_event("handoff", f"Approved output for next step: {step_name}", {"step_id": step_id, "hash": stable_hash(edited)})

def page_pipeline() -> None:
    st.subheader(t("nav_pipeline"))
    st.info("Pipeline runner reuses the same agent chain. Use Agents for manual step gating; use Pipeline here for fast sequential execution.")

    if st.session_state.agents_config is None:
        st.session_state.agents_config = load_agents_yaml("agents.yaml")
        st.session_state.agent_chain = st.session_state.agents_config.get("agents", [])

    chain = st.session_state.agent_chain
    if not chain:
        st.info("No agents defined.")
        return

    st.markdown("### Pipeline Input")
    pipeline_input = st.text_area("Pipeline input", value=st.session_state.get("pipeline_input", ""), height=180)
    st.session_state.pipeline_input = pipeline_input

    auto_advance = st.toggle("Auto-advance without manual approval", value=True)

    if st.button("Run pipeline", use_container_width=True):
        st.session_state.job_queue += 1
        try:
            current = pipeline_input
            for idx, agent in enumerate(chain):
                step_id = agent.get("id", f"step_{idx}")
                step_name = agent.get("name", step_id)
                model = st.session_state.get(f"agent_model_{step_id}", agent.get("default_model", "gpt-4o-mini"))
                prompt_template = st.session_state.get(f"agent_prompt_{step_id}", agent.get("prompt", "CONTENT:\n{{input}}"))
                temperature = st.session_state.get(f"agent_temp_{step_id}", 0.2)
                provider = infer_provider(model)

                final_prompt = render_prompt(prompt_template, current)
                log_event("run", f"Pipeline step run: {step_name}", {"step_id": step_id, "provider": provider, "model": model})

                res = llm_call(provider=provider, model=model, prompt=final_prompt, temperature=temperature)
                st.session_state.agent_outputs[step_id] = res.text
                log_event("run_ok", f"Pipeline step ok: {step_name}", {**res.meta, "step_id": step_id})

                if auto_advance:
                    current = res.text
                else:
                    current = st.session_state.agent_outputs[step_id]

            st.success("Pipeline completed.")
        except Exception as e:
            log_event("error", f"Pipeline failed: {e}")
            st.error(str(e))
        finally:
            st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    st.markdown("### Latest Outputs")
    for idx, agent in enumerate(chain):
        step_id = agent.get("id", f"step_{idx}")
        step_name = agent.get("name", step_id)
        with st.expander(step_name, expanded=False):
            out = st.session_state.agent_outputs.get(step_id, "")
            st.text_area("Output", value=out, height=160, key=f"pipeline_view_{step_id}")

def page_brain() -> None:
    st.subheader(t("nav_brain"))
    st.caption("Multi-provider chat playground. Optionally inject context from Notes / latest approved agent output / OCR output.")

    col1, col2 = st.columns([1.2, 1.0])
    with col1:
        model = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="brain_model")
    with col2:
        temperature = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="brain_temp")

    inject_note = st.toggle("Inject current Note Markdown", value=False)
    inject_agent = st.toggle("Inject latest approved agent output", value=True)
    inject_ocr = st.toggle("Inject selected OCR markdown", value=False)

    ocr_key = None
    if inject_ocr and st.session_state.get("ocr_outputs"):
        ocr_key = st.selectbox("Select OCR artifact", options=list(st.session_state.ocr_outputs.keys()))

    context_parts = []
    if inject_note and st.session_state.get("notes_md"):
        context_parts.append("NOTE MARKDOWN:\n" + st.session_state.notes_md)
    if inject_agent and st.session_state.get("agent_approved_output"):
        context_parts.append("AGENT APPROVED OUTPUT:\n" + st.session_state.agent_approved_output)
    if inject_ocr and ocr_key:
        context_parts.append("OCR MARKDOWN:\n" + st.session_state.ocr_outputs.get(ocr_key, ""))

    context = "\n\n---\n\n".join(context_parts).strip()

    st.markdown("### Chat")
    if "brain_chat" not in st.session_state:
        st.session_state.brain_chat = []

    for msg in st.session_state.brain_chat[-20:]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"], unsafe_allow_html=True)

    user_msg = st.chat_input("Type a message...")
    if user_msg:
        st.session_state.brain_chat.append({"role": "user", "content": user_msg})
        with st.chat_message("user"):
            st.markdown(user_msg)

        provider = infer_provider(model)
        prompt = user_msg if not context else f"{context}\n\nUSER:\n{user_msg}"
        st.session_state.job_queue += 1
        try:
            res = llm_call(provider=provider, model=model, prompt=prompt, temperature=temperature)
            st.session_state.brain_chat.append({"role": "assistant", "content": res.text})
            with st.chat_message("assistant"):
                st.markdown(res.text, unsafe_allow_html=True)
            log_event("run_ok", "Brain chat ok", {**res.meta})
        except Exception as e:
            set_provider_error(provider, str(e))
            st.error(str(e))
        finally:
            st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

def page_notes() -> None:
    st.subheader(t("nav_notes"))

    st.markdown("### Input")
    st.session_state.notes_raw = st.text_area(
        "Paste text",
        value=st.session_state.notes_raw,
        height=160,
        label_visibility="collapsed",
        placeholder="Paste raw notes here...",
    )

    col1, col2, col3 = st.columns([1.2, 1.0, 1.0])
    with col1:
        model = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_transform_model")
    with col2:
        temperature = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_transform_temp")
    with col3:
        if st.button(t("transform_to_md"), use_container_width=True):
            provider = infer_provider(model)
            prompt = (
                "Transform the following text into clean Markdown.\n"
                "Rules:\n- Preserve meaning\n- Use headings and bullet points\n- Do not invent facts\n\n"
                f"TEXT:\n{st.session_state.notes_raw}"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=model, prompt=prompt, temperature=temperature)
                st.session_state.notes_md = res.text
                log_event("run_ok", "Notes transform ok", {**res.meta})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    st.markdown("---")
    st.markdown("### Note (editable)")
    view = st.radio(t("view"), options=[t("text_view"), t("markdown_view")], horizontal=True, index=1)
    st.session_state.notes_view = "markdown" if view == t("markdown_view") else "text"

    st.session_state.notes_md = st.text_area(
        "Markdown",
        value=st.session_state.notes_md,
        height=240,
        label_visibility="collapsed",
        placeholder="Your markdown note will appear here...",
    )

    if st.session_state.notes_view == "markdown":
        st.markdown("#### " + t("render_preview"))
        st.markdown(st.session_state.notes_md, unsafe_allow_html=True)

    md_download_button(t("download_md"), "note.md", st.session_state.notes_md)

    st.markdown("---")
    st.markdown("### " + t("tools"))

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        t("ai_formatting"),
        t("ai_keywords"),
        t("ai_entities"),
        t("ai_chat"),
        t("ai_summary"),
        t("ai_magic_action"),
        t("ai_magic_consistency"),
    ])

    with tab1:
        st.caption("Refine formatting and structure.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_fmt_model")
        temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_fmt_temp")
        mode = st.selectbox("Format mode", ["Minimal", "Meeting notes", "Technical spec", "Study notes"], index=1)
        if st.button("Apply formatting", use_container_width=True):
            provider = infer_provider(m)
            prompt = (
                f"Reformat the markdown below as '{mode}'.\n"
                "Return Markdown only.\n"
                "Rules: preserve meaning; do not invent facts.\n\n"
                f"MARKDOWN:\n{st.session_state.notes_md}"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=temp)
                st.session_state.notes_md = res.text
                log_event("run_ok", "Notes formatting ok", {**res.meta, "mode": mode})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with tab2:
        st.caption("Highlight keywords with chosen colors (renders via HTML in Streamlit).")
        group1 = st.text_area("Keywords group 1 (comma or newline separated)", value="API, model, prompt", height=80)
        color1 = st.color_picker("Color group 1", value="#FFF59D")
        group2 = st.text_area("Keywords group 2", value="risk, error, failure", height=80)
        color2 = st.color_picker("Color group 2", value="#FFCDD2")
        if st.button("Generate highlighted markdown preview", use_container_width=True):
            highlighted = highlight_keywords_markdown(st.session_state.notes_md, [(group1, color1), (group2, color2)])
            st.markdown("#### Preview")
            st.markdown(highlighted, unsafe_allow_html=True)
            st.markdown("#### Legend")
            st.markdown(
                f"- <span style='background:{color1}; padding:1px 4px; border-radius:6px;'>Group 1</span>: {group1}\n"
                f"- <span style='background:{color2}; padding:1px 4px; border-radius:6px;'>Group 2</span>: {group2}",
                unsafe_allow_html=True,
            )

    with tab3:
        st.caption("Extract exactly 20 entities into a markdown table.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_ent_model")
        temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_ent_temp")
        if st.button("Generate entities table", use_container_width=True):
            provider = infer_provider(m)
            prompt = (
                "Extract exactly 20 entities from the note below.\n"
                "Return a Markdown table with columns: Entity | Type | Context snippet | Why it matters | Follow-up question.\n"
                "If there are fewer than 20, create best-effort placeholders clearly labeled.\n\n"
                f"NOTE:\n{st.session_state.notes_md}"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=temp)
                st.markdown(res.text, unsafe_allow_html=True)
                log_event("run_ok", "Notes entities ok", {**res.meta})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with tab4:
        st.caption("Chat using the current note as context.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_chat_model")
        temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_chat_temp")

        if "notes_chat" not in st.session_state:
            st.session_state.notes_chat = []

        for msg in st.session_state.notes_chat[-20:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"], unsafe_allow_html=True)

        msg = st.chat_input("Ask about the note...")
        if msg:
            st.session_state.notes_chat.append({"role": "user", "content": msg})
            provider = infer_provider(m)
            prompt = (
                "Use the note below as the only source of truth. Quote relevant snippets when helpful.\n\n"
                f"NOTE:\n{st.session_state.notes_md}\n\n"
                f"QUESTION:\n{msg}"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=temp)
                st.session_state.notes_chat.append({"role": "assistant", "content": res.text})
                log_event("run_ok", "Notes chat ok", {**res.meta})
                st.rerun()
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with tab5:
        st.caption("Customizable summary prompt and model.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_sum_model")
        temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_sum_temp")
        default_prompt = (
            "Summarize the note in Markdown.\n"
            "Include: TL;DR, Key Points, Action Items, Risks & Unknowns.\n"
            "Keep it concise and faithful to the note.\n"
        )
        sum_prompt = st.text_area("Summary prompt", value=st.session_state.get("notes_sum_prompt", default_prompt), height=140)
        st.session_state.notes_sum_prompt = sum_prompt

        if st.button("Generate summary", use_container_width=True):
            provider = infer_provider(m)
            prompt = f"{sum_prompt}\n\nNOTE:\n{st.session_state.notes_md}"
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=temp)
                st.text_area("Summary (editable)", value=res.text, height=220)
                st.markdown("#### Preview")
                st.markdown(res.text, unsafe_allow_html=True)
                log_event("run_ok", "Notes summary ok", {**res.meta})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with tab6:
        st.caption("Action Forge: tasks, decisions, open questions as tables.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_magic_action_model")
        temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_magic_action_temp")
        if st.button("Forge actions", use_container_width=True):
            provider = infer_provider(m)
            prompt = (
                "From the note below, produce Markdown with sections:\n"
                "## Task List (table: Task | Owner | Due | Priority | Notes)\n"
                "## Decision Log (table: Decision | Rationale | Date | Stakeholders)\n"
                "## Open Questions (bullet list)\n"
                "Be faithful to the note; if unknown, leave blank fields.\n\n"
                f"NOTE:\n{st.session_state.notes_md}"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=temp)
                st.markdown(res.text, unsafe_allow_html=True)
                log_event("run_ok", "Action Forge ok", {**res.meta})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with tab7:
        st.caption("Consistency Guardian: find contradictions, ambiguity, missing definitions; suggest patches.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="notes_magic_consistency_model")
        temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="notes_magic_consistency_temp")
        if st.button("Run consistency check", use_container_width=True):
            provider = infer_provider(m)
            prompt = (
                "Audit the note for:\n"
                "- contradictions\n"
                "- ambiguous references\n"
                "- missing definitions\n"
                "- inconsistent numbering/terminology\n\n"
                "Return Markdown with:\n"
                "## Issues (table: Issue | Quote/Location | Why it matters | Suggested rewrite)\n"
                "## Suggested Patch Set (Markdown edits)\n\n"
                f"NOTE:\n{st.session_state.notes_md}"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=temp)
                st.markdown(res.text, unsafe_allow_html=True)
                log_event("run_ok", "Consistency Guardian ok", {**res.meta})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

def page_directory_ocr() -> None:
    st.subheader(t("nav_directory"))

    if is_hf_spaces():
        st.info(t("space_fs_note"))

    scans_dir, ocr_dir = workspace_paths()

    ignores = set(DEFAULT_IGNORES)
    with st.expander("Ignore settings", expanded=False):
        extra = st.text_input("Additional ignores (comma-separated)", value="")
        if extra.strip():
            for x in extra.split(","):
                x = x.strip()
                if x:
                    ignores.add(x)

    source = st.radio(t("dir_mode"), options=[t("dir_mode_path"), t("dir_mode_zip")], horizontal=True)

    root_path = ""
    if source == t("dir_mode_path"):
        root_path = st.text_input(t("dir_mode_path"), value=st.session_state.get("dir_scan_root", ""))
        st.session_state.dir_scan_root = root_path
    else:
        up = st.file_uploader("Upload zip containing a directory", type=["zip"])
        if up:
            # extract to workspace/scans/<ziphash>/
            zbytes = up.read()
            zhash = stable_hash(str(len(zbytes)) + up.name)
            extract_root = os.path.join(scans_dir, f"zip_{zhash}")
            if os.path.exists(extract_root):
                shutil.rmtree(extract_root, ignore_errors=True)
            os.makedirs(extract_root, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(zbytes), "r") as z:
                z.extractall(extract_root)
            root_path = extract_root
            st.session_state.dir_scan_root = root_path
            st.success(f"Extracted to: {extract_root}")

    if st.button(t("scan_dir"), use_container_width=True, disabled=not bool(root_path.strip())):
        try:
            md, rows, excluded, pdfs = scan_directory_to_markdown(root_path.strip(), ignores)
            st.session_state.dir_scan_md = md
            st.session_state.dir_scan_excluded = excluded
            st.session_state.dir_found_pdfs = pdfs
            log_event("run_ok", "Directory scan ok", {"root": root_path, "pdfs": len(pdfs)})
        except Exception as e:
            log_event("error", f"Directory scan failed: {e}")
            st.error(str(e))

    if st.session_state.get("dir_scan_md"):
        st.markdown("### directory.md (editable)")
        st.session_state.dir_scan_md = st.text_area("directory.md", value=st.session_state.dir_scan_md, height=260, label_visibility="collapsed")
        st.markdown("#### Preview")
        st.markdown(st.session_state.dir_scan_md, unsafe_allow_html=True)
        md_download_button(t("download_md"), "directory.md", st.session_state.dir_scan_md)

    st.markdown("---")
    st.markdown("### " + t("pdf_ocr"))
    pdfs = st.session_state.get("dir_found_pdfs", [])
    if not pdfs:
        st.caption("No PDFs found yet. Run a directory scan first.")
        return

    selected = st.multiselect("Select PDFs", options=pdfs, default=pdfs[:5])
    pages = st.number_input(t("pages"), min_value=1, max_value=20, value=3, step=1)
    langs_labels = st.multiselect(t("languages"), options=list(OCR_LANG_CHOICES.keys()), default=["English (eng)", "Traditional Chinese (chi_tra)"])
    langs = [OCR_LANG_CHOICES[x] for x in langs_labels] if langs_labels else ["eng"]
    ocr_mode = st.selectbox("OCR mode", ["Accuracy", "Speed"], index=0)
    include_ai_summary = st.toggle("Also generate short AI summary per PDF", value=False)

    sum_model = None
    if include_ai_summary:
        sum_model = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="ocr_sum_model")

    if st.button(t("ocr_run"), use_container_width=True, disabled=not bool(selected)):
        for pdf_path in selected:
            st.session_state.job_queue += 1
            try:
                # OCR attempt first; fallback to direct text extraction if OCR deps missing
                text_md = ""
                ocr_err = None
                try:
                    text_md = ocr_pdf_first_pages(pdf_path, int(pages), langs)
                except Exception as e:
                    ocr_err = str(e)
                    try:
                        extracted = extract_pdf_text_first_pages(pdf_path, int(pages))
                        text_md = extracted if extracted else f"## Extraction\n\n(No text extracted)\n"
                    except Exception as e2:
                        text_md = f"## Error\n\nOCR failed: `{ocr_err}`\n\nText extraction failed: `{e2}`\n"

                summary = None
                if include_ai_summary and sum_model:
                    provider = infer_provider(sum_model)
                    prompt = (
                        "Summarize the following OCR/extracted text in Markdown (max 10 bullet points).\n"
                        "Be conservative; if the text is noisy, say so.\n\n"
                        f"TEXT:\n{text_md[:20000]}"
                    )
                    try:
                        res = llm_call(provider=provider, model=sum_model, prompt=prompt, temperature=0.2)
                        summary = res.text
                    except Exception as e:
                        set_provider_error(provider, str(e))
                        summary = f"(AI summary failed: {e})"

                out_md = build_pdf_ocr_markdown(pdf_path, int(pages), langs, text_md, summary=summary)
                st.session_state.ocr_outputs[pdf_path] = out_md

                base = os.path.splitext(os.path.basename(pdf_path))[0]
                fname = f"{base}_ocr_summary.md"
                md_download_button(f"Download {fname}", fname, out_md)
                log_event("run_ok", "PDF OCR ok", {"pdf": pdf_path, "pages": int(pages), "langs": langs, "mode": ocr_mode})
            except Exception as e:
                log_event("error", f"PDF OCR failed: {e}", {"pdf": pdf_path})
                st.error(f"{pdf_path}: {e}")
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    if st.session_state.get("ocr_outputs"):
        st.markdown("### OCR Artifacts (editable)")
        pick = st.selectbox("Select OCR artifact to edit", options=list(st.session_state.ocr_outputs.keys()))
        st.session_state.ocr_outputs[pick] = st.text_area("OCR markdown", value=st.session_state.ocr_outputs[pick], height=260)
        st.markdown("#### Preview")
        st.markdown(st.session_state.ocr_outputs[pick], unsafe_allow_html=True)
        base = os.path.splitext(os.path.basename(pick))[0]
        md_download_button(t("download_md"), f"{base}_ocr_summary.md", st.session_state.ocr_outputs[pick])

def get_or_create_active_skill() -> dict:
    skills = st.session_state.skills
    sid = st.session_state.active_skill_id
    if sid and any(s["id"] == sid for s in skills):
        return next(s for s in skills if s["id"] == sid)

    new_skill = {
        "id": str(uuid.uuid4()),
        "name": "Untitled Skill",
        "description": "",
        "prompt_template": "",
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    skills.append(new_skill)
    st.session_state.active_skill_id = new_skill["id"]
    return new_skill

def read_uploaded_doc(upload) -> str:
    if not upload:
        return ""
    name = upload.name.lower()
    data = upload.read()
    if name.endswith(".txt") or name.endswith(".md"):
        return data.decode("utf-8", errors="ignore")
    if name.endswith(".pdf"):
        # Attempt text extraction
        tmp = os.path.join(workspace_paths()[0], f"upload_{stable_hash(upload.name)}.pdf")
        with open(tmp, "wb") as f:
            f.write(data)
        try:
            return extract_pdf_text_first_pages(tmp, pages=10)
        except Exception as e:
            return f"(PDF read failed: {e})"
    return data.decode("utf-8", errors="ignore")

def page_skill_runner() -> None:
    st.subheader(t("nav_skill"))

    skill = get_or_create_active_skill()
    skills = st.session_state.skills

    left, right = st.columns([1.0, 1.5])
    with left:
        st.markdown("### Skills")
        options = {f"{s['name']} ({s['id'][:8]})": s["id"] for s in skills}
        label_list = list(options.keys())
        cur_label = None
        for lab, sid in options.items():
            if sid == st.session_state.active_skill_id:
                cur_label = lab
                break

        chosen = st.selectbox("Select skill", options=label_list, index=(label_list.index(cur_label) if cur_label in label_list else 0))
        st.session_state.active_skill_id = options[chosen]
        skill = next(s for s in skills if s["id"] == st.session_state.active_skill_id)

        if st.button("New skill", use_container_width=True):
            st.session_state.active_skill_id = None
            skill = get_or_create_active_skill()
            log_event("ui", "Created new skill", {"skill_id": skill["id"]})

        if st.button("Duplicate skill", use_container_width=True):
            clone = dict(skill)
            clone["id"] = str(uuid.uuid4())
            clone["name"] = clone["name"] + " (copy)"
            clone["created_at"] = now_iso()
            clone["updated_at"] = now_iso()
            st.session_state.skills.append(clone)
            st.session_state.active_skill_id = clone["id"]
            log_event("ui", "Duplicated skill", {"skill_id": clone["id"]})
            st.rerun()

    with right:
        st.markdown("### Skill Definition")
        skill["name"] = st.text_input("Skill name", value=skill.get("name", "Untitled Skill"))
        skill["description"] = st.text_area(t("skill_desc"), value=skill.get("description", ""), height=140)
        skill["prompt_template"] = st.text_area(t("skill_prompt"), value=skill.get("prompt_template", ""), height=140, placeholder="Optional: provide a strict output schema, constraints, etc.")
        skill["updated_at"] = now_iso()

        md_download_button("Download skill.md", f"skill_{skill['id'][:8]}.md",
                           f"# {skill['name']}\n\n- ID: `{skill['id']}`\n- Updated: `{skill['updated_at']}`\n\n## Description\n\n{skill['description']}\n\n## Prompt Template\n\n{skill['prompt_template']}\n")

    st.markdown("---")
    st.markdown("### " + t("doc_input"))
    doc_mode = st.radio("Input type", options=["Paste", "Upload"], horizontal=True)
    doc_text = ""
    if doc_mode == "Paste":
        doc_text = st.text_area("Paste document text", value=st.session_state.get("skill_doc_text", ""), height=180)
        st.session_state.skill_doc_text = doc_text
    else:
        up = st.file_uploader("Upload doc", type=["txt", "md", "pdf"])
        if up:
            doc_text = read_uploaded_doc(up)
            st.session_state.skill_doc_text = doc_text
            st.caption(f"Loaded {len(doc_text)} characters.")

    st.markdown("### Execution")
    model = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="skill_exec_model")
    temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="skill_exec_temp")

    base_instruction = (
        "You are a specialized agent.\n"
        "Apply the following SKILL to the DOCUMENT.\n"
        "Be faithful to the document; do not invent facts.\n"
        "Output in Markdown unless asked otherwise.\n\n"
    )
    skill_block = f"SKILL:\n{skill['description']}\n"
    if skill.get("prompt_template", "").strip():
        skill_block += f"\nSKILL TEMPLATE:\n{skill['prompt_template']}\n"
    doc_block = f"\nDOCUMENT:\n{doc_text}\n"

    if st.button(t("skill_execute"), use_container_width=True, disabled=not (skill["description"].strip() and doc_text.strip())):
        provider = infer_provider(model)
        prompt = base_instruction + skill_block + doc_block
        st.session_state.job_queue += 1
        try:
            res = llm_call(provider=provider, model=model, prompt=prompt, temperature=temp)
            st.session_state.skill_last_output = res.text
            log_event("run_ok", "Skill execution ok", {**res.meta, "skill_id": skill["id"]})
        except Exception as e:
            set_provider_error(provider, str(e))
            st.error(str(e))
        finally:
            st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    out = st.session_state.get("skill_last_output", "")
    if out:
        st.text_area("Output (editable)", value=out, height=240, key="skill_last_output")
        st.markdown("#### Preview")
        st.markdown(st.session_state.skill_last_output, unsafe_allow_html=True)
        md_download_button(t("download_md"), f"skill_output_{skill['id'][:8]}.md", st.session_state.skill_last_output)

    st.markdown("---")
    st.markdown("### WOW Add-ons")

    wow1, wow2, wow3 = st.tabs([t("skill_composer"), t("skill_qa"), t("skill_multipass")])

    with wow1:
        st.caption("Turn rough skill ideas into a structured skill card.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="skill_comp_model")
        if st.button("Compose structured skill", use_container_width=True, disabled=not skill["description"].strip()):
            provider = infer_provider(m)
            prompt = (
                "Rewrite the following skill into a structured Skill Card in Markdown with sections:\n"
                "## Objective\n## Inputs\n## Constraints\n## Output Format\n## Quality Checklist\n## Example Output Skeleton\n\n"
                f"RAW SKILL:\n{skill['description']}\n"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=0.2)
                st.markdown(res.text, unsafe_allow_html=True)
                log_event("run_ok", "Skill Composer ok", {**res.meta, "skill_id": skill["id"]})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with wow2:
        st.caption("Evaluate the last output for completeness, formatting adherence, and grounding.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="skill_qa_model")
        if st.button("Run QA Harness", use_container_width=True, disabled=not (out.strip() and doc_text.strip())):
            provider = infer_provider(m)
            prompt = (
                "Evaluate the OUTPUT against the DOCUMENT and the SKILL.\n"
                "Return Markdown with:\n"
                "## Scorecard (Completeness, Grounding, Formatting, Clarity) 0-10\n"
                "## Findings (bullet list)\n"
                "## Missing Items\n"
                "## Suggested Improvements (actionable)\n\n"
                f"SKILL:\n{skill['description']}\n\n"
                f"DOCUMENT:\n{doc_text[:18000]}\n\n"
                f"OUTPUT:\n{out}\n"
            )
            st.session_state.job_queue += 1
            try:
                res = llm_call(provider=provider, model=m, prompt=prompt, temperature=0.2)
                st.markdown(res.text, unsafe_allow_html=True)
                log_event("run_ok", "Skill QA ok", {**res.meta, "skill_id": skill["id"]})
            except Exception as e:
                set_provider_error(provider, str(e))
                st.error(str(e))
            finally:
                st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

    with wow3:
        st.caption("Run the skill in staged passes with editable intermediate artifacts.")
        m = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="skill_mp_model")
        if "skill_mp_pass1" not in st.session_state:
            st.session_state.skill_mp_pass1 = ""
            st.session_state.skill_mp_pass2 = ""
            st.session_state.skill_mp_pass3 = ""

        colA, colB, colC = st.columns(3)
        with colA:
            if st.button("Pass 1: Extract facts", use_container_width=True, disabled=not doc_text.strip()):
                provider = infer_provider(m)
                prompt = (
                    "Extract key facts from the document as bullet points. No opinions.\n"
                    f"DOCUMENT:\n{doc_text}"
                )
                st.session_state.job_queue += 1
                try:
                    res = llm_call(provider=provider, model=m, prompt=prompt, temperature=0.1)
                    st.session_state.skill_mp_pass1 = res.text
                    log_event("run_ok", "Skill multipass pass1 ok", {**res.meta, "skill_id": skill["id"]})
                except Exception as e:
                    set_provider_error(provider, str(e))
                    st.error(str(e))
                finally:
                    st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

        with colB:
            if st.button("Pass 2: Synthesize", use_container_width=True, disabled=not st.session_state.skill_mp_pass1.strip()):
                provider = infer_provider(m)
                prompt = (
                    "Synthesize the extracted facts into a coherent intermediate analysis.\n"
                    f"SKILL:\n{skill['description']}\n\n"
                    f"FACTS:\n{st.session_state.skill_mp_pass1}"
                )
                st.session_state.job_queue += 1
                try:
                    res = llm_call(provider=provider, model=m, prompt=prompt, temperature=0.2)
                    st.session_state.skill_mp_pass2 = res.text
                    log_event("run_ok", "Skill multipass pass2 ok", {**res.meta, "skill_id": skill["id"]})
                except Exception as e:
                    set_provider_error(provider, str(e))
                    st.error(str(e))
                finally:
                    st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

        with colC:
            if st.button("Pass 3: Format final output", use_container_width=True, disabled=not st.session_state.skill_mp_pass2.strip()):
                provider = infer_provider(m)
                prompt = (
                    "Produce the final output in polished Markdown.\n"
                    "Follow the skill requirements and any formatting template.\n\n"
                    f"SKILL:\n{skill['description']}\n"
                    f"TEMPLATE:\n{skill.get('prompt_template','')}\n\n"
                    f"INTERMEDIATE:\n{st.session_state.skill_mp_pass2}"
                )
                st.session_state.job_queue += 1
                try:
                    res = llm_call(provider=provider, model=m, prompt=prompt, temperature=0.2)
                    st.session_state.skill_mp_pass3 = res.text
                    log_event("run_ok", "Skill multipass pass3 ok", {**res.meta, "skill_id": skill["id"]})
                except Exception as e:
                    set_provider_error(provider, str(e))
                    st.error(str(e))
                finally:
                    st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

        st.markdown("#### Pass 1 (editable)")
        st.session_state.skill_mp_pass1 = st.text_area("Pass 1", value=st.session_state.skill_mp_pass1, height=140)
        st.markdown("#### Pass 2 (editable)")
        st.session_state.skill_mp_pass2 = st.text_area("Pass 2", value=st.session_state.skill_mp_pass2, height=140)
        st.markdown("#### Pass 3 (editable)")
        st.session_state.skill_mp_pass3 = st.text_area("Pass 3", value=st.session_state.skill_mp_pass3, height=180)
        if st.session_state.skill_mp_pass3.strip():
            st.markdown("#### Preview")
            st.markdown(st.session_state.skill_mp_pass3, unsafe_allow_html=True)

def page_officer_tools() -> None:
    st.subheader(t("nav_officer"))
    st.caption("Compliance / review workflows can be implemented as agents in agents.yaml. This view provides a structured wrapper.")

    st.markdown("### Quick Compliance Check")
    model = st.selectbox(t("model"), options=sum(MODEL_CATALOG.values(), []), index=0, key="officer_model")
    temp = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05, key="officer_temp")
    doc = st.text_area("Paste content to review", value="", height=200)
    checklist = st.text_area("Checklist (one per line)", value="PII present?\nClaims grounded?\nSensitive data exposure?\nPolicy risks?", height=120)

    if st.button("Run review", use_container_width=True, disabled=not doc.strip()):
        provider = infer_provider(model)
        prompt = (
            "Review the content against the checklist.\n"
            "Return Markdown with:\n"
            "## Findings (table: Item | Status (Pass/Fail/Unknown) | Evidence quote | Recommendation)\n"
            "## Redactions (if needed)\n"
            "## Final recommendation\n\n"
            f"CHECKLIST:\n{checklist}\n\n"
            f"CONTENT:\n{doc}"
        )
        st.session_state.job_queue += 1
        try:
            res = llm_call(provider=provider, model=model, prompt=prompt, temperature=temp)
            st.markdown(res.text, unsafe_allow_html=True)
            log_event("run_ok", "Officer review ok", {**res.meta})
        except Exception as e:
            set_provider_error(provider, str(e))
            st.error(str(e))
        finally:
            st.session_state.job_queue = max(0, st.session_state.job_queue - 1)

def page_settings() -> None:
    st.subheader(t("nav_settings"))
    st.markdown("### " + t("provider_status"))

    for provider in ["openai", "gemini", "anthropic", "grok"]:
        level, status_txt = provider_status(provider)
        st.markdown(f"#### {provider.upper()}")
        env_key = get_env_key(provider)
        if env_key:
            st.success(t("configured_env"))
        else:
            if get_effective_key(provider):
                st.info(t("session_key"))
            else:
                st.warning(t("missing_key"))

            new_key = st.text_input(t("key_input"), value="", type="password", key=f"key_in_{provider}")
            colA, colB = st.columns([1.0, 1.0])
            with colA:
                if st.button("Set session key", key=f"set_{provider}", use_container_width=True):
                    if new_key.strip():
                        st.session_state.session_keys[provider] = new_key.strip()
                        log_event("ui", "Session key set", {"provider": provider})
                        st.success("Saved to session.")
            with colB:
                if st.button(t("clear_session_key"), key=f"clr_{provider}", use_container_width=True):
                    st.session_state.session_keys.pop(provider, None)
                    log_event("ui", "Session key cleared", {"provider": provider})
                    st.success("Cleared.")

        # Grok extra settings
        if provider == "grok":
            st.markdown("**Grok Settings**")
            st.session_state.settings_grok_base_url = st.text_input("Base URL", value=st.session_state.settings_grok_base_url)
            st.session_state.settings_grok_env_name = st.text_input("Environment variable name", value=st.session_state.settings_grok_env_name)

        if provider == "anthropic":
            st.markdown("**Anthropic model list (editable)**")
            models_txt = st.text_area("Models (one per line)", value="\n".join(st.session_state.settings_anthropic_models), height=120)
            st.session_state.settings_anthropic_models = [x.strip() for x in models_txt.splitlines() if x.strip()]
            MODEL_CATALOG["anthropic"] = st.session_state.settings_anthropic_models
            for m in MODEL_CATALOG["anthropic"]:
                MODEL_PROVIDER_HINTS[m] = "anthropic"

    st.markdown("---")
    st.markdown("### Diagnostics")
    st.json({
        "is_hf_spaces": is_hf_spaces(),
        "workspace_root": st.session_state.get("dir_workspace_root"),
        "agents_yaml_present": os.path.exists("agents.yaml"),
        "installed": {
            "yaml": yaml is not None,
            "openai_sdk": OpenAI is not None,
            "google_genai": genai is not None,
            "anthropic_sdk": anthropic is not None,
            "pytesseract": pytesseract is not None,
            "pdf2image": convert_from_path is not None,
            "pypdf": PdfReader is not None,
            "pandas": pd is not None,
            "altair": alt is not None,
        }
    })


# -------------------------
# Main App
# -------------------------

def main() -> None:
    st.set_page_config(page_title=APP_TITLE_EN, layout="wide")
    ensure_session_defaults()
    inject_css()

    ui_header_controls()
    ui_status_bar()

    st.sidebar.markdown(f"### {t('title')}")
    nav = st.sidebar.radio(
        "Navigation",
        [
            t("nav_dashboard"),
            t("nav_agents"),
            t("nav_pipeline"),
            t("nav_brain"),
            t("nav_notes"),
            t("nav_directory"),
            t("nav_skill"),
            t("nav_officer"),
            t("nav_settings"),
        ],
    )

    if nav == t("nav_dashboard"):
        page_dashboard()
    elif nav == t("nav_agents"):
        page_agents()
    elif nav == t("nav_pipeline"):
        page_pipeline()
    elif nav == t("nav_brain"):
        page_brain()
    elif nav == t("nav_notes"):
        page_notes()
    elif nav == t("nav_directory"):
        page_directory_ocr()
    elif nav == t("nav_skill"):
        page_skill_runner()
    elif nav == t("nav_officer"):
        page_officer_tools()
    elif nav == t("nav_settings"):
        page_settings()

    # Footer
    st.markdown("---")
    st.caption("Artistic Agentic Flow — WOW UI + multi-provider agents + notes + directory/OCR + skills. Keys are never exported.")


if __name__ == "__main__":
    main()

import calendar, json, os, queue, re, requests, sqlite3, threading, time, uuid
from pathlib import Path
from datetime import datetime, date, timedelta
from flask import Flask, request, jsonify, session, send_from_directory, Response, stream_with_context
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.utils import secure_filename

load_dotenv()
app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.getenv("FLASK_SECRET_KEY", "contentforge_dev_secret")
CORS(app, supports_credentials=True, origins=['http://localhost:3000', 'http://127.0.0.1:3000'])

UNITY2_BASE_URL = os.getenv("UNITY2_BASE_URL", "https://unity2.ai/v1").rstrip("/")
API_KEY = os.getenv("UNITY2_API_KEY", "")
API_URL = f"{UNITY2_BASE_URL}/chat/completions"
MODEL = os.getenv("UNITY2_MODEL", "gpt-5.5")
HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36",
}
FIXED_USER = {
    "username": os.getenv("ADMIN_USERNAME", "admin"),
    "password": os.getenv("ADMIN_PASSWORD", "admin123"),
}

APP_DIR = Path(__file__).resolve().parent
DB = str(APP_DIR / "contentforge.db")
UPLOADS_DIR = APP_DIR / "static" / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_UPLOAD_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}

PLATFORMS = [
    {"key": "wechat", "name": "\u5fae\u4fe1\u516c\u4f17\u53f7", "modes": ["browser", "api"], "default_mode": "browser"},
    {"key": "zhihu", "name": "\u77e5\u4e4e", "modes": ["browser"], "default_mode": "browser"},
    {"key": "xiaohongshu", "name": "\u5c0f\u7ea2\u4e66", "modes": ["browser"], "default_mode": "browser"},
    {"key": "weibo", "name": "\u5fae\u535a", "modes": ["browser"], "default_mode": "browser"},
]

MODE_LABELS = {
    "browser": "\u6d4f\u89c8\u5668\u65b9\u6848",
    "api": "API \u65b9\u6848",
}

PLATFORM_ALIASES = {
    "wechat": "wechat",
    "\u5fae\u4fe1": "wechat",
    "\u5fae\u4fe1\u516c\u4f17\u53f7": "wechat",
    "zhihu": "zhihu",
    "\u77e5\u4e4e": "zhihu",
    "xiaohongshu": "xiaohongshu",
    "xhs": "xiaohongshu",
    "\u5c0f\u7ea2\u4e66": "xiaohongshu",
    "weibo": "weibo",
    "\u5fae\u535a": "weibo",
}

def normalize_platform(value):
    value = str(value or "").strip()
    return PLATFORM_ALIASES.get(value, value)

def platform_label(key):
    return next((item["name"] for item in PLATFORMS if item["key"] == key), key)

def platform_record_meta(key):
    key = normalize_platform(key)
    return next((item for item in PLATFORMS if item["key"] == key), None)

def platform_modes(key):
    meta = platform_record_meta(key)
    return list(meta.get("modes") or ["browser"]) if meta else ["browser"]

def normalize_mode(key, mode):
    modes = platform_modes(key)
    mode = str(mode or "").strip() or (platform_record_meta(key) or {}).get("default_mode") or modes[0]
    return mode if mode in modes else modes[0]

def normalize_platform_config(key, cfg):
    key = normalize_platform(key)
    cfg = dict(cfg or {})
    cfg["key"] = key
    cfg["mode"] = normalize_mode(key, cfg.get("mode"))
    cfg.setdefault("account", "")
    cfg.setdefault("token", "")
    cfg.setdefault("account_data", {})
    if key == "wechat":
        cfg.setdefault("app_id", "")
        cfg.setdefault("app_secret", "")
        cfg.setdefault("author", "")
    return cfg

def validate_platform_config(key, cfg):
    key = normalize_platform(key)
    mode = normalize_mode(key, cfg.get("mode"))
    if mode != cfg.get("mode"):
        return "\u5f53\u524d\u5e73\u53f0\u4e0d\u652f\u6301\u8be5\u63a5\u5165\u65b9\u5f0f"
    if key == "wechat" and mode == "api":
        if not str(cfg.get("app_id") or "").strip():
            return "\u5fae\u4fe1\u516c\u4f17\u53f7 API \u65b9\u6848\u9700\u8981\u586b\u5199 AppID"
        if not str(cfg.get("app_secret") or "").strip():
            return "\u5fae\u4fe1\u516c\u4f17\u53f7 API \u65b9\u6848\u9700\u8981\u586b\u5199 AppSecret"
    return None

def get_platform_config(key):
    key = normalize_platform(key)
    rows = ensure_platform_records()
    row = next((item for item in rows if item["key"] == key), None)
    return read_json(row.get("config"), {}) if row else {}

def update_platform_account_data(key, account="", account_data=None):
    key = normalize_platform(key)
    rows = ensure_platform_records()
    row = next((item for item in rows if item["key"] == key), None)
    if not row:
        return
    cfg = normalize_platform_config(key, read_json(row.get("config"), {}))
    if account:
        cfg["account"] = account
    if isinstance(account_data, dict):
        cfg["account_data"] = account_data
    conn = get_db()
    conn.execute(
        "UPDATE platforms SET config=? WHERE id=?",
        (json.dumps(cfg, ensure_ascii=False), row["id"]),
    )
    conn.commit()
    conn.close()

def clear_platform_account_data(key):
    key = normalize_platform(key)
    rows = ensure_platform_records()
    row = next((item for item in rows if item["key"] == key), None)
    if not row:
        return
    cfg = normalize_platform_config(key, read_json(row.get("config"), {}))
    cfg["account"] = ""
    cfg["account_data"] = {}
    conn = get_db()
    conn.execute(
        "UPDATE platforms SET config=? WHERE id=?",
        (json.dumps(cfg, ensure_ascii=False), row["id"]),
    )
    conn.commit()
    conn.close()

def read_json(value, fallback=None):
    if fallback is None:
        fallback = {}
    if isinstance(value, type(fallback)):
        return value
    current = value
    try:
        # Some old records were saved as '"{}"', so unwrap nested JSON strings.
        for _ in range(3):
            if not isinstance(current, str):
                break
            text = current.strip()
            if not text:
                return fallback
            current = json.loads(text)
    except Exception:
        return fallback
    return current if isinstance(current, type(fallback)) else fallback

def parse_metric_number(value):
    if value is None or value == "":
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return 0
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([万wWkK]?)", text)
    if not match:
        return 0
    number = float(match.group(1))
    unit = match.group(2).lower()
    if unit in {"万", "w"}:
        number *= 10000
    elif unit == "k":
        number *= 1000
    return int(number)

def platform_metric_rows():
    from platform_auth import credential_status

    rows = ensure_platform_records()
    metrics = []
    for row in rows:
        key = row["key"]
        cfg = normalize_platform_config(key, read_json(row.get("config"), {}))
        account_data = cfg.get("account_data") if isinstance(cfg.get("account_data"), dict) else {}
        fields = account_data.get("fields") if isinstance(account_data.get("fields"), list) else []
        field_map = {
            str(item.get("label") or ""): item.get("value")
            for item in fields
            if isinstance(item, dict)
        }
        followers = (
            parse_metric_number(account_data.get("followers_count"))
            or parse_metric_number(field_map.get("粉丝"))
            or parse_metric_number(field_map.get("总用户数"))
        )
        following = parse_metric_number(account_data.get("following_count")) or parse_metric_number(field_map.get("关注"))
        metrics.append({
            "key": key,
            "name": platform_label(key),
            "enabled": int(row.get("enabled") or 0),
            "authorized": credential_status(key) == "valid" if cfg.get("mode") != "api" else bool(cfg.get("app_id") and cfg.get("app_secret")),
            "mode": cfg.get("mode") or "browser",
            "account": cfg.get("account") or account_data.get("name") or account_data.get("username") or "",
            "avatar_url": account_data.get("avatar_url") or "",
            "profile_ok": bool(account_data.get("profile_ok")),
            "followers": followers,
            "following": following,
            "fields": fields,
            "saved_at": account_data.get("saved_at") or "",
        })
    return metrics


def publication_identity(result):
    raw = result if isinstance(result, dict) else {}
    platform_article_id = (
        raw.get("platform_article_id")
        or raw.get("article_id")
        or raw.get("publish_id")
        or raw.get("draft_media_id")
        or raw.get("media_id")
        or ""
    )
    platform_url = raw.get("platform_url") or raw.get("url") or raw.get("article_url") or ""
    publish_status = raw.get("publish_status") or raw.get("status") or "published"
    return str(platform_article_id or ""), str(platform_url or ""), str(publish_status or "published")


def record_article_publication(article_id, platform, result):
    if not result or not result.get("ok"):
        return None
    platform = normalize_platform(platform)
    platform_article_id, platform_url, publish_status = publication_identity(result)
    payload = json.dumps(result, ensure_ascii=False)
    conn = get_db()
    conn.execute(
        """
        INSERT INTO article_publications (
            article_id, platform, platform_label, platform_article_id, platform_url,
            publish_status, result_json, published_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'), datetime('now','localtime'))
        ON CONFLICT(article_id, platform) DO UPDATE SET
            platform_label=excluded.platform_label,
            platform_article_id=excluded.platform_article_id,
            platform_url=excluded.platform_url,
            publish_status=excluded.publish_status,
            result_json=excluded.result_json,
            updated_at=datetime('now','localtime')
        """,
        (
            article_id,
            platform,
            platform_label(platform),
            platform_article_id,
            platform_url,
            publish_status,
            payload,
        ),
    )
    row = conn.execute(
        "SELECT * FROM article_publications WHERE article_id=? AND platform=?",
        (article_id, platform),
    ).fetchone()
    conn.commit()
    conn.close()
    return dict(row) if row else None

# ── DB ─────────────────────────────────────────────────────────────────────────
def get_article_publication(article_id, platform):
    platform = normalize_platform(platform)
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM article_publications WHERE article_id=? AND platform=?",
        (article_id, platform),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def skipped_publication_result(article_id, platform, binding):
    platform = normalize_platform(platform)
    return {
        "ok": True,
        "skipped": True,
        "platform": platform,
        "binding": binding,
        "platform_article_id": (binding or {}).get("platform_article_id", ""),
        "platform_url": (binding or {}).get("platform_url", ""),
        "publish_status": (binding or {}).get("publish_status", "published"),
        "message": f"{platform_label(platform)} \u5df2\u53d1\u5e03\u8fc7\uff0c\u5df2\u8df3\u8fc7\u91cd\u590d\u53d1\u5e03",
    }


def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS articles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        status TEXT DEFAULT 'draft',
        platforms TEXT DEFAULT '[]',
        created_at TEXT DEFAULT (datetime('now','localtime')),
        updated_at TEXT DEFAULT (datetime('now','localtime'))
    );
    CREATE TABLE IF NOT EXISTS platforms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        enabled INTEGER DEFAULT 1,
        config TEXT DEFAULT '{}'
    );
    CREATE TABLE IF NOT EXISTS stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform TEXT,
        date TEXT,
        fans INTEGER DEFAULT 0,
        likes INTEGER DEFAULT 0,
        views INTEGER DEFAULT 0,
        clicks INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS article_publications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article_id INTEGER NOT NULL,
        platform TEXT NOT NULL,
        platform_label TEXT DEFAULT '',
        platform_article_id TEXT DEFAULT '',
        platform_url TEXT DEFAULT '',
        publish_status TEXT DEFAULT 'published',
        result_json TEXT DEFAULT '{}',
        published_at TEXT DEFAULT (datetime('now','localtime')),
        updated_at TEXT DEFAULT (datetime('now','localtime')),
        UNIQUE(article_id, platform)
    );
    CREATE TABLE IF NOT EXISTS scheduled_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        prompt TEXT NOT NULL,
        platforms TEXT DEFAULT '[]',
        frequency TEXT DEFAULT 'daily',
        run_time TEXT DEFAULT '09:00',
        day_of_week INTEGER DEFAULT 1,
        day_of_month INTEGER DEFAULT 1,
        enabled INTEGER DEFAULT 1,
        next_run_at TEXT DEFAULT '',
        last_run_at TEXT DEFAULT '',
        last_status TEXT DEFAULT '',
        last_message TEXT DEFAULT '',
        created_at TEXT DEFAULT (datetime('now','localtime')),
        updated_at TEXT DEFAULT (datetime('now','localtime'))
    );
    CREATE TABLE IF NOT EXISTS scheduled_task_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL,
        article_id INTEGER DEFAULT NULL,
        status TEXT DEFAULT 'running',
        message TEXT DEFAULT '',
        result_json TEXT DEFAULT '{}',
        started_at TEXT DEFAULT (datetime('now','localtime')),
        finished_at TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_article_publications_platform ON article_publications(platform)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_article_publications_article ON article_publications(article_id)"
    )
    article_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(articles)").fetchall()
    }
    if "cover_url" not in article_columns:
        conn.execute("ALTER TABLE articles ADD COLUMN cover_url TEXT DEFAULT ''")
    if "summary" not in article_columns:
        conn.execute("ALTER TABLE articles ADD COLUMN summary TEXT DEFAULT ''")
    # Seed platforms
    existing = conn.execute("SELECT COUNT(*) FROM platforms").fetchone()[0]
    if not existing:
        for p in ['微信公众号','知乎','小红书','微博']:
            conn.execute("INSERT INTO platforms (name) VALUES (?)", (p,))
    # Seed settings
    defaults = [
        ('api_key', API_KEY), ('base_url', UNITY2_BASE_URL),
        ('model', MODEL), ('api_format', 'openai')
    ]
    for k, v in defaults:
        conn.execute("INSERT OR IGNORE INTO settings (key,value) VALUES (?,?)", (k,v))
    # Seed some fake stats for demo
    today = date.today().isoformat()
    if not conn.execute("SELECT COUNT(*) FROM stats").fetchone()[0]:
        import random
        for i in range(30):
            d = f"2026-05-{str(i%30+1).zfill(2)}"
            for p in ['微信公众号','知乎','小红书','微博']:
                conn.execute("INSERT INTO stats VALUES (NULL,?,?,?,?,?,?)",
                    (p,d,random.randint(100,500),random.randint(20,200),
                     random.randint(500,5000),random.randint(10,100)))
    conn.commit(); conn.close()

init_db()

# ── AI helper ──────────────────────────────────────────────────────────────────
def chat(messages, max_tokens=2000):
    cfg = get_settings()
    api_key = cfg.get('api_key') or API_KEY
    if not api_key:
        raise RuntimeError("请先在 .env 中配置 UNITY2_API_KEY")
    h = {**HEADERS, "Authorization": f"Bearer {api_key}"}
    url = (cfg.get('base_url') or UNITY2_BASE_URL).rstrip('/') + '/chat/completions'
    r = requests.post(url, headers=h,
        json={"model": cfg.get('model') or MODEL, "max_tokens": max_tokens, "messages": messages},
        timeout=120)
    r.raise_for_status()
    return json.loads(r.content.decode('utf-8'))['choices'][0]['message']['content']

def get_settings():
    conn = get_db()
    rows = conn.execute("SELECT key,value FROM settings").fetchall()
    conn.close()
    return {r['key']: r['value'] for r in rows}

# ── Auth ───────────────────────────────────────────────────────────────────────
def parse_local_datetime(value):
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            pass
    return None


def normalize_run_time(value):
    text = str(value or "09:00").strip()
    match = re.match(r"^(\d{1,2}):(\d{1,2})$", text)
    if not match:
        return "09:00"
    hour = min(max(int(match.group(1)), 0), 23)
    minute = min(max(int(match.group(2)), 0), 59)
    return f"{hour:02d}:{minute:02d}"


def scheduled_base_time(day, run_time):
    hour, minute = [int(item) for item in normalize_run_time(run_time).split(":")]
    return datetime(day.year, day.month, day.day, hour, minute)


def next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)


def next_scheduled_at(frequency, run_time, day_of_week=1, day_of_month=1, after=None):
    after = after or datetime.now()
    frequency = str(frequency or "daily")
    run_time = normalize_run_time(run_time)
    if frequency == "weekly":
        target_weekday = min(max(int(day_of_week or 1), 1), 7) - 1
        days_ahead = (target_weekday - after.weekday()) % 7
        candidate = scheduled_base_time(after.date() + timedelta(days=days_ahead), run_time)
        if candidate <= after:
            candidate += timedelta(days=7)
        return candidate.strftime("%Y-%m-%d %H:%M:%S")
    if frequency == "monthly":
        target_day = min(max(int(day_of_month or 1), 1), 31)
        year, month = after.year, after.month
        while True:
            last_day = calendar.monthrange(year, month)[1]
            candidate = scheduled_base_time(date(year, month, min(target_day, last_day)), run_time)
            if candidate > after:
                return candidate.strftime("%Y-%m-%d %H:%M:%S")
            year, month = next_month(year, month)
    candidate = scheduled_base_time(after.date(), run_time)
    if candidate <= after:
        candidate += timedelta(days=1)
    return candidate.strftime("%Y-%m-%d %H:%M:%S")


def normalize_scheduled_task_payload(data, existing=None):
    existing = existing or {}
    payload = {**existing, **(data or {})}
    frequency = str(payload.get("frequency") or "daily")
    if frequency not in {"daily", "weekly", "monthly"}:
        frequency = "daily"
    platforms = payload.get("platforms") or []
    if isinstance(platforms, str):
        platforms = read_json(platforms, [])
    platforms = [
        normalize_platform(item)
        for item in platforms
        if platform_record_meta(normalize_platform(item))
    ]
    return {
        "name": str(payload.get("name") or "").strip() or "自动生成文章",
        "prompt": str(payload.get("prompt") or "").strip(),
        "platforms": platforms,
        "frequency": frequency,
        "run_time": normalize_run_time(payload.get("run_time")),
        "day_of_week": min(max(int(payload.get("day_of_week") or 1), 1), 7),
        "day_of_month": min(max(int(payload.get("day_of_month") or 1), 1), 31),
        "enabled": 1 if payload.get("enabled", 1) else 0,
    }


def generate_article_from_prompt(prompt):
    prompt_text = str(prompt or "").strip()
    article_prompt = f"""根据以下选题和要求生成一篇可直接发布的中文文章。

选题/要求：
{prompt_text}

输出格式必须严格为：
标题：xxx
摘要：xxx
正文：
xxx
"""
    content = chat([{"role": "user", "content": article_prompt}], max_tokens=2200)
    title_match = re.search(r"标题[:：]\s*(.+)", content)
    summary_match = re.search(r"摘要[:：]\s*(.+)", content)
    body_match = re.search(r"正文[:：]\s*([\s\S]+)", content)
    title = (title_match.group(1).strip() if title_match else "") or "自动生成文章"
    summary = (summary_match.group(1).strip() if summary_match else "")[:160]
    body = body_match.group(1).strip() if body_match else content.strip()
    if not re.search(r"</?[a-z][\s\S]*>", body, re.I):
        body = "".join(f"<p>{line.strip()}</p>" for line in body.splitlines() if line.strip())
    return {"title": title[:120], "summary": summary, "content": body}


def create_scheduled_article(article, platforms):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO articles (title,content,status,platforms,cover_url,summary) VALUES (?,?,?,?,?,?)",
        (
            article.get("title") or "自动生成文章",
            article.get("content") or "",
            "published",
            json.dumps(platforms or [], ensure_ascii=False),
            "",
            article.get("summary") or "",
        ),
    )
    conn.commit()
    article_id = cur.lastrowid
    conn.close()
    return article_id


def publish_article_to_platforms(article_id, platforms):
    import asyncio
    from publisher import publish_to_platform

    conn = get_db()
    article = conn.execute("SELECT * FROM articles WHERE id=?", (article_id,)).fetchone()
    conn.close()
    if not article:
        return {"ok": False, "error": "文章不存在", "results": {}}
    article = dict(article)
    results = {}
    for platform in platforms:
        existing = get_article_publication(article_id, platform)
        if existing:
            results[platform] = skipped_publication_result(article_id, platform, existing)
            continue
        config = get_platform_config(platform)
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                publish_to_platform(
                    platform,
                    article.get("title") or "",
                    article.get("content") or "",
                    cover_url=article.get("cover_url") or "",
                    summary=article.get("summary") or "",
                    config=config,
                    preview=False,
                )
            )
        finally:
            loop.close()
        results[platform] = result
        if result.get("ok"):
            binding = record_article_publication(article_id, platform, result)
            if binding:
                result["binding"] = binding
    failed = [item for item in results.values() if not item.get("ok")]
    return {"ok": not failed, "results": results}


def run_scheduled_task(task_id, manual=False):
    conn = get_db()
    task = conn.execute("SELECT * FROM scheduled_tasks WHERE id=?", (task_id,)).fetchone()
    if not task:
        conn.close()
        return {"ok": False, "error": "任务不存在"}
    task = dict(task)
    platforms = read_json(task.get("platforms"), [])
    cur = conn.execute(
        "INSERT INTO scheduled_task_runs (task_id,status,message) VALUES (?,?,?)",
        (task_id, "running", "开始执行"),
    )
    run_id = cur.lastrowid
    conn.commit()
    conn.close()

    article_id = None
    status = "success"
    message = "执行成功"
    result = {}
    try:
        if not task.get("prompt"):
            raise RuntimeError("任务缺少生成提示词")
        if not platforms:
            raise RuntimeError("任务未选择发布平台")
        article = generate_article_from_prompt(task["prompt"])
        article_id = create_scheduled_article(article, platforms)
        publish_result = publish_article_to_platforms(article_id, platforms)
        result = {"article": article, "publish": publish_result, "manual": manual}
        if not publish_result.get("ok"):
            status = "partial_failed"
            message = "文章已生成，部分平台发布失败"
        else:
            message = "文章已生成并发布"
    except Exception as exc:
        status = "failed"
        message = str(exc)
        result = {"error": message, "manual": manual}

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    next_run = next_scheduled_at(
        task.get("frequency"),
        task.get("run_time"),
        task.get("day_of_week"),
        task.get("day_of_month"),
        datetime.now(),
    )
    conn = get_db()
    conn.execute(
        """
        UPDATE scheduled_task_runs
        SET article_id=?, status=?, message=?, result_json=?, finished_at=?
        WHERE id=?
        """,
        (article_id, status, message, json.dumps(result, ensure_ascii=False), now, run_id),
    )
    conn.execute(
        """
        UPDATE scheduled_tasks
        SET last_run_at=?, last_status=?, last_message=?, next_run_at=?, updated_at=?
        WHERE id=?
        """,
        (now, status, message, next_run, now, task_id),
    )
    conn.commit()
    conn.close()
    return {"ok": status != "failed", "status": status, "message": message, "article_id": article_id}


SCHEDULER_LOCK = threading.Lock()
SCHEDULER_STARTED = False


def scheduler_loop():
    while True:
        try:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn = get_db()
            rows = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT * FROM scheduled_tasks
                    WHERE enabled=1 AND next_run_at IS NOT NULL AND next_run_at!='' AND next_run_at<=?
                    ORDER BY next_run_at ASC
                    LIMIT 5
                    """,
                    (now,),
                ).fetchall()
            ]
            conn.close()
            for task in rows:
                with SCHEDULER_LOCK:
                    latest = get_db()
                    current = latest.execute("SELECT next_run_at FROM scheduled_tasks WHERE id=?", (task["id"],)).fetchone()
                    latest.close()
                    if not current or str(current["next_run_at"] or "") > now:
                        continue
                    run_scheduled_task(task["id"])
        except Exception:
            pass
        time.sleep(30)


def start_scheduler_once():
    global SCHEDULER_STARTED
    if SCHEDULER_STARTED:
        return
    SCHEDULER_STARTED = True
    threading.Thread(target=scheduler_loop, daemon=True).start()


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('logged_in'):
            return jsonify({'error': 'unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated

@app.route('/api/login', methods=['POST'])
def login():
    d = request.json or {}
    if d.get('username') == FIXED_USER['username'] and d.get('password') == FIXED_USER['password']:
        session['logged_in'] = True
        return jsonify({'ok': True})
    return jsonify({'error': '账号或密码错误'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'ok': True})

@app.route('/api/me')
def me():
    return jsonify({'logged_in': bool(session.get('logged_in')), 'username': 'admin'})

# ── Dashboard ──────────────────────────────────────────────────────────────────
@app.route('/api/dashboard')
@login_required
def dashboard():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    drafts = conn.execute("SELECT COUNT(*) FROM articles WHERE status='draft'").fetchone()[0]
    published = conn.execute("SELECT COUNT(*) FROM articles WHERE status='published'").fetchone()[0]
    platforms_on = conn.execute("SELECT COUNT(*) FROM platforms WHERE enabled=1").fetchone()[0]
    conn.close()
    return jsonify({'total': total, 'drafts': drafts, 'published': published, 'platforms_on': platforms_on})

# ── Articles ───────────────────────────────────────────────────────────────────
@app.route('/api/articles')
@login_required
def list_articles():
    conn = get_db()
    rows = conn.execute("SELECT * FROM articles ORDER BY updated_at DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/article-publications')
@login_required
def get_article_publications():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT
            ap.*,
            a.title AS article_title,
            a.status AS article_status
        FROM article_publications ap
        LEFT JOIN articles a ON a.id = ap.article_id
        ORDER BY ap.updated_at DESC
        LIMIT 200
        """
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/articles', methods=['POST'])
@login_required
def create_article():
    d = request.json
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO articles (title,content,status,platforms,cover_url,summary) VALUES (?,?,?,?,?,?)",
        (
            d.get('title','无标题'),
            d.get('content',''),
            d.get('status','draft'),
            json.dumps(d.get('platforms',[])),
            d.get('cover_url',''),
            d.get('summary',''),
        )
    )
    conn.commit()
    article = dict(conn.execute("SELECT * FROM articles WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()
    return jsonify(article)

@app.route('/api/articles/<int:aid>')
@login_required
def get_article(aid):
    conn = get_db()
    row = conn.execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "\u6587\u7ae0\u4e0d\u5b58\u5728"}), 404
    return jsonify(dict(row))

@app.route('/api/articles/<int:aid>', methods=['PUT'])
@login_required
def update_article(aid):
    d = request.json
    conn = get_db()
    fields, vals = [], []
    for k in ['title','content','status','platforms','cover_url','summary']:
        if k in d:
            fields.append(f"{k}=?")
            vals.append(json.dumps(d[k]) if k=='platforms' else d[k])
    if not fields:
        conn.close()
        return jsonify({"error": "没有可更新的字段"}), 400
    vals += [datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aid]
    conn.execute(f"UPDATE articles SET {','.join(fields)},updated_at=? WHERE id=?", vals)
    conn.commit()
    article = dict(conn.execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone())
    conn.close()
    return jsonify(article)

@app.route('/api/articles/<int:aid>', methods=['DELETE'])
@login_required
def delete_article(aid):
    conn = get_db()
    conn.execute("DELETE FROM articles WHERE id=?", (aid,))
    conn.commit(); conn.close()
    return jsonify({'ok': True})

# ── Platforms ──────────────────────────────────────────────────────────────────
@app.route('/api/uploads', methods=['POST'])
@login_required
def upload_file():
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({"error": "请选择要上传的图片"}), 400

    original = secure_filename(file.filename)
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        return jsonify({"error": "仅支持 jpg、png、gif、webp、bmp 图片"}), 400

    filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}{suffix}"
    file.save(UPLOADS_DIR / filename)
    return jsonify({"ok": True, "url": f"/api/uploads/{filename}"})

@app.route('/api/uploads/<path:filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(UPLOADS_DIR, filename)

@app.route('/api/scheduled-tasks')
@login_required
def list_scheduled_tasks():
    conn = get_db()
    tasks = [dict(row) for row in conn.execute("SELECT * FROM scheduled_tasks ORDER BY updated_at DESC").fetchall()]
    runs = [dict(row) for row in conn.execute(
        """
        SELECT r.*, a.title AS article_title
        FROM scheduled_task_runs r
        LEFT JOIN articles a ON a.id = r.article_id
        ORDER BY r.started_at DESC
        LIMIT 80
        """
    ).fetchall()]
    conn.close()
    for task in tasks:
        task["platforms"] = read_json(task.get("platforms"), [])
        task["runs"] = [run for run in runs if run["task_id"] == task["id"]][:5]
    return jsonify({"tasks": tasks, "platforms": ensure_platform_records()})


@app.route('/api/scheduled-tasks', methods=['POST'])
@login_required
def create_scheduled_task():
    payload = normalize_scheduled_task_payload(request.json or {})
    if not payload["prompt"]:
        return jsonify({"error": "请填写文章生成提示词"}), 400
    if not payload["platforms"]:
        return jsonify({"error": "请选择发布平台"}), 400
    next_run = next_scheduled_at(
        payload["frequency"],
        payload["run_time"],
        payload["day_of_week"],
        payload["day_of_month"],
    )
    conn = get_db()
    cur = conn.execute(
        """
        INSERT INTO scheduled_tasks (
            name, prompt, platforms, frequency, run_time, day_of_week, day_of_month,
            enabled, next_run_at, updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?,datetime('now','localtime'))
        """,
        (
            payload["name"],
            payload["prompt"],
            json.dumps(payload["platforms"], ensure_ascii=False),
            payload["frequency"],
            payload["run_time"],
            payload["day_of_week"],
            payload["day_of_month"],
            payload["enabled"],
            next_run,
        ),
    )
    conn.commit()
    task = dict(conn.execute("SELECT * FROM scheduled_tasks WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()
    task["platforms"] = read_json(task.get("platforms"), [])
    return jsonify(task)


@app.route('/api/scheduled-tasks/<int:task_id>', methods=['PUT'])
@login_required
def update_scheduled_task(task_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM scheduled_tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "任务不存在"}), 404
    existing = dict(row)
    existing["platforms"] = read_json(existing.get("platforms"), [])
    payload = normalize_scheduled_task_payload(request.json or {}, existing)
    if not payload["prompt"]:
        conn.close()
        return jsonify({"error": "请填写文章生成提示词"}), 400
    if not payload["platforms"]:
        conn.close()
        return jsonify({"error": "请选择发布平台"}), 400
    next_run = next_scheduled_at(
        payload["frequency"],
        payload["run_time"],
        payload["day_of_week"],
        payload["day_of_month"],
    )
    conn.execute(
        """
        UPDATE scheduled_tasks
        SET name=?, prompt=?, platforms=?, frequency=?, run_time=?, day_of_week=?,
            day_of_month=?, enabled=?, next_run_at=?, updated_at=datetime('now','localtime')
        WHERE id=?
        """,
        (
            payload["name"],
            payload["prompt"],
            json.dumps(payload["platforms"], ensure_ascii=False),
            payload["frequency"],
            payload["run_time"],
            payload["day_of_week"],
            payload["day_of_month"],
            payload["enabled"],
            next_run,
            task_id,
        ),
    )
    conn.commit()
    task = dict(conn.execute("SELECT * FROM scheduled_tasks WHERE id=?", (task_id,)).fetchone())
    conn.close()
    task["platforms"] = read_json(task.get("platforms"), [])
    return jsonify(task)


@app.route('/api/scheduled-tasks/<int:task_id>', methods=['DELETE'])
@login_required
def delete_scheduled_task(task_id):
    conn = get_db()
    conn.execute("DELETE FROM scheduled_task_runs WHERE task_id=?", (task_id,))
    conn.execute("DELETE FROM scheduled_tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route('/api/scheduled-tasks/<int:task_id>/run', methods=['POST'])
@login_required
def run_scheduled_task_api(task_id):
    result = run_scheduled_task(task_id, manual=True)
    return jsonify(result), 200 if result.get("ok") else 409


@app.route('/api/platforms')
@login_required
def list_platforms():
    from platform_auth import account_data_from_saved_cookies, credential_status

    rows = ensure_platform_records()
    result = []
    for row in rows:
        key = row["key"]
        cfg = normalize_platform_config(key, read_json(row.get("config"), {}))
        status = credential_status(key)
        authorized = status == "valid"
        account_data = cfg.get("account_data") if isinstance(cfg.get("account_data"), dict) else {}
        if authorized and not account_data:
            saved_account = account_data_from_saved_cookies(key)
            if saved_account:
                cfg["account"] = saved_account.get("account") or cfg.get("account", "")
                cfg["account_data"] = saved_account.get("account_data") or {}
                update_platform_account_data(key, cfg.get("account", ""), cfg.get("account_data"))
                row["config"] = json.dumps(cfg, ensure_ascii=False)
                account_data = cfg.get("account_data") if isinstance(cfg.get("account_data"), dict) else {}
        if status == "expired":
            cfg["account"] = ""
            cfg["account_data"] = {}
        result.append({
            "id": row["id"],
            "key": key,
            "name": platform_label(key),
            "enabled": row["enabled"],
            "config": json.dumps(cfg, ensure_ascii=False),
            "modes": platform_modes(key),
            "mode_labels": MODE_LABELS,
            "authorized": authorized,
            "credential_status": status,
        })
    return jsonify(result)


def ensure_platform_records():
    conn = get_db()
    rows = [dict(row) for row in conn.execute("SELECT * FROM platforms ORDER BY id").fetchall()]
    used = set()
    result = []

    for index, meta in enumerate(PLATFORMS):
        key = meta["key"]
        row = next(
            (
                item for item in rows
                if item["id"] not in used
                and normalize_platform(read_json(item.get("config"), {}).get("key") or item.get("name")) == key
            ),
            None,
        )
        if row is None and index < len(rows) and rows[index]["id"] not in used:
            row = rows[index]

        if row is None:
            cfg = normalize_platform_config(key, {"account": "", "token": ""})
            cur = conn.execute(
                "INSERT INTO platforms (name, enabled, config) VALUES (?,?,?)",
                (meta["name"], 1, json.dumps(cfg, ensure_ascii=False)),
            )
            row = {"id": cur.lastrowid, "name": meta["name"], "enabled": 1, "config": json.dumps(cfg, ensure_ascii=False)}
        else:
            used.add(row["id"])
            cfg = normalize_platform_config(key, read_json(row.get("config"), {}))
            conn.execute(
                "UPDATE platforms SET name=?, config=? WHERE id=?",
                (meta["name"], json.dumps(cfg, ensure_ascii=False), row["id"]),
            )
            row = {**row, "name": meta["name"], "config": json.dumps(cfg, ensure_ascii=False)}

        result.append({
            "id": row["id"],
            "key": key,
            "name": meta["name"],
            "enabled": row.get("enabled", 1),
            "config": row.get("config") or "{}",
        })

    conn.commit()
    conn.close()
    return result

@app.route('/api/platforms/<int:pid>', methods=['PUT'])
@login_required
def update_platform(pid):
    d = request.json or {}
    cfg = read_json(d.get("config"), {})
    key = normalize_platform(d.get("key") or cfg.get("key"))
    if not platform_record_meta(key):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    cfg = normalize_platform_config(key, cfg)
    error = validate_platform_config(key, cfg)
    if error:
        return jsonify({"error": error}), 400
    conn = get_db()
    conn.execute("UPDATE platforms SET enabled=?,config=? WHERE id=?",
        (d.get('enabled',1), json.dumps(cfg, ensure_ascii=False), pid))
    conn.commit(); conn.close()
    return jsonify({'ok': True})

# ── Stats ──────────────────────────────────────────────────────────────────────
@app.route('/api/platforms/authorize', methods=['POST'])
@login_required
def authorize_managed_platform():
    d = request.json or {}
    platform = normalize_platform(d.get("platform") or d.get("key"))
    from platform_auth import authorize, platform_meta

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    if normalize_mode(platform, get_platform_config(platform).get("mode")) == "api":
        return jsonify({"error": "API \u63a5\u5165\u7684\u5e73\u53f0\u4e0d\u9700\u8981\u626b\u7801\u767b\u5f55"}), 400

    def stream():
        def evt(payload):
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        import asyncio
        import queue
        import threading

        events = queue.Queue()
        result = [None]

        def on_status(message):
            events.put({"type": "status", "text": message})

        def on_preview(preview):
            events.put({"type": "preview", **preview})

        def on_qr(qr):
            events.put({"type": "qr", **qr})

        def run_in_thread():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result[0] = loop.run_until_complete(
                    authorize(platform, on_status=on_status, on_preview=on_preview, on_qr=on_qr)
                )
                if result[0] and result[0].get("ok"):
                    update_platform_account_data(
                        platform,
                        result[0].get("account") or "",
                        result[0].get("account_data"),
                    )
            except Exception as exc:
                result[0] = {"ok": False, "error": str(exc) or "\u6388\u6743\u5931\u8d25"}
            finally:
                loop.close()

        worker = threading.Thread(target=run_in_thread, daemon=True)
        worker.start()

        while worker.is_alive():
            try:
                yield evt(events.get(timeout=0.5))
            except queue.Empty:
                pass
        worker.join()

        while not events.empty():
            yield evt(events.get_nowait())

        yield evt({"type": "done", **(result[0] or {"ok": False, "error": "\u6388\u6743\u5931\u8d25"})})

    return Response(
        stream_with_context(stream()),
        mimetype='text/event-stream',
        headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache'},
    )


@app.route('/api/platforms/control', methods=['POST'])
@login_required
def control_managed_platform():
    d = request.json or {}
    platform = normalize_platform(d.get("platform") or d.get("key"))
    from platform_auth import platform_meta, send_control

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    if normalize_mode(platform, get_platform_config(platform).get("mode")) == "api":
        return jsonify({"error": "API \u63a5\u5165\u7684\u5e73\u53f0\u6ca1\u6709\u6d4f\u89c8\u5668\u53ef\u64cd\u4f5c"}), 400

    action = d.get("action")
    if action == "click":
        try:
            command = {"action": "click", "x": float(d.get("x")), "y": float(d.get("y"))}
        except (TypeError, ValueError):
            return jsonify({"error": "\u5750\u6807\u65e0\u6548"}), 400
    elif action == "open_creator":
        if platform != "zhihu":
            return jsonify({"error": "\u8be5\u5e73\u53f0\u6ca1\u6709\u521b\u4f5c\u4e2d\u5fc3\u5feb\u6377\u5165\u53e3"}), 400
        command = {"action": "open_url", "url": "https://www.zhihu.com/creator"}
    elif action in {"type", "press"}:
        command = {"action": action, "text": d.get("text"), "key": d.get("key")}
    else:
        return jsonify({"error": "\u64cd\u4f5c\u65e0\u6548"}), 400

    result = send_control(platform, command)
    return jsonify(result), 200 if result.get("ok") else 409


@app.route('/api/platforms/profile/refresh', methods=['POST'])
@login_required
def refresh_managed_platform_profile():
    d = request.json or {}
    platform = normalize_platform(d.get("platform") or d.get("key"))
    from platform_auth import platform_meta, refresh_account_profile

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    if normalize_mode(platform, get_platform_config(platform).get("mode")) == "api":
        return jsonify({"error": "API \u63a5\u5165\u7684\u5e73\u53f0\u8bf7\u901a\u8fc7 API \u914d\u7f6e\u8bfb\u53d6\u8d26\u53f7\u8d44\u6599"}), 400

    import asyncio
    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(refresh_account_profile(platform))
    finally:
        loop.close()

    if result.get("ok"):
        update_platform_account_data(
            platform,
            result.get("account") or "",
            result.get("account_data"),
        )
        return jsonify(result)
    return jsonify(result), 409


@app.route('/api/platforms/logout', methods=['POST'])
@login_required
def logout_managed_platform():
    d = request.json or {}
    platform = normalize_platform(d.get("platform") or d.get("key"))
    from platform_auth import clear_authorization, platform_meta

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400

    result = clear_authorization(platform)
    if result.get("ok"):
        clear_platform_account_data(platform)
        return jsonify(result)
    return jsonify(result), 409


@app.route('/api/platforms/status/start', methods=['POST'])
@login_required
def start_platform_status():
    d = request.json or {}
    platform = normalize_platform(d.get("platform") or d.get("key"))
    from platform_auth import platform_meta, start_status_session

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    if normalize_mode(platform, get_platform_config(platform).get("mode")) == "api":
        return jsonify({"error": "API \u63a5\u5165\u7684\u5e73\u53f0\u4e0d\u9700\u8981\u542f\u52a8\u6d4f\u89c8\u5668\u753b\u9762"}), 400

    result = start_status_session(platform)
    return jsonify(result), 200 if result.get("ok") else 409


@app.route('/api/platforms/stream')
@login_required
def stream_managed_platform():
    platform = normalize_platform(request.args.get("platform"))
    from platform_auth import mjpeg_frames, platform_meta

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    if normalize_mode(platform, get_platform_config(platform).get("mode")) == "api":
        return jsonify({"error": "API \u63a5\u5165\u7684\u5e73\u53f0\u4e0d\u63d0\u4f9b\u6d4f\u89c8\u5668\u753b\u9762"}), 400

    return Response(
        stream_with_context(mjpeg_frames(platform)),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache'},
    )


@app.route('/api/publish/stream')
@login_required
def stream_publish_platform():
    platform = normalize_platform(request.args.get("platform"))
    from platform_auth import mjpeg_frames, platform_meta

    if not platform_meta(platform):
        return jsonify({"error": "\u672a\u77e5\u5e73\u53f0"}), 400
    if normalize_mode(platform, get_platform_config(platform).get("mode")) == "api":
        return jsonify({"error": "API \u63a5\u5165\u7684\u5e73\u53f0\u4e0d\u63d0\u4f9b\u53d1\u5e03\u753b\u9762"}), 400

    return Response(
        stream_with_context(mjpeg_frames(platform, purpose="publish")),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache'},
    )

@app.route('/api/stats')
@login_required
def get_stats():
    conn = get_db()
    rows = conn.execute("SELECT * FROM stats ORDER BY date DESC LIMIT 120").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

# ── AI endpoints ───────────────────────────────────────────────────────────────
@app.route('/api/platform-metrics')
@login_required
def get_platform_metrics():
    metrics = platform_metric_rows()
    return jsonify({
        "platforms": metrics,
        "summary": {
            "enabled": sum(1 for item in metrics if item["enabled"]),
            "authorized": sum(1 for item in metrics if item["authorized"]),
            "profile_ok": sum(1 for item in metrics if item["profile_ok"]),
            "followers": sum(item["followers"] for item in metrics),
            "following": sum(item["following"] for item in metrics),
        },
    })

@app.route('/api/ai/rewrite', methods=['POST'])
@login_required
def ai_rewrite():
    d = request.json
    content = d.get('content','')
    platform = d.get('platform','微信公众号')

    STYLES = {
        '微信公众号': '正式、段落分明、适合深度阅读、有小标题、结尾有总结',
        '知乎': '有观点有论据、逻辑清晰、问答风格、引用数据支撑、专业感',
        '小红书': '口语化、短句、多用换行、加emoji、结尾加3-5个#话题标签、有种草感',
        '微博': '140字以内、直接有力、情绪感强、可以加话题和@'
    }
    style = STYLES.get(platform, '通用风格')

    prompt = f"""将以下内容改写为适合{platform}平台的风格。
风格要求：{style}

原文：
{content}

只输出改写后的内容，不要其他说明。"""

    def stream():
        def evt(d): return f"data: {json.dumps(d, ensure_ascii=False)}\n\n"
        try:
            result = chat([{"role":"user","content":prompt}], max_tokens=1500)
            yield evt({"type":"done","content":result})
        except Exception as e:
            yield evt({"type":"error","text":str(e)})

    return Response(stream_with_context(stream()), mimetype='text/event-stream',
                    headers={"X-Accel-Buffering":"no","Cache-Control":"no-cache"})

@app.route('/api/ai/create', methods=['POST'])
@login_required
def ai_create():
    d = request.json
    prompt_text = d.get('prompt','')

    prompt = f"""根据以下一句话描述，创作一篇完整的文章。
描述：{prompt_text}

要求：有标题、有正文（300-500字）、内容完整。
输出格式：
标题：xxx
正文：xxx"""

    def stream():
        def evt(d): return f"data: {json.dumps(d, ensure_ascii=False)}\n\n"
        try:
            result = chat([{"role":"user","content":prompt}], max_tokens=2000)
            yield evt({"type":"done","content":result})
        except Exception as e:
            yield evt({"type":"error","text":str(e)})

    return Response(stream_with_context(stream()), mimetype='text/event-stream',
                    headers={"X-Accel-Buffering":"no","Cache-Control":"no-cache"})

@app.route('/api/ai/review', methods=['POST'])
@login_required
def ai_review():
    """AI 昨日数据复盘"""
    conn = get_db()
    stats = conn.execute("SELECT * FROM stats ORDER BY date DESC LIMIT 8").fetchall()
    conn.close()

    stats_text = "\n".join([f"{r['platform']} {r['date']}: 粉丝+{r['fans']}, 点赞{r['likes']}, 浏览{r['views']}" for r in stats])
    prompt = f"""以下是内容创作者昨日的数据，请给出简短的复盘分析（150字以内）：
{stats_text}

分析要点：整体表现、表现最好的平台、改进建议。语气专业但简洁。"""

    try:
        result = chat([{"role":"user","content":prompt}], max_tokens=300)
        return jsonify({"review": result})
    except Exception as e:
        return jsonify({"review": "暂时无法生成复盘，请稍后重试。"})

@app.route('/api/ai/agent', methods=['POST'])
@login_required
def ai_agent():
    """Global agent — context-aware assistant"""
    d = request.json
    question = d.get('question','')
    page = d.get('page','')
    context = d.get('context','')

    system = f"""你是一个内容创作助手Agent，正在帮助用户使用ContentForge内容管理平台。
当前页面：{page}
页面上下文：{context}

你可以帮助用户：分析数据、优化内容、制定发布策略、回答平台使用问题。
回答简洁，100字以内。"""

    try:
        result = chat([{"role":"system","content":system},{"role":"user","content":question}], max_tokens=300)
        return jsonify({"reply": result})
    except Exception as e:
        return jsonify({"reply": "抱歉，暂时无法回答。"})

# ── Settings ───────────────────────────────────────────────────────────────────
@app.route('/api/settings', methods=['GET'])
@login_required
def get_settings_api():
    return jsonify(get_settings())

@app.route('/api/settings', methods=['PUT'])
@login_required
def update_settings():
    d = request.json
    conn = get_db()
    for k, v in d.items():
        conn.execute("INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)", (k,v))
    conn.commit(); conn.close()
    return jsonify({'ok': True})

# ── Publish ────────────────────────────────────────────────────────────────────

@app.route('/api/publish/authorize', methods=['POST'])
@login_required
def authorize_platform():
    """启动浏览器让用户登录平台"""
    platform = request.json.get('platform')
    from publisher import PLATFORM_MAP, authorize
    key = PLATFORM_MAP.get(platform)
    if not key:
        return jsonify({'error': '未知平台'}), 400

    def stream():
        def evt(d): return f"data: {json.dumps(d, ensure_ascii=False)}\n\n"
        import asyncio
        loop = asyncio.new_event_loop()
        statuses = []

        def on_status(msg):
            statuses.append(msg)

        async def run():
            return await authorize(key, on_status=on_status)

        # Run in thread to avoid blocking
        import threading
        result = [None]
        def run_in_thread():
            result[0] = loop.run_until_complete(run())

        t = threading.Thread(target=run_in_thread)
        t.start()

        # Stream status updates
        import time
        last_idx = 0
        while t.is_alive():
            time.sleep(0.5)
            while last_idx < len(statuses):
                yield evt({'type': 'status', 'text': statuses[last_idx]})
                last_idx += 1
        t.join()

        yield evt({'type': 'done', **(result[0] or {'ok': False, 'error': '未知错误'})})

    return Response(stream_with_context(stream()), mimetype='text/event-stream',
                    headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache'})


@app.route('/api/publish/status', methods=['GET'])
@login_required
def publish_status():
    """检查各平台授权状态"""
    from publisher import is_authorized, PLATFORM_MAP
    return jsonify({
        name: is_authorized(key)
        for name, key in PLATFORM_MAP.items()
    })


@app.route('/api/publish/send-legacy', methods=['POST'])
@login_required
def publish_send():
    """发布文章到指定平台"""
    d = request.json
    article_id = d.get('article_id')
    platforms = d.get('platforms', [])
    if not platforms:
        return jsonify({'error': '请选择要发布的平台'}), 400

    conn = get_db()
    article = conn.execute('SELECT * FROM articles WHERE id=?', (article_id,)).fetchone()
    conn.close()
    if not article:
        return jsonify({'error': '文章不存在'}), 404

    article = dict(article)

    def stream():
        def evt(d): return f"data: {json.dumps(d, ensure_ascii=False)}\n\n"
        import asyncio
        from publisher import publish_to_platform

        results = {}
        for platform in platforms:
            existing = get_article_publication(article_id, platform)
            if existing:
                result = skipped_publication_result(article_id, platform, existing)
                results[platform] = result
                yield evt({'type': 'progress', 'platform': platform, 'text': result['message']})
                continue
            yield evt({'type': 'progress', 'platform': platform, 'text': f'正在发布到 {platform}...'})
            loop = asyncio.new_event_loop()
            result = loop.run_until_complete(
                publish_to_platform(platform, article['title'], article['content'])
            )
            loop.close()
            results[platform] = result
            if result.get("ok"):
                binding = record_article_publication(article_id, platform, result)
                if binding:
                    result["binding"] = binding
            status = '✓ 成功' if result.get('ok') else f'✗ {result.get("error","失败")}'
            yield evt({'type': 'progress', 'platform': platform, 'text': f'{platform}: {status}'})

        yield evt({'type': 'done', 'results': results})

    return Response(stream_with_context(stream()), mimetype='text/event-stream',
                    headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache'})


# ── Static ─────────────────────────────────────────────────────────────────────
@app.route('/api/publish/send', methods=['POST'])
@login_required
def publish_send_v2():
    d = request.json or {}
    article_id = d.get('article_id')
    platforms = d.get('platforms') or []
    if not article_id:
        return jsonify({'error': '缺少文章 ID'}), 400
    if not platforms:
        return jsonify({'error': '请选择要发布的平台'}), 400

    conn = get_db()
    article = conn.execute('SELECT * FROM articles WHERE id=?', (article_id,)).fetchone()
    conn.close()
    if not article:
        return jsonify({'error': '文章不存在'}), 404

    article = dict(article)

    def stream():
        def evt(payload):
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        import asyncio
        from publisher import publish_to_platform

        results = {}
        for platform in platforms:
            existing = get_article_publication(article_id, platform)
            if existing:
                result = skipped_publication_result(article_id, platform, existing)
                results[platform] = result
                yield evt({'type': 'progress', 'platform': platform, 'text': result['message']})
                continue
            label = platform_label(platform)
            config = get_platform_config(platform)
            mode = normalize_mode(platform, config.get("mode"))
            preview = mode != "api"
            if preview:
                yield evt({
                    'type': 'preview',
                    'platform': platform,
                    'label': label,
                    'url': f'/api/publish/stream?platform={platform}&t={int(time.time() * 1000)}',
                })
            yield evt({'type': 'progress', 'platform': platform, 'text': f'正在发布到 {label}...'})

            result = None
            result_queue = queue.Queue(maxsize=1)
            progress_queue = queue.Queue()

            def publish_worker():
                loop = asyncio.new_event_loop()
                def on_publish_progress(text):
                    progress_queue.put(str(text or ""))
                try:
                    result_queue.put(loop.run_until_complete(
                        publish_to_platform(
                            platform,
                            article.get('title') or '',
                            article.get('content') or '',
                            cover_url=article.get('cover_url') or '',
                            summary=article.get('summary') or '',
                            config=config,
                            preview=preview,
                            on_progress=on_publish_progress,
                        )
                    ))
                except Exception as exc:
                    result_queue.put({"ok": False, "error": str(exc)})
                finally:
                    loop.close()

            worker = threading.Thread(target=publish_worker, daemon=True)
            worker.start()
            started_at = time.time()
            while worker.is_alive():
                worker.join(timeout=8)
                while True:
                    try:
                        progress_text = progress_queue.get_nowait()
                    except queue.Empty:
                        break
                    if progress_text:
                        yield evt({'type': 'progress', 'platform': platform, 'text': f'{label}: {progress_text}'})
                if not worker.is_alive():
                    break
                if time.time() - started_at > 120:
                    result = {"ok": False, "error": f"{label} \u53d1\u5e03\u8d85\u65f6\uff0c\u8bf7\u5230\u5e73\u53f0\u72b6\u6001\u9875\u786e\u8ba4\u9875\u9762\u662f\u5426\u5361\u4f4f"}
                    break
                yield evt({'type': 'progress', 'platform': platform, 'text': f'{label}: \u4ecd\u5728\u5904\u7406\uff0c\u8bf7\u7a0d\u7b49...'})
            if result is None:
                while True:
                    try:
                        progress_text = progress_queue.get_nowait()
                    except queue.Empty:
                        break
                    if progress_text:
                        yield evt({'type': 'progress', 'platform': platform, 'text': f'{label}: {progress_text}'})
                try:
                    result = result_queue.get_nowait()
                except queue.Empty:
                    result = {"ok": False, "error": f"{label} \u53d1\u5e03\u672a\u8fd4\u56de\u7ed3\u679c"}

            results[platform] = result
            if result.get("ok"):
                binding = record_article_publication(article_id, platform, result)
                if binding:
                    result["binding"] = binding
            status = (result.get('message') or '发布成功') if result.get('ok') else result.get('error', '发布失败')
            yield evt({'type': 'progress', 'platform': platform, 'text': f'{label}: {status}'})
            if preview:
                yield evt({'type': 'preview_done', 'platform': platform})

        yield evt({'type': 'done', 'results': results})

    return Response(
        stream_with_context(stream()),
        mimetype='text/event-stream',
        headers={'X-Accel-Buffering': 'no', 'Cache-Control': 'no-cache'},
    )

@app.route('/')
def serve():
    return jsonify({"ok": True, "name": "ContentForge API"})

if __name__ == '__main__':
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        start_scheduler_once()
    app.run(debug=True, port=5000, threaded=True)


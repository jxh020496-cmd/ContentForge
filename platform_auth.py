import asyncio
import json
import queue
import threading
import time
import base64
import re
import html
import shutil
from pathlib import Path

from playwright.async_api import async_playwright

COOKIES_DIR = Path(__file__).parent / "cookies"
COOKIES_DIR.mkdir(exist_ok=True)
BROWSER_PROFILES_DIR = Path(__file__).parent / "browser_profiles"
BROWSER_PROFILES_DIR.mkdir(exist_ok=True)
ACTIVE_SESSIONS = {}
VIEWPORT = {"width": 1280, "height": 820}
PLACEHOLDER_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAX/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIQAxAAAAH/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oACAEBAAEFAqf/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oACAEDAQE/AUf/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oACAECAQE/AUf/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oACAEBAAY/Aqf/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oACAEBAAE/IV//2gAMAwEAAgADAAAAEP/EFBQRAQAAAAAAAAAAAAAAAAAAABD/2gAIAQMBAT8QH//EFBQRAQAAAAAAAAAAAAAAAAAAABD/2gAIAQIBAT8QH//EFBABAQAAAAAAAAAAAAAAAAAAABD/2gAIAQEAAT8QH//Z"
)

PLATFORMS = [
    {"key": "wechat", "name": "\u5fae\u4fe1", "login_url": "https://mp.weixin.qq.com"},
    {"key": "zhihu", "name": "\u77e5\u4e4e", "login_url": "https://www.zhihu.com/signin"},
    {"key": "xiaohongshu", "name": "\u5c0f\u7ea2\u4e66", "login_url": "https://www.xiaohongshu.com/login"},
    {
        "key": "weibo",
        "name": "\u5fae\u535a",
        "login_url": "https://passport.weibo.com/sso/signin?entry=miniblog&source=miniblog&url=https%3A%2F%2Fweibo.com%2F",
    },
]

AUTH_COOKIE_NAMES = {
    "wechat": {"slave_user", "slave_sid", "bizuin", "data_bizuin", "data_ticket"},
    "zhihu": {"z_c0"},
    "xiaohongshu": {"web_session"},
    "weibo": {"SUB", "SUBP", "SSOLoginState"},
}

ALIASES = {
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
    value = (value or "").strip()
    return ALIASES.get(value, value)


def session_id(key, purpose="status"):
    return f"{purpose}:{normalize_platform(key)}"


def platform_meta(key):
    key = normalize_platform(key)
    return next((item for item in PLATFORMS if item["key"] == key), None)


def cookies_path(key):
    return COOKIES_DIR / f"{normalize_platform(key)}.json"


def browser_profile_dir(key):
    path = BROWSER_PROFILES_DIR / normalize_platform(key)
    path.mkdir(parents=True, exist_ok=True)
    return path


def is_authorized(key):
    path = cookies_path(key)
    if not path.exists():
        return False
    try:
        cookies = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return isinstance(cookies, list) and has_auth_cookie(cookies, key)


def credential_status(key):
    path = cookies_path(key)
    if not path.exists():
        return "missing"
    try:
        cookies = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return "expired"
    if not isinstance(cookies, list) or not has_auth_cookie(cookies, key):
        return "expired"
    return "valid"


def clear_authorization(key):
    key = normalize_platform(key)
    path = cookies_path(key)
    profile_path = BROWSER_PROFILES_DIR / key
    try:
        if path.exists():
            path.unlink()
        if profile_path.exists():
            shutil.rmtree(profile_path, ignore_errors=True)
    except Exception:
        return {"ok": False, "error": "\u5220\u9664\u767b\u5f55\u51ed\u8bc1\u5931\u8d25"}
    close_session(key, "auth")
    close_session(key, "status")
    close_session(key, "publish")
    return {"ok": True, "platform": key}


def cookie_is_active(cookie):
    expires = cookie.get("expires") if isinstance(cookie, dict) else None
    if not expires:
        return True
    try:
        expires = float(expires)
    except (TypeError, ValueError):
        return True
    return expires < 0 or expires > time.time()


def has_auth_cookie(cookies, key):
    names = AUTH_COOKIE_NAMES.get(normalize_platform(key), set())
    if not names:
        return bool(cookies)
    cookie_names = {
        cookie.get("name")
        for cookie in cookies
        if (
            isinstance(cookie, dict)
            and cookie.get("name") in names
            and cookie.get("value")
            and cookie_is_active(cookie)
        )
    }
    if normalize_platform(key) == "wechat":
        return bool({"slave_user", "slave_sid"} & cookie_names) or "bizuin" in cookie_names
    return bool(cookie_names)


async def save_cookies(context, key):
    cookies = await context.cookies()
    cookies_path(key).write_text(json.dumps(cookies, ensure_ascii=False, indent=2), encoding="utf-8")
    return cookies


def mask_value(value, keep=6):
    value = str(value or "")
    if len(value) <= keep * 2:
        return value
    return f"{value[:keep]}...{value[-keep:]}"


def cookie_value(cookies, *names):
    wanted = set(names)
    for cookie in cookies:
        if isinstance(cookie, dict) and cookie.get("name") in wanted and cookie.get("value"):
            return str(cookie.get("value"))
    return ""


def normalize_metric(value):
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        return str(int(value))
    text = str(value).strip()
    if not text:
        return ""
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([万wWkK]?)", text.replace(",", ""))
    if not match:
        return text
    number = float(match.group(1))
    unit = match.group(2).lower()
    if unit in {"万", "w"}:
        number *= 10000
    elif unit == "k":
        number *= 1000
    return str(int(number))


def find_profile_by_keys(data, keys):
    wanted = {key.lower() for key in keys}
    if isinstance(data, dict):
        for key, value in data.items():
            if str(key).lower() in wanted:
                if isinstance(value, str) and value.strip():
                    return value.strip()
                if isinstance(value, (int, float)):
                    return str(value)
        for value in data.values():
            found = find_profile_by_keys(value, keys)
            if found:
                return found
    if isinstance(data, list):
        for item in data[:60]:
            found = find_profile_by_keys(item, keys)
            if found:
                return found
    return ""


def find_profile_by_fragments(data, fragments):
    fragments = [item.lower() for item in fragments]
    if isinstance(data, dict):
        for key, value in data.items():
            key_text = str(key).lower()
            if any(fragment in key_text for fragment in fragments):
                if isinstance(value, str) and value.strip():
                    return value.strip()
                if isinstance(value, (int, float)):
                    return str(value)
        for value in data.values():
            found = find_profile_by_fragments(value, fragments)
            if found:
                return found
    if isinstance(data, list):
        for item in data[:60]:
            found = find_profile_by_fragments(item, fragments)
            if found:
                return found
    return ""


def text_value_from_patterns(text, patterns):
    text = text or ""
    for pattern in patterns:
        match = re.search(pattern, text, re.I | re.S)
        if match:
            return html.unescape(match.group(1)).strip()
    return ""


def metric_from_text(text, labels):
    text = re.sub(r"\s+", " ", text or "")
    for label in labels:
        patterns = [
            rf"{label}\s*[:：]?\s*([0-9][0-9,.]*\s*[万wWkK]?)",
            rf"([0-9][0-9,.]*\s*[万wWkK]?)\s*{label}",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return normalize_metric(match.group(1))
    return ""


def usable_account_name(value, key=""):
    key = normalize_platform(key)
    text = html.unescape(str(value or "")).strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*[-_|]\s*(微信公众平台|公众平台|知乎|小红书|微博).*$", "", text).strip()
    if not text:
        return ""
    invalid = {"首页", "主页", "登录", "扫码登录", "微信公众平台", "公众平台"}
    if text in invalid:
        return ""
    if key == "wechat" and (text.startswith("首页") or text.startswith("微信公众平台")):
        return ""
    return text


def account_name_near_avatar(candidates, key="wechat"):
    stop_words = {
        "首页",
        "设置",
        "认证",
        "通知",
        "刷新",
        "详情",
        "管理",
        "公众号",
        "微信公众平台",
        "服务号",
        "订阅号",
    }
    for item in candidates or []:
        text = item.get("text") if isinstance(item, dict) else ""
        lines = [usable_account_name(line, key) for line in re.split(r"[\n\r]+", text or "")]
        lines = [line for line in lines if line and line not in stop_words]
        for line in lines:
            if 2 <= len(line) <= 40 and not re.search(r"(AppID|原始ID|微信号|帐号|账号|粉丝|关注|用户|认证|设置)", line, re.I):
                return line
    return ""


async def collect_platform_api_profile(page, key):
    key = normalize_platform(key)
    try:
        return await page.evaluate(
            """async ({ key }) => {
                const safeJson = async (url) => {
                    try {
                        const res = await fetch(url, {
                            credentials: 'include',
                            headers: { 'Accept': 'application/json,text/plain,*/*' },
                        });
                        const text = await res.text();
                        try { return { url, json: JSON.parse(text) }; }
                        catch (_) { return { url, text: text.slice(0, 120000) }; }
                    } catch (error) {
                        return { url, error: String(error && error.message || error) };
                    }
                };
                const body = document.body && document.body.innerHTML || '';
                const token =
                    new URL(location.href).searchParams.get('token') ||
                    (body.match(/[?&]token=(\\d+)/) || [])[1] ||
                    '';
                const uid =
                    (window.$CONFIG && (window.$CONFIG.uid || window.$CONFIG.id)) ||
                    (window.__CONFIG__ && (window.__CONFIG__.uid || window.__CONFIG__.id)) ||
                    '';
                const results = [];
                if (key === 'zhihu') {
                    results.push(await safeJson('/api/v4/me?include=avatar_url,name,url_token,follower_count,following_count,answer_count,articles_count'));
                }
                if (key === 'xiaohongshu') {
                    results.push(await safeJson('/api/sns/web/v1/user/selfinfo'));
                    results.push(await safeJson('https://edith.xiaohongshu.com/api/sns/web/v1/user/selfinfo'));
                }
                if (key === 'weibo' && uid) {
                    results.push(await safeJson(`/ajax/profile/info?uid=${encodeURIComponent(uid)}`));
                    results.push(await safeJson(`/ajax/profile/detail?uid=${encodeURIComponent(uid)}`));
                }
                if (key === 'wechat' && token) {
                    results.push(await safeJson(`/cgi-bin/home?t=home/index&lang=zh_CN&token=${encodeURIComponent(token)}`));
                    results.push(await safeJson(`/cgi-bin/settingpage?t=setting/index&action=index&token=${encodeURIComponent(token)}&lang=zh_CN`));
                    results.push(await safeJson(`/misc/useranalysis?action=get_user_analysis_summary&token=${encodeURIComponent(token)}&lang=zh_CN&f=json`));
                }
                return { token, uid, results };
            }""",
            {"key": key},
        )
    except Exception:
        return {"results": []}

def profile_field(label, value):
    return {"label": label, "value": str(value).strip() if value is not None else ""}


def platform_profile_fields(key, values):
    key = normalize_platform(key)
    if key == "wechat":
        return [
            profile_field("原创内容", values.get("original_content")),
            profile_field("总用户数", values.get("total_users")),
        ]
    if key == "zhihu":
        return [
            profile_field("回答", values.get("answers")),
            profile_field("文章", values.get("articles")),
            profile_field("粉丝", values.get("followers")),
            profile_field("关注", values.get("following")),
        ]
    if key == "xiaohongshu":
        return [
            profile_field("小红书号", values.get("user_id")),
            profile_field("笔记", values.get("notes")),
            profile_field("粉丝", values.get("followers")),
            profile_field("关注", values.get("following")),
            profile_field("获赞与收藏", values.get("liked")),
        ]
    if key == "weibo":
        return [
            profile_field("微博", values.get("posts")),
            profile_field("粉丝", values.get("followers")),
            profile_field("关注", values.get("following")),
        ]
    return [
        profile_field("粉丝", values.get("followers")),
        profile_field("关注", values.get("following")),
    ]


def build_account_data(
    key,
    cookies,
    username="",
    user_id="",
    avatar_url="",
    followers="",
    following="",
    title="",
    url="",
    raw_text="",
    extra=None,
):
    key = normalize_platform(key)
    extra = dict(extra or {})
    if key == "wechat":
        user_id = user_id or cookie_value(cookies, "bizuin", "data_bizuin", "slave_user", "wxuin")
    elif key == "zhihu":
        user_id = user_id or cookie_value(cookies, "q_c1", "_zap")
    elif key == "xiaohongshu":
        user_id = user_id or cookie_value(cookies, "webId", "gid", "a1")
    elif key == "weibo":
        user_id = user_id or cookie_value(cookies, "SSOLoginState", "ALF")

    title = re.sub(r"\s+", " ", title or "").strip()
    username = usable_account_name(username, key)
    title_name = usable_account_name(title, key)
    followers = normalize_metric(followers) or metric_from_text(raw_text, ["粉丝", "followers", "粉丝数"])
    following = normalize_metric(following) or metric_from_text(raw_text, ["关注", "following", "关注数"])
    values = {
        "user_id": user_id,
        "followers": followers,
        "following": following,
        "total_users": normalize_metric(extra.get("total_users")) or metric_from_text(raw_text, ["总用户数", "总用户", "用户总数"]),
        "original_content": normalize_metric(extra.get("original_content")) or metric_from_text(raw_text, ["原创内容", "原创文章", "原创"]),
        "answers": normalize_metric(extra.get("answers")) or metric_from_text(raw_text, ["回答", "回答数"]),
        "articles": normalize_metric(extra.get("articles")) or metric_from_text(raw_text, ["文章", "文章数"]),
        "notes": normalize_metric(extra.get("notes")) or metric_from_text(raw_text, ["笔记", "笔记数"]),
        "liked": normalize_metric(extra.get("liked")) or metric_from_text(raw_text, ["获赞与收藏", "获赞", "收藏"]),
        "posts": normalize_metric(extra.get("posts")) or metric_from_text(raw_text, ["微博", "微博数"]),
    }
    fields = platform_profile_fields(key, values)
    profile_ok = bool(username or avatar_url or any(item.get("value") for item in fields))
    account = username or title_name or platform_meta(key)["name"]
    return {
        "account": account,
        "account_data": {
            "profile_ok": profile_ok,
            "name": username,
            "username": username,
            "avatar_url": avatar_url,
            "fields": fields,
            "followers_count": followers,
            "following_count": following,
            "user_id": user_id,
            "page_title": title,
            "url": url or "",
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


def account_data_from_saved_cookies(key):
    path = cookies_path(key)
    if not path.exists():
        return {}
    try:
        cookies = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(cookies, list) or not has_auth_cookie(cookies, key):
        return {}
    return {}


def find_profile_value(data, keys):
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, (int, float)):
                return str(value)
        for value in data.values():
            found = find_profile_value(value, keys)
            if found:
                return found
    if isinstance(data, list):
        for item in data[:30]:
            found = find_profile_value(item, keys)
            if found:
                return found
    return ""


async def extract_browser_profile(page):
    try:
        title = await page.title()
    except Exception:
        title = ""
    try:
        url = page.url
    except Exception:
        url = ""
    try:
        storage_items = await page.evaluate(
            """() => {
                const items = [];
                for (const store of [localStorage, sessionStorage]) {
                    for (let i = 0; i < store.length; i += 1) {
                        const key = store.key(i);
                        const value = store.getItem(key);
                        if (value && value.length < 20000) items.push([key, value]);
                    }
                }
                return items;
            }"""
        )
    except Exception:
        storage_items = []
    try:
        dom_profile = await page.evaluate(
            """() => {
                const meta = {};
                for (const item of document.querySelectorAll('meta')) {
                    const key = item.getAttribute('property') || item.getAttribute('name');
                    const value = item.getAttribute('content');
                    if (key && value) meta[key] = value;
                }
                const imageCandidates = Array.from(document.images || [])
                    .map((img) => ({
                        src: img.currentSrc || img.src || '',
                        alt: img.alt || '',
                        cls: img.className || '',
                        width: img.naturalWidth || img.width || 0,
                        height: img.naturalHeight || img.height || 0,
                    }))
                    .filter((img) => img.src)
                    .slice(0, 120);
                const avatarTextCandidates = Array.from(document.images || [])
                    .map((img) => {
                        const src = img.currentSrc || img.src || '';
                        const signature = `${img.alt || ''} ${img.className || ''} ${src}`;
                        if (!/avatar|head|logo|account|profile|user|round/i.test(signature)) return null;
                        let node = img;
                        for (let i = 0; i < 4 && node; i += 1) {
                            node = node.parentElement;
                            const text = (node && node.innerText || '').trim();
                            if (text && text.length <= 260) {
                                return { src, alt: img.alt || '', cls: img.className || '', text };
                            }
                        }
                        return null;
                    })
                    .filter(Boolean)
                    .slice(0, 30);
                return {
                    text: (document.body && document.body.innerText || '').slice(0, 30000),
                    meta,
                    imageCandidates,
                    avatarTextCandidates,
                };
            }"""
        )
    except Exception:
        dom_profile = {"text": "", "meta": {}, "imageCandidates": [], "avatarTextCandidates": []}

    parsed = []
    for _, value in storage_items or []:
        if not isinstance(value, str):
            continue
        try:
            parsed.append(json.loads(value))
        except Exception:
            continue

    return {
        "title": title,
        "url": url,
        "storage": parsed,
        "text": dom_profile.get("text") or "",
        "meta": dom_profile.get("meta") or {},
        "image_candidates": dom_profile.get("imageCandidates") or [],
        "avatar_text_candidates": dom_profile.get("avatarTextCandidates") or [],
    }


async def extract_account_data(page, key, cookies):
    key = normalize_platform(key)
    profile = await extract_browser_profile(page)
    api_profile = await collect_platform_api_profile(page, key)
    api_results = api_profile.get("results") if isinstance(api_profile, dict) else []
    api_json = [item.get("json") for item in api_results or [] if isinstance(item, dict) and item.get("json")]
    api_text = "\n".join(
        item.get("text", "")
        for item in api_results or []
        if isinstance(item, dict) and isinstance(item.get("text"), str)
    )
    storage = profile["storage"]
    name_keys = ["nickname", "nickName", "userName", "username", "name", "screen_name", "displayName", "nick_name"]
    id_keys = ["userId", "user_id", "userid", "id", "uid", "red_id", "redId", "webId", "bizuin"]
    username = (
        find_profile_by_keys(api_json, name_keys)
        or find_profile_by_fragments(api_json, ["nickname", "username", "screen_name", "nick_name"])
        or find_profile_by_keys(storage, name_keys)
        or find_profile_by_fragments(storage, ["nickname", "username", "screen_name"])
        or text_value_from_patterns(api_text, [
            r'"(?:nick_name|nickname|user_name|username|name)"\s*:\s*"([^"]+)"',
            r'(?:昵称|名称|帐号名称|账号名称)\s*[:：]\s*([^<\n\r"]+)',
        ])
    )
    if key == "wechat":
        username = (
            usable_account_name(username, key)
            or find_profile_by_keys(api_json, ["accountName", "account_name", "principal_name", "nick_name", "nickname", "name", "alias"])
            or find_profile_by_fragments(api_json, ["accountname", "account_name", "nickname", "nick_name"])
            or text_value_from_patterns(api_text, [
                r'"(?:accountName|account_name|nick_name|nickname|name)"\s*:\s*"([^"]+)"',
                r'(?:公众号名称|帐号名称|账号名称|名称|昵称)\s*[:：]\s*([^<\n\r"]{2,80})',
            ])
            or text_value_from_patterns(profile.get("text") or "", [
                r'(?:公众号名称|帐号名称|账号名称|名称|昵称)\s*[:：]\s*([^\n\r]{2,80})',
            ])
            or account_name_near_avatar(profile.get("avatar_text_candidates"), key)
        )
    username = usable_account_name(username, key)
    user_id = find_profile_by_keys(api_json, id_keys) or find_profile_by_keys(storage, id_keys)
    avatar_url = (
        find_profile_by_keys(api_json, ["avatar", "avatarUrl", "avatar_url", "headImgUrl", "profileImageUrl", "profile_image_url", "avatar_hd"])
        or find_profile_by_fragments(api_json, ["avatar", "profileimage", "headimg"])
        or find_profile_by_keys(storage, ["avatar", "avatarUrl", "avatar_url", "headImgUrl", "profileImageUrl"])
        or find_profile_by_fragments(storage, ["avatar", "profileimage", "headimg"])
        or text_value_from_patterns(api_text, [
            r'"(?:avatar_url|avatarUrl|head_img|headImgUrl|profile_image_url|avatar_hd)"\s*:\s*"([^"]+)"',
            r"(https?://[^\"']+(?:avatar|head|profile)[^\"']+\.(?:jpg|jpeg|png|webp)[^\"']*)",
        ])
        or profile["meta"].get("og:image", "")
    )
    followers = (
        find_profile_by_keys(api_json, ["followers", "followerCount", "followersCount", "follower_count", "fans", "fansCount", "fans_count", "total_user_num"])
        or find_profile_by_fragments(api_json, ["follower", "fans", "total_user"])
        or find_profile_by_keys(storage, ["followers", "followerCount", "followersCount", "fans", "fansCount", "fans_count"])
        or find_profile_by_fragments(storage, ["follower", "fans"])
        or text_value_from_patterns(api_text, [
            r'"(?:follower_count|followers_count|fans_count|total_user_num)"\s*:\s*"?([0-9,.万wWkK]+)"?',
        ])
    )
    following = (
        find_profile_by_keys(api_json, ["following", "followingCount", "following_count", "follows", "followCount", "friendsCount", "friends_count"])
        or find_profile_by_fragments(api_json, ["following", "followcount", "friendscount"])
        or find_profile_by_keys(storage, ["following", "followingCount", "follows", "followCount", "friendsCount"])
        or find_profile_by_fragments(storage, ["following", "followcount", "friendscount"])
        or text_value_from_patterns(api_text, [
            r'"(?:following_count|friends_count|follow_count)"\s*:\s*"?([0-9,.万wWkK]+)"?',
        ])
    )
    total_users = (
        find_profile_by_keys(api_json, ["total_user_num", "totalUserNum", "total_users", "totalUsers", "cumulate_user", "cumulateUser"])
        or find_profile_by_fragments(api_json, ["total_user", "totaluser", "cumulate_user", "cumulateuser"])
        or text_value_from_patterns(api_text, [
            r'"(?:total_user_num|totalUsers|cumulate_user)"\s*:\s*"?([0-9,.万wWkK]+)"?',
        ])
    )
    original_content = (
        find_profile_by_keys(api_json, ["original_count", "originalCount", "ori_count", "oriCount", "appmsg_count"])
        or find_profile_by_fragments(api_json, ["original", "ori_count", "appmsg_count"])
        or text_value_from_patterns(api_text, [
            r'"(?:original_count|originalCount|ori_count|appmsg_count)"\s*:\s*"?([0-9,.万wWkK]+)"?',
        ])
    )
    answers = (
        find_profile_by_keys(api_json, ["answer_count", "answerCount", "answers"])
        or find_profile_by_fragments(api_json, ["answer_count", "answercount"])
    )
    articles = (
        find_profile_by_keys(api_json, ["articles_count", "article_count", "articlesCount", "articleCount"])
        or find_profile_by_fragments(api_json, ["article_count", "articlescount"])
    )
    notes = (
        find_profile_by_keys(api_json, ["notes", "note_count", "notes_count", "noteCount", "notesCount"])
        or find_profile_by_fragments(api_json, ["note_count", "notescount"])
    )
    liked = (
        find_profile_by_keys(api_json, ["liked", "liked_count", "likedCount", "liked_collect_count", "interactions"])
        or find_profile_by_fragments(api_json, ["liked", "collect", "interaction"])
    )
    posts = (
        find_profile_by_keys(api_json, ["statuses_count", "statusesCount", "post_count", "posts_count"])
        or find_profile_by_fragments(api_json, ["statuses_count", "post_count", "postscount"])
    )

    if not avatar_url:
        avatar_img = next(
            (
                item.get("src")
                for item in profile["image_candidates"]
                if re.search(r"avatar|head|profile|user", f"{item.get('cls', '')} {item.get('alt', '')} {item.get('src', '')}", re.I)
            ),
            "",
        )
        avatar_url = avatar_img

    return build_account_data(
        key,
        cookies,
        username=username,
        user_id=user_id,
        avatar_url=avatar_url,
        followers=followers,
        following=following,
        title=profile.get("title") or "",
        url=profile.get("url") or "",
        raw_text=profile.get("text") or "",
        extra={
            "total_users": total_users,
            "original_content": original_content,
            "answers": answers,
            "articles": articles,
            "notes": notes,
            "liked": liked,
            "posts": posts,
        },
    )


def image_data_url(image, mime="image/png"):
    return f"data:{mime};base64,{base64.b64encode(image).decode('ascii')}"


async def load_saved_cookies(context, key):
    path = cookies_path(key)
    if not path.exists():
        return
    try:
        cookies = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return
    if isinstance(cookies, list) and cookies and has_auth_cookie(cookies, key):
        try:
            await context.add_cookies(cookies)
        except Exception:
            pass


async def run_control_command(page, command):
    action = command.get("action")
    if action == "click":
        await page.mouse.click(float(command["x"]), float(command["y"]))
        return True
    if action == "type":
        text = str(command.get("text") or "")
        if text:
            await page.keyboard.type(text)
        return True
    if action == "press":
        key = str(command.get("key") or "")
        if key:
            await page.keyboard.press(key)
        return True
    if action == "open_url":
        url = str(command.get("url") or "").strip()
        if url:
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        return True
    return False


async def drain_control_commands(page, key, purpose="status"):
    session = ACTIVE_SESSIONS.get(session_id(key, purpose))
    command_queue = session.get("controls") if session else None
    if not command_queue:
        return False
    handled = False
    while True:
        try:
            command = command_queue.get_nowait()
        except queue.Empty:
            return handled
        try:
            await run_control_command(page, command)
            handled = True
        except Exception:
            pass


def send_control(key, command, purpose="status"):
    key = normalize_platform(key)
    session = ACTIVE_SESSIONS.get(session_id(key, purpose))
    command_queue = session.get("controls") if session else None
    if not command_queue:
        return {"ok": False, "error": "\u6d4f\u89c8\u5668\u8fd8\u6ca1\u6709\u8fde\u63a5\uff0c\u8bf7\u5148\u70b9\u51fb\u626b\u7801\u767b\u5f55"}
    command_queue.put(command)
    return {"ok": True}


def create_session(key, purpose="status"):
    sid = session_id(key, purpose)
    session = {
        "active": True,
        "controls": queue.Queue(),
        "condition": threading.Condition(),
        "frame": None,
        "seq": 0,
        "width": VIEWPORT["width"],
        "height": VIEWPORT["height"],
    }
    ACTIVE_SESSIONS[sid] = session
    return session


def close_session(key, purpose="status"):
    session = ACTIVE_SESSIONS.pop(session_id(key, purpose), None)
    if not session:
        return
    with session["condition"]:
        session["active"] = False
        session["condition"].notify_all()


def publish_frame(session, image, width, height):
    with session["condition"]:
        session["frame"] = image
        session["width"] = int(width or 0)
        session["height"] = int(height or 0)
        session["seq"] += 1
        session["condition"].notify_all()


def get_stream_info(key, purpose="status"):
    session = ACTIVE_SESSIONS.get(session_id(key, purpose))
    if not session:
        return {"active": False, "width": 0, "height": 0}
    return {
        "active": bool(session.get("active")),
        "width": int(session.get("width") or 0),
        "height": int(session.get("height") or 0),
    }


def is_session_active(key, purpose="status"):
    info = get_stream_info(key, purpose)
    return bool(info.get("active"))


def mjpeg_frames(key, purpose="status", wait_seconds=10):
    key = normalize_platform(key)
    deadline = time.time() + wait_seconds
    sid = session_id(key, purpose)
    session = ACTIVE_SESSIONS.get(sid)
    while not session and time.time() < deadline:
        time.sleep(0.1)
        session = ACTIVE_SESSIONS.get(sid)
    if not session:
        return

    last_seq = -1
    while True:
        with session["condition"]:
            session["condition"].wait_for(
                lambda: session["seq"] != last_seq or not session["active"],
                timeout=2,
            )
            if session["frame"] is None and not session["active"]:
                break
            if session["frame"] is None or session["seq"] == last_seq:
                if not session["active"]:
                    break
                continue
            frame = session["frame"]
            last_seq = session["seq"]
            active = session["active"]

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            + f"Content-Length: {len(frame)}\r\n\r\n".encode("ascii")
            + frame
            + b"\r\n"
        )
        if not active:
            break


async def extract_qr_image(page):
    selectors = [
        '[class*="qr" i] canvas',
        '[class*="qrcode" i] canvas',
        '[class*="qr" i] img',
        '[class*="qrcode" i] img',
        'img[src*="qr" i]',
        'img[src*="qrcode" i]',
        'canvas',
    ]
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            box = await locator.bounding_box()
            if not box:
                continue
            if box["width"] < 80 or box["height"] < 80:
                continue
            image = await locator.screenshot(type="png")
            return image_data_url(image)
        except Exception:
            continue

    try:
        size = await page.evaluate("() => ({ width: window.innerWidth, height: window.innerHeight })")
        width = min(460, int(size.get("width") or VIEWPORT["width"]))
        height = min(460, int(size.get("height") or VIEWPORT["height"]))
        x = max(0, (int(size.get("width") or VIEWPORT["width"]) - width) // 2)
        y = max(0, (int(size.get("height") or VIEWPORT["height"]) - height) // 2)
        image = await page.screenshot(type="png", clip={"x": x, "y": y, "width": width, "height": height})
        return image_data_url(image)
    except Exception:
        return ""


async def authorize(key, on_status=None, on_preview=None, on_qr=None, timeout_seconds=600, preview_interval=0.18):
    key = normalize_platform(key)
    meta = platform_meta(key)
    if not meta:
        return {"ok": False, "error": "\u672a\u77e5\u5e73\u53f0"}

    def status(message):
        if on_status:
            on_status(message)

    async def preview(page):
        try:
            image = await page.screenshot(type="jpeg", quality=46, full_page=False)
            size = await page.evaluate("() => ({ width: window.innerWidth, height: window.innerHeight })")
        except Exception:
            return
        publish_frame(session, image, size.get("width"), size.get("height"))
        if on_preview:
            on_preview({"width": int(size.get("width") or 0), "height": int(size.get("height") or 0)})

    async def qr(page):
        if not on_qr:
            return
        image = await extract_qr_image(page)
        if image:
            on_qr({"image": image})

    status(f"\u6b63\u5728\u6253\u5f00 {meta['name']} \u767b\u5f55\u9875\u9762...")
    session = create_session(key, "auth")
    async with async_playwright() as playwright:
        browser = None
        context = None
        try:
            if key == "wechat":
                context = await playwright.chromium.launch_persistent_context(
                    str(browser_profile_dir(key)),
                    headless=True,
                    viewport=VIEWPORT,
                )
            else:
                browser = await playwright.chromium.launch(headless=True)
                context = await browser.new_context(viewport=VIEWPORT)
            page = await context.new_page()
            await preview(page)
            try:
                await page.goto(meta["login_url"], wait_until="domcontentloaded", timeout=15000)
            except Exception:
                status("\u767b\u5f55\u9875\u9762\u8fd8\u5728\u52a0\u8f7d\uff0c\u5df2\u5148\u5f00\u542f\u753b\u9762\u9884\u89c8\u3002")
            await preview(page)
            await qr(page)

            status("\u5df2\u63d0\u53d6\u767b\u5f55\u4e8c\u7ef4\u7801\uff0c\u8bf7\u626b\u7801\u5b8c\u6210\u6388\u6743\u3002")
            status("\u767b\u5f55\u5b8c\u6210\u540e\u7a0d\u7b49\u51e0\u79d2\uff0c\u7cfb\u7edf\u4f1a\u81ea\u52a8\u4fdd\u5b58 cookie\u3002")

            cookies = []
            logged_in = False
            account_data = {}
            deadline = asyncio.get_running_loop().time() + timeout_seconds
            last_preview = 0
            while asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(0.08)
                had_control = await drain_control_commands(page, key, "auth")
                now = asyncio.get_running_loop().time()
                if had_control or now - last_preview >= preview_interval:
                    await preview(page)
                    if not logged_in:
                        await qr(page)
                    last_preview = now
                if not logged_in and await looks_logged_in(page, key):
                    logged_in = True
                    cookies = await save_cookies(context, key)
                    account_data = await extract_account_data(page, key, cookies)
                    status("\u5df2\u68c0\u6d4b\u5230\u767b\u5f55\u6001\uff0cCookie \u5df2\u4fdd\u5b58\u3002")
                    if account_data.get("account"):
                        status(f"\u5df2\u8bfb\u53d6\u8d26\u53f7\u6570\u636e\uff1a{account_data['account']}")
                    await preview(page)
                    break

            if not logged_in:
                status("\u8d85\u65f6\u672a\u68c0\u6d4b\u5230\u767b\u5f55\u6001\uff0c\u8bf7\u91cd\u65b0\u70b9\u51fb\u626b\u7801\u767b\u5f55\u3002")
                return {"ok": False, "error": "\u672a\u68c0\u6d4b\u5230\u767b\u5f55\u6001"}
        finally:
            close_session(key, "auth")
            if context:
                try:
                    await context.close()
                except Exception:
                    pass
            if browser:
                try:
                    await browser.close()
                except Exception:
                    pass

    if not has_auth_cookie(cookies, key):
        status("\u6ca1\u6709\u8bfb\u5230\u6709\u6548\u767b\u5f55 cookie\uff0c\u8bf7\u786e\u8ba4\u5df2\u5b8c\u6210\u626b\u7801\u3002")
        return {"ok": False, "error": "\u672a\u8bfb\u5230\u6709\u6548\u767b\u5f55 cookie"}

    status("\u767b\u5f55\u72b6\u6001\u5df2\u4fdd\u5b58\u3002")
    return {"ok": True, "platform": key, "authorized": True, **account_data}


async def refresh_account_profile(key):
    key = normalize_platform(key)
    meta = platform_meta(key)
    if not meta:
        return {"ok": False, "error": "\u672a\u77e5\u5e73\u53f0"}
    if credential_status(key) != "valid":
        return {"ok": False, "error": "\u51ed\u8bc1\u5df2\u5931\u6548\uff0c\u8bf7\u91cd\u65b0\u626b\u7801\u767b\u5f55"}

    async with async_playwright() as playwright:
        browser = None
        try:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(viewport=VIEWPORT)
            await load_saved_cookies(context, key)
            page = await context.new_page()
            try:
                await page.goto(meta["login_url"], wait_until="domcontentloaded", timeout=18000)
            except Exception:
                pass
            await page.wait_for_timeout(1200)
            cookies = await context.cookies()
            data = await extract_account_data(page, key, cookies)
            if not data.get("account_data", {}).get("profile_ok"):
                return {
                    "ok": False,
                    "platform": key,
                    "error": "\u8d26\u53f7\u8d44\u6599\u672a\u83b7\u53d6\uff0c\u8bf7\u5728\u5e73\u53f0\u72b6\u6001\u9875\u786e\u8ba4\u5df2\u767b\u5f55\u540e\u91cd\u8bd5",
                    **data,
                }
            return {"ok": True, "platform": key, **data}
        finally:
            if browser:
                try:
                    await browser.close()
                except Exception:
                    pass


async def browse_status(key, timeout_seconds=600, preview_interval=0.2):
    key = normalize_platform(key)
    meta = platform_meta(key)
    if not meta:
        return {"ok": False, "error": "\u672a\u77e5\u5e73\u53f0"}

    session = create_session(key, "status")

    async with async_playwright() as playwright:
        browser = None
        try:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(viewport=VIEWPORT)
            await load_saved_cookies(context, key)
            page = await context.new_page()

            async def preview():
                try:
                    image = await page.screenshot(type="jpeg", quality=48, full_page=False)
                    size = await page.evaluate("() => ({ width: window.innerWidth, height: window.innerHeight })")
                    publish_frame(session, image, size.get("width"), size.get("height"))
                except Exception:
                    pass

            await preview()
            try:
                await page.goto(meta["login_url"], wait_until="domcontentloaded", timeout=15000)
            except Exception:
                pass
            await preview()

            deadline = asyncio.get_running_loop().time() + timeout_seconds
            last_preview = 0
            while asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(0.08)
                if context.pages and context.pages[-1] is not page:
                    page = context.pages[-1]
                    try:
                        await page.wait_for_load_state("domcontentloaded", timeout=5000)
                    except Exception:
                        pass
                had_control = await drain_control_commands(page, key, "status")
                now = asyncio.get_running_loop().time()
                if had_control or now - last_preview >= preview_interval:
                    await preview()
                    last_preview = now
        finally:
            close_session(key, "status")
            if browser:
                try:
                    await browser.close()
                except Exception:
                    pass

    return {"ok": True, "platform": key}


def start_status_session(key):
    key = normalize_platform(key)
    if is_session_active(key, "status"):
        return {"ok": True, "already_running": True}
    if not platform_meta(key):
        return {"ok": False, "error": "\u672a\u77e5\u5e73\u53f0"}

    def run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(browse_status(key))
        finally:
            loop.close()

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "already_running": False}


async def looks_logged_in(page, key):
    url = page.url.lower()
    cookies = await page.context.cookies()
    if key == "wechat":
        return (
            has_auth_cookie(cookies, key)
            and "mp.weixin.qq.com" in url
            and ("/cgi-bin/" in url or "token=" in url)
            and "login" not in url
        )
    if has_auth_cookie(cookies, key):
        return True
    if key == "zhihu":
        return "zhihu.com" in url and "signin" not in url and "login" not in url and has_auth_cookie(cookies, key)
    if key == "xiaohongshu":
        return "xiaohongshu.com" in url and "login" not in url and has_auth_cookie(cookies, key)
    if key == "weibo":
        return "weibo.com" in url and "login" not in url and has_auth_cookie(cookies, key)
    return False

import asyncio
import html
import json
import mimetypes
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import requests
from playwright.async_api import async_playwright

from platform_auth import (
    authorize as browser_authorize,
    browser_profile_dir,
    credential_status,
    close_session,
    create_session,
    drain_control_commands,
    load_saved_cookies,
    normalize_platform,
    publish_frame,
    save_cookies,
)

COOKIES_DIR = Path(__file__).parent / "cookies"
APP_DIR = Path(__file__).resolve().parent
LOGS_DIR = APP_DIR / "logs"
COOKIES_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

PLATFORM_MAP = {
    "wechat": "wechat",
    "微信": "wechat",
    "微信公众号": "wechat",
    "zhihu": "zhihu",
    "知乎": "zhihu",
}

PLATFORM_LABELS = {
    "wechat": "微信公众号",
    "zhihu": "知乎",
}

WECHAT_HOME_URL = "https://mp.weixin.qq.com/"
WECHAT_DRAFT_URL = "https://mp.weixin.qq.com/cgi-bin/appmsg"
ZHIHU_WRITE_URL = "https://zhuanlan.zhihu.com/write"


def platform_key(value):
    return PLATFORM_MAP.get(value, normalize_platform(value))


def is_authorized(platform):
    return credential_status(platform_key(platform)) == "valid"


async def authorize(platform, on_status=None):
    return await browser_authorize(platform_key(platform), on_status=on_status)


def strip_html(content):
    text = re.sub(r"<\s*br\s*/?\s*>", "\n", content or "", flags=re.I)
    text = re.sub(r"</\s*(p|div|h[1-6]|blockquote|li)\s*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def html_to_wechat(content):
    body = content or ""
    if not re.search(r"</?[a-z][\s\S]*>", body, re.I):
        body = "".join(f"<p>{html.escape(line)}</p>" for line in body.splitlines() if line.strip())
    return body


def local_upload_path(url):
    if not url:
        return None
    parsed = urlparse(url)
    path = parsed.path or url
    marker = "/uploads/"
    if marker not in path:
        return None
    filename = path.split(marker, 1)[1].strip("/\\")
    if not filename or "/" in filename or "\\" in filename:
        return None
    candidate = APP_DIR / "static" / "uploads" / filename
    return candidate if candidate.exists() else None


def wechat_error(data, fallback):
    if not isinstance(data, dict):
        return fallback
    code = data.get("errcode")
    message = data.get("errmsg") or fallback
    return f"{message}（errcode: {code}）" if code not in (None, 0) else message


def post_wechat_json(url, payload, timeout=25):
    response = requests.post(url, json=payload, timeout=timeout)
    data = response.json()
    if data.get("errcode") not in (None, 0):
        return {"ok": False, "error": wechat_error(data, "微信接口调用失败"), "raw": data}
    return {"ok": True, "data": data}


async def safe_count(locator):
    try:
        return await locator.count()
    except Exception:
        return 0


async def first_visible(page, selectors):
    for selector in selectors:
        locator = page.locator(selector).first
        if await safe_count(locator):
            try:
                if await locator.is_visible():
                    return locator
            except Exception:
                return locator
    return None


async def click_first(page, selectors, timeout=3000):
    target = await first_visible(page, selectors)
    if target:
        try:
            await target.click(timeout=timeout)
            return True
        except Exception:
            try:
                await target.evaluate(
                    """(el) => {
                        el.scrollIntoView({ block: 'center', inline: 'center' });
                        el.click();
                    }"""
                )
                return True
            except Exception:
                pass
    try:
        return bool(await page.evaluate(
            """() => {
                const keywords = [
                    '保存为草稿', '存为草稿', '保存草稿', '保存并群发',
                    '保存', '发布', '发表', '确认发布', '确定',
                    '新的创作', '新建图文', '写图文', '图文消息'
                ];
                const visible = (el) => {
                    const box = el.getBoundingClientRect();
                    const style = getComputedStyle(el);
                    return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
                };
                const nodes = Array.from(document.querySelectorAll('button, a, [role="button"], .weui-desktop-btn, .btn'))
                    .filter(visible)
                    .map((el) => ({ el, text: (el.innerText || el.textContent || el.getAttribute('aria-label') || '').trim() }))
                    .filter((item) => item.text);
                for (const keyword of keywords) {
                    const item = nodes.find((node) => node.text.includes(keyword));
                    if (item) {
                        item.el.scrollIntoView({ block: 'center', inline: 'center' });
                        item.el.click();
                        return true;
                    }
                }
                return false;
            }"""
        ))
    except Exception:
        return False


async def fill_first(page, selectors, value):
    target = await first_visible(page, selectors)
    if not target:
        return False
    await target.click()
    try:
        await target.fill(value)
    except Exception:
        await page.keyboard.press("Control+A")
        await page.keyboard.type(value)
    return True


async def wechat_diagnostics(page, reason):
    stamp = time.strftime("%Y%m%d_%H%M%S")
    base = LOGS_DIR / f"wechat_publish_{stamp}"
    data = {
        "reason": reason,
        "url": page.url,
        "title": "",
        "frames": [],
        "counts": {},
    }
    selectors = [
        "#title",
        "textarea[placeholder*='标题']",
        "input[placeholder*='标题']",
        "[contenteditable='true']",
        "iframe",
        "button",
        "a",
        "#author",
        "input[placeholder*='作者']",
        "textarea[placeholder*='作者']",
        "#ueditor_0",
        ".ProseMirror",
        "#js_editor_insertlinemedia",
    ]
    try:
        data["title"] = await page.title()
    except Exception:
        pass
    for selector in selectors:
        try:
            data["counts"][selector] = await page.locator(selector).count()
        except Exception as exc:
            data["counts"][selector] = f"error: {exc}"
    for frame in page.frames:
        try:
            data["frames"].append({"name": frame.name, "url": frame.url})
        except Exception:
            pass
    try:
        html_content = await asyncio.wait_for(page.content(), timeout=3)
        (base.with_suffix(".html")).write_text(html_content, encoding="utf-8", errors="ignore")
    except Exception:
        pass
    try:
        await asyncio.wait_for(page.screenshot(path=str(base.with_suffix(".png")), full_page=False), timeout=3)
    except Exception:
        pass
    base.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(base.with_suffix(".json"))


async def wechat_token_from_page(page):
    try:
        parsed = urlparse(page.url)
        token = (parse_qs(parsed.query).get("token") or [""])[0]
        if token:
            return token
        return await page.evaluate(
            """() => {
                const text = document.documentElement && document.documentElement.innerHTML || '';
                return (text.match(/[?&]token=(\\d+)/) || [])[1] || '';
            }"""
        )
    except Exception:
        return ""


async def goto_wechat_editor(page):
    token = await wechat_token_from_page(page)
    candidates = []
    if token:
        candidates = [
            f"https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit&action=edit&type=10&isNew=1&lang=zh_CN&token={token}",
            f"https://mp.weixin.qq.com/cgi-bin/appmsg?action=edit&type=10&isNew=1&lang=zh_CN&token={token}",
            f"https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit&action=edit&type=10&lang=zh_CN&token={token}",
        ]
    for url in candidates:
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(2500)
            if await page.locator("#title, textarea[placeholder*='标题'], input[placeholder*='标题'], [contenteditable='true']").count():
                return True
        except Exception:
            continue
    return False


async def open_wechat_editor(page, context):
    click_groups = [
        ["text=新的创作", "text=新建图文", "text=写图文", "text=图文消息"],
        ["a:has-text('新的创作')", "button:has-text('新的创作')"],
        ["a:has-text('新建图文')", "button:has-text('新建图文')"],
        ["a:has-text('写图文')", "button:has-text('写图文')"],
    ]
    for selectors in click_groups:
        before = len(context.pages)
        try:
            await click_first(page, selectors, timeout=5000)
            await page.wait_for_timeout(1800)
            target = context.pages[-1] if len(context.pages) > before else page
            try:
                await target.wait_for_load_state("domcontentloaded", timeout=8000)
            except Exception:
                pass
            if await target.locator("#title, textarea[placeholder*='标题'], input[placeholder*='标题'], [contenteditable='true']").count():
                return target
            page = target
        except Exception:
            pass
    if await goto_wechat_editor(page):
        return page
    return context.pages[-1] if context.pages else page


async def fill_wechat_title(page, title):
    value = title[:64] or "未命名文章"
    if await fill_first(
        page,
        [
            "#title",
            "textarea[placeholder*='标题']",
            "input[placeholder*='标题']",
            "textarea[class*='title']",
            "input[class*='title']",
            "[contenteditable='true'][placeholder*='标题']",
            "[contenteditable='true'][data-placeholder*='标题']",
            "[contenteditable='true'][class*='title']",
        ],
        value,
    ):
        return True
    script = (
        """(title) => {
            const visible = (el) => {
                const box = el.getBoundingClientRect();
                const style = getComputedStyle(el);
                return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
            };
            const score = (el) => {
                const text = [
                    el.id, el.className, el.name,
                    el.getAttribute('placeholder'),
                    el.getAttribute('data-placeholder'),
                    el.getAttribute('aria-label')
                ].join(' ').toLowerCase();
                if (/title|标题|標題/.test(text)) return 3;
                if ((el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') && el.offsetTop < 360) return 2;
                if (el.isContentEditable && el.offsetTop < 360) return 1;
                return 0;
            };
            const nodes = Array.from(document.querySelectorAll('input, textarea, [contenteditable="true"]'))
                .filter(visible)
                .map((el) => ({ el, score: score(el) }))
                .filter((item) => item.score > 0)
                .sort((a, b) => b.score - a.score);
            const target = nodes[0] && nodes[0].el;
            if (!target) return false;
            target.focus();
            if ('value' in target) target.value = title;
            else target.innerText = title;
            for (const type of ['input', 'change', 'blur']) {
                target.dispatchEvent(new Event(type, { bubbles: true }));
            }
            return true;
        }"""
    )
    try:
        ok = await page.evaluate(script, value)
        if ok:
            return True
    except Exception:
        pass
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        try:
            ok = await frame.evaluate(script, value)
            if ok:
                return True
        except Exception:
            continue
    return False


async def inject_wechat_content(page, content):
    body_html = html_to_wechat(content)
    for frame in page.frames:
        try:
            ok = await frame.evaluate(
                """({ html, allowBody }) => {
                    const editable = Array.from(document.querySelectorAll('[contenteditable="true"], .ProseMirror, #ueditor_0'))
                        .filter(Boolean);
                    const candidates = allowBody ? [...editable, document.body].filter(Boolean) : editable;
                    const target = candidates.find((el) => el.isContentEditable || el.className || el.id) || candidates[0];
                    if (!target) return false;
                    target.innerHTML = html;
                    target.dispatchEvent(new Event('input', { bubbles: true }));
                    target.dispatchEvent(new Event('change', { bubbles: true }));
                    return true;
                }""",
                {"html": body_html, "allowBody": frame != page.main_frame},
            )
            if ok:
                return True
        except Exception:
            continue
    ok = await page.evaluate(
        """(html) => {
            const visible = (el) => {
                const box = el.getBoundingClientRect();
                const style = getComputedStyle(el);
                return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
            };
            const nodes = Array.from(document.querySelectorAll('[contenteditable="true"], .ProseMirror, textarea'))
                .filter(visible)
                .filter((el) => {
                    const text = [el.id, el.className, el.getAttribute('placeholder'), el.getAttribute('data-placeholder')].join(' ');
                    return !/title|标题|標題/.test(text);
                })
                .sort((a, b) => b.getBoundingClientRect().height - a.getBoundingClientRect().height);
            const target = nodes[0];
            if (!target) return false;
            target.focus();
            if ('value' in target) target.value = html.replace(/<[^>]+>/g, '\\n');
            else target.innerHTML = html;
            for (const type of ['input', 'change', 'blur']) {
                target.dispatchEvent(new Event(type, { bubbles: true }));
            }
            return true;
        }""",
        body_html,
    )
    if ok:
        return True
    editor = await first_visible(page, ["#js_editor_insertlinemedia", ".ProseMirror", "[contenteditable='true']"])
    if editor:
        await editor.click()
        await page.keyboard.type(strip_html(content)[:20000])
        return True
    return False


async def evaluate_wechat_field(page, script, payload, include_frames=True):
    try:
        if await page.evaluate(script, payload):
            return True
    except Exception:
        pass
    if include_frames:
        for frame in page.frames:
            if frame == page.main_frame:
                continue
            try:
                if await frame.evaluate(script, payload):
                    return True
            except Exception:
                continue
    return False


async def fill_wechat_title(page, title):
    value = title[:64] or "未命名文章"
    script = """(title) => {
        const visible = (el) => {
            const box = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
        };
        const meta = (el) => [
            el.id, el.className, el.name, el.getAttribute('placeholder'),
            el.getAttribute('data-placeholder'), el.getAttribute('aria-label'),
            el.getAttribute('data-testid')
        ].join(' ').toLowerCase();
        const bad = (text) => /author|作者|digest|摘要|content|正文|editor|封面|cover/.test(text);
        const setValue = (el, value) => {
            el.focus();
            if ('value' in el) {
                const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value')?.set;
                if (setter) setter.call(el, value);
                else el.value = value;
            } else {
                el.textContent = value;
            }
            for (const type of ['input', 'change', 'blur']) el.dispatchEvent(new Event(type, { bubbles: true }));
            return (('value' in el ? el.value : el.textContent) || '').trim() === value.trim();
        };
        const score = (el) => {
            const text = meta(el);
            if (bad(text)) return -100;
            let points = 0;
            if (el.id === 'title') points += 120;
            if (/(^|\\s)(title|js_title|appmsg_title)(\\s|$)|标题|標題/.test(text)) points += 90;
            if (/请输入.*标题|文章标题|图文标题/.test(text)) points += 80;
            if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') points += 20;
            if (el.isContentEditable) points += 10;
            const box = el.getBoundingClientRect();
            if (box.top < 520) points += 12;
            if (box.height > 120) points -= 30;
            return points;
        };
        const target = Array.from(document.querySelectorAll('input, textarea, [contenteditable="true"]'))
            .filter(visible)
            .map((el) => ({ el, score: score(el) }))
            .filter((item) => item.score > 0)
            .sort((a, b) => b.score - a.score || a.el.getBoundingClientRect().top - b.el.getBoundingClientRect().top)[0]?.el;
        return target ? setValue(target, title) : false;
    }"""
    return await evaluate_wechat_field(page, script, value, include_frames=False)


async def fill_wechat_author(page, author):
    value = str(author or "").strip()[:20]
    if not value:
        return True
    script = """(author) => {
        const visible = (el) => {
            const box = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
        };
        const meta = (el) => [
            el.id, el.className, el.name, el.getAttribute('placeholder'),
            el.getAttribute('data-placeholder'), el.getAttribute('aria-label')
        ].join(' ').toLowerCase();
        const setValue = (el, value) => {
            el.focus();
            if ('value' in el) {
                const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value')?.set;
                if (setter) setter.call(el, value);
                else el.value = value;
            } else {
                el.textContent = value;
            }
            for (const type of ['input', 'change', 'blur']) el.dispatchEvent(new Event(type, { bubbles: true }));
            return true;
        };
        const score = (el) => {
            const text = meta(el);
            if (/title|标题|標題|digest|摘要|content|正文|editor/.test(text)) return -100;
            let points = 0;
            if (el.id === 'author') points += 120;
            if (/author|作者|署名/.test(text)) points += 90;
            if (/请输入.*作者|原创作者/.test(text)) points += 80;
            if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') points += 20;
            const box = el.getBoundingClientRect();
            if (box.top < 760) points += 6;
            if (box.height > 90) points -= 30;
            return points;
        };
        const target = Array.from(document.querySelectorAll('input, textarea, [contenteditable="true"]'))
            .filter(visible)
            .map((el) => ({ el, score: score(el) }))
            .filter((item) => item.score > 0)
            .sort((a, b) => b.score - a.score || a.el.getBoundingClientRect().top - b.el.getBoundingClientRect().top)[0]?.el;
        return target ? setValue(target, author) : false;
    }"""
    return await evaluate_wechat_field(page, script, value, include_frames=False)


async def inject_wechat_content(page, content):
    body_html = html_to_wechat(content)
    script = """({ html, allowBody }) => {
        const visible = (el) => {
            if (el === document.body) return true;
            const box = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
        };
        const meta = (el) => [
            el.id, el.className, el.getAttribute('placeholder'),
            el.getAttribute('data-placeholder'), el.getAttribute('aria-label')
        ].join(' ').toLowerCase();
        const bad = (text) => /title|标题|標題|author|作者|digest|摘要|cover|封面/.test(text);
        const score = (el) => {
            const text = meta(el);
            if (bad(text)) return -100;
            let points = 0;
            if (/ueditor|editor|正文|content|prosemirror|rich_media_content|js_editor/.test(text)) points += 100;
            if (el.isContentEditable) points += 50;
            if (el.classList?.contains('ProseMirror')) points += 80;
            if (el.id === 'ueditor_0') points += 80;
            const box = el === document.body ? { width: window.innerWidth, height: window.innerHeight } : el.getBoundingClientRect();
            if (box.height > 180) points += 25;
            if (box.width > 420) points += 12;
            if (el === document.body && allowBody) points += 45;
            if (el.tagName === 'TEXTAREA') points -= 25;
            return points;
        };
        const candidates = Array.from(document.querySelectorAll(
            '#ueditor_0, #js_editor_insertlinemedia, .ProseMirror, .ql-editor, .rich_media_content, [contenteditable="true"], textarea'
        ));
        if (allowBody) candidates.push(document.body);
        const target = candidates
            .filter(Boolean)
            .filter(visible)
            .map((el) => ({ el, score: score(el) }))
            .filter((item) => item.score > 0)
            .sort((a, b) => b.score - a.score || b.el.getBoundingClientRect().height - a.el.getBoundingClientRect().height)[0]?.el;
        if (!target) return false;
        target.focus();
        if ('value' in target && target.tagName === 'TEXTAREA') {
            target.value = html.replace(/<[^>]+>/g, '\\n');
        } else {
            target.innerHTML = html;
        }
        try {
            target.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertHTML', data: html }));
        } catch {
            target.dispatchEvent(new Event('input', { bubbles: true }));
        }
        target.dispatchEvent(new Event('change', { bubbles: true }));
        target.dispatchEvent(new Event('blur', { bubbles: true }));
        return ((target.innerHTML || target.value || target.textContent || '').trim().length > 0);
    }"""
    if await evaluate_wechat_field(page, script, {"html": body_html, "allowBody": False}, include_frames=False):
        return True
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        try:
            if await frame.evaluate(script, {"html": body_html, "allowBody": True}):
                return True
        except Exception:
            continue
    editor = await first_visible(page, ["#js_editor_insertlinemedia", ".ProseMirror", "[contenteditable='true']"])
    if editor:
        await editor.click()
        await page.keyboard.type(strip_html(content)[:20000])
        return True
    return False


async def ensure_logged_context(playwright, key):
    if credential_status(key) != "valid":
        return None, None, {"ok": False, "error": f"{PLATFORM_LABELS.get(key, key)} 未登录，请先扫码登录"}
    if key == "wechat":
        context = await playwright.chromium.launch_persistent_context(
            str(browser_profile_dir(key)),
            headless=True,
            viewport={"width": 1365, "height": 900},
        )
        await load_saved_cookies(context, key)
        return None, context, None
    browser = await playwright.chromium.launch(headless=True)
    context = await browser.new_context(viewport={"width": 1365, "height": 900})
    await load_saved_cookies(context, key)
    return browser, context, None


async def wait_for_not_login(page, key):
    await page.wait_for_timeout(1000)
    url = page.url.lower()
    try:
        text = await page.evaluate("() => (document.body && document.body.innerText || '').slice(0, 500)")
    except Exception:
        text = ""
    relogin_markers = ("\u8bf7\u91cd\u65b0\u767b\u5f55", "\u767b\u5f55\u8d85\u65f6", "\u626b\u7801\u767b\u5f55")
    if any(marker in text for marker in relogin_markers):
        return False
    if key == "wechat":
        return "login" not in url and "mp.weixin.qq.com" in url
    if key == "zhihu":
        return "signin" not in url and "login" not in url and "zhihu.com" in url
    return True


def sanitize_platform_url(url, key):
    if key != "wechat" or not url:
        return url or ""
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    params.pop("token", None)
    query = urlencode(params, doseq=True)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, query, parsed.fragment))


async def page_failure_message(page):
    try:
        text = await page.evaluate("() => (document.body && document.body.innerText || '').slice(-2000)")
    except Exception:
        text = ""
    markers = (
        "发布失败",
        "发表失败",
        "保存失败",
        "提交失败",
        "操作失败",
        "未授权",
        "重新登录",
        "登录态已失效",
        "扫码登录",
        "error",
    )
    lowered = text.lower()
    for marker in markers:
        if marker in text or marker in lowered:
            return marker
    return ""


async def platform_publication_info(page, key, status="published"):
    try:
        url = page.url
    except Exception:
        url = ""
    parsed = urlparse(url or "")
    params = parse_qs(parsed.query)
    candidates = []
    for name in ("appmsgid", "appmsgid_list", "mid", "sn", "draft_id", "id"):
        candidates.extend(params.get(name) or [])
    platform_article_id = next((item for item in candidates if item), "")
    if key == "zhihu" and not platform_article_id:
        match = re.search(r"/(?:p|answer|question)/([^/?#]+)", url)
        platform_article_id = match.group(1) if match else ""
    return {
        "platform_article_id": str(platform_article_id or ""),
        "platform_url": sanitize_platform_url(url, key),
        "publish_status": status,
    }


async def publish_preview_loop(page, key, session, stop_event, interval=0.25):
    while not stop_event.is_set():
        try:
            target = page.get("page") if isinstance(page, dict) else page
            if not target:
                await asyncio.sleep(interval)
                continue
            await drain_control_commands(target, key, "publish")
            try:
                await target.wait_for_load_state("domcontentloaded", timeout=800)
            except Exception:
                pass
            image = await target.screenshot(type="jpeg", quality=68, full_page=False)
            viewport = target.viewport_size or {}
            publish_frame(session, image, viewport.get("width") or 0, viewport.get("height") or 0)
        except Exception:
            await asyncio.sleep(interval)
            continue
        await asyncio.sleep(interval)


async def stop_preview_task(preview_task, stop_event):
    stop_event.set()
    if not preview_task:
        return
    try:
        await asyncio.wait_for(preview_task, timeout=2)
    except asyncio.TimeoutError:
        preview_task.cancel()
        try:
            await preview_task
        except asyncio.CancelledError:
            pass
        except Exception:
            pass
    except Exception:
        pass


async def publish_zhihu(title, content, preview=False, **_):
    key = "zhihu"
    session = None
    preview_stop = asyncio.Event()
    preview_task = None
    async with async_playwright() as playwright:
        browser, context, error = await ensure_logged_context(playwright, key)
        if error:
            return error
        try:
            page = await context.new_page()
            if preview:
                session = create_session(key, "publish")
                preview_task = asyncio.create_task(publish_preview_loop(page, key, session, preview_stop))
            await page.goto(ZHIHU_WRITE_URL, wait_until="domcontentloaded", timeout=30000)
            if not await wait_for_not_login(page, key):
                return {"ok": False, "error": "知乎登录态已失效，请重新扫码登录"}
            await page.wait_for_timeout(1800)

            title_ok = await fill_first(
                page,
                [
                    "textarea[placeholder*='标题']",
                    "textarea.Input",
                    ".WriteIndex-titleInput textarea",
                    "[contenteditable='true'][data-placeholder*='标题']",
                ],
                title[:100],
            )
            if not title_ok:
                return {"ok": False, "error": "未找到知乎标题输入框"}

            editor = await first_visible(
                page,
                [
                    ".DraftEditor-editorContainer [contenteditable='true']",
                    ".public-DraftEditor-content",
                    "[contenteditable='true']",
                ],
            )
            if not editor:
                return {"ok": False, "error": "未找到知乎正文编辑器"}
            await editor.click()
            await page.keyboard.type(strip_html(content)[:20000])

            clicked = await click_first(
                page,
                [
                    "button:has-text('发布')",
                    "button:has-text('发表')",
                    ".PublishPanel button:has-text('发布')",
                ],
                timeout=5000,
            )
            if not clicked:
                return {"ok": False, "error": "未找到知乎发布按钮"}

            await page.wait_for_timeout(1200)
            confirm = await first_visible(page, ["button:has-text('确认发布')", "button:has-text('确定')"])
            if confirm:
                await confirm.click()
                await page.wait_for_timeout(1500)

            failure = await page_failure_message(page)
            if failure:
                return {"ok": False, "error": f"知乎发布未确认成功：{failure}"}
            await save_cookies(context, key)
            info = await platform_publication_info(page, key, "published")
            return {"ok": True, "platform": key, **info, "message": "知乎发布已提交"}
        except Exception as exc:
            return {"ok": False, "error": f"知乎发布失败：{exc}"}
        finally:
            await stop_preview_task(preview_task, preview_stop)
            if session:
                close_session(key, "publish")
            if browser:
                try:
                    await asyncio.wait_for(browser.close(), timeout=5)
                except Exception:
                    pass
            else:
                try:
                    await asyncio.wait_for(context.close(), timeout=5)
                except Exception:
                    pass


async def publish_wechat_browser_impl(title, content, cover_url="", summary="", preview=False, config=None, **extra):
    key = "wechat"
    session = None
    preview_stop = asyncio.Event()
    preview_task = None
    preview_target = {"page": None}
    on_progress = extra.get("on_progress")

    def progress(text):
        if on_progress:
            try:
                on_progress(text)
            except Exception:
                pass
    async with async_playwright() as playwright:
        browser, context, error = await ensure_logged_context(playwright, key)
        if error:
            return error
        try:
            page = await context.new_page()
            preview_target["page"] = page
            if preview:
                session = create_session(key, "publish")
                preview_task = asyncio.create_task(publish_preview_loop(preview_target, key, session, preview_stop))
            progress("正在打开微信公众号后台...")
            await page.goto(WECHAT_HOME_URL, wait_until="domcontentloaded", timeout=30000)
            if not await wait_for_not_login(page, key):
                return {"ok": False, "error": "微信公众号登录态已失效，请重新扫码登录"}
            await page.wait_for_timeout(2000)

            progress("正在进入微信公众号编辑器...")
            editor_page = page if await goto_wechat_editor(page) else await open_wechat_editor(page, context)
            preview_target["page"] = editor_page
            await editor_page.wait_for_timeout(1200)

            progress("正在填写标题...")
            title_ok = await fill_wechat_title(editor_page, title)
            if not title_ok:
                diagnostic = await wechat_diagnostics(editor_page, "未找到微信公众号标题输入框")
                return {"ok": False, "error": f"未找到微信公众号标题输入框，诊断已保存：{diagnostic}"}

            progress("正在填写作者...")
            await fill_wechat_author(editor_page, (config or {}).get("author"))

            progress("正在填写正文...")
            injected = await inject_wechat_content(editor_page, content)
            if not injected:
                diagnostic = await wechat_diagnostics(editor_page, "未找到微信公众号正文编辑器")
                return {"ok": False, "error": f"未找到微信公众号正文编辑器，诊断已保存：{diagnostic}"}

            if summary:
                progress("正在填写摘要...")
                await fill_first(
                    editor_page,
                    [
                        "textarea[placeholder*='摘要']",
                        "textarea[placeholder*='选填']",
                        "textarea.digest",
                    ],
                    summary[:120],
                )

            progress("正在保存草稿...")
            saved = await click_first(
                editor_page,
                [
                    "button:has-text('保存为草稿')",
                    "button:has-text('保存')",
                    "button:has-text('存为草稿')",
                    "button:has-text('保存并群发')",
                    "a:has-text('保存为草稿')",
                    "a:has-text('保存')",
                ],
                timeout=5000,
            )
            if not saved:
                diagnostic = await wechat_diagnostics(editor_page, "未找到微信公众号保存按钮")
                return {"ok": False, "error": f"未找到微信公众号保存按钮，诊断已保存：{diagnostic}"}
            await editor_page.wait_for_timeout(1800)
            failure = await page_failure_message(editor_page)
            if failure:
                return {"ok": False, "error": f"微信公众号保存草稿未确认成功：{failure}"}
            await save_cookies(context, key)
            info = await platform_publication_info(editor_page, key, "draft_saved")
            return {"ok": True, "platform": key, **info, "message": "微信公众号草稿已保存，请在公众号后台确认后群发"}
        except Exception as exc:
            return {"ok": False, "error": f"微信公众号发布失败：{exc}"}
        finally:
            await stop_preview_task(preview_task, preview_stop)
            if session:
                close_session(key, "publish")
            if browser:
                try:
                    await asyncio.wait_for(browser.close(), timeout=5)
                except Exception:
                    pass
            else:
                try:
                    await asyncio.wait_for(context.close(), timeout=5)
                except Exception:
                    pass


async def publish_wechat_browser(title, content, cover_url="", summary="", preview=False, config=None, **kwargs):
    try:
        return await asyncio.wait_for(
            publish_wechat_browser_impl(
                title,
                content,
                cover_url=cover_url,
                summary=summary,
                preview=preview,
                config=config,
                **kwargs,
            ),
            timeout=95,
        )
    except asyncio.TimeoutError:
        return {"ok": False, "error": "\u5fae\u4fe1\u516c\u4f17\u53f7\u53d1\u5e03\u8d85\u65f6\uff0c\u5df2\u505c\u6b62\u672c\u6b21\u53d1\u5e03\u3002\u8bf7\u5230\u5e73\u53f0\u72b6\u6001\u9875\u786e\u8ba4\u767b\u5f55\u6001\u548c\u7f16\u8f91\u5668\u9875\u9762\u3002"}


def get_wechat_access_token(config):
    app_id = str(config.get("app_id") or "").strip()
    app_secret = str(config.get("app_secret") or "").strip()
    if not app_id or not app_secret:
        return {"ok": False, "error": "微信公众号 API 方案需要配置 AppID 和 AppSecret"}
    response = requests.get(
        "https://api.weixin.qq.com/cgi-bin/token",
        params={"grant_type": "client_credential", "appid": app_id, "secret": app_secret},
        timeout=20,
    )
    data = response.json()
    token = data.get("access_token")
    if not token:
        return {"ok": False, "error": data.get("errmsg") or "获取微信 access_token 失败"}
    return {"ok": True, "access_token": token}


def upload_wechat_material(access_token, image_path):
    if not image_path:
        return {"ok": False, "error": "微信公众号 API 发布需要先选择封面图"}
    mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
    with open(image_path, "rb") as file:
        response = requests.post(
            "https://api.weixin.qq.com/cgi-bin/material/add_material",
            params={"access_token": access_token, "type": "image"},
            files={"media": (image_path.name, file, mime)},
            timeout=40,
        )
    data = response.json()
    media_id = data.get("media_id")
    if not media_id:
        return {"ok": False, "error": wechat_error(data, "上传微信封面素材失败"), "raw": data}
    return {"ok": True, "media_id": media_id, "url": data.get("url", "")}


def upload_wechat_content_image(access_token, image_path):
    mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
    with open(image_path, "rb") as file:
        response = requests.post(
            "https://api.weixin.qq.com/cgi-bin/media/uploadimg",
            params={"access_token": access_token},
            files={"media": (image_path.name, file, mime)},
            timeout=40,
        )
    data = response.json()
    if not data.get("url"):
        return {"ok": False, "error": wechat_error(data, "上传微信正文图片失败"), "raw": data}
    return {"ok": True, "url": data["url"]}


def replace_wechat_local_images(access_token, content):
    def replace(match):
        prefix, src, suffix = match.group(1), match.group(2), match.group(3)
        image_path = local_upload_path(src)
        if not image_path:
            return match.group(0)
        result = upload_wechat_content_image(access_token, image_path)
        if not result.get("ok"):
            raise RuntimeError(result.get("error") or "上传微信正文图片失败")
        return f'{prefix}{result["url"]}{suffix}'

    return re.sub(r'(<img\b[^>]*\bsrc=["\'])([^"\']+)(["\'][^>]*>)', replace, content or "", flags=re.I)


async def publish_wechat_api(title, content, config=None, **kwargs):
    token_result = get_wechat_access_token(config or {})
    if not token_result.get("ok"):
        return token_result
    access_token = token_result["access_token"]
    cover_path = local_upload_path(kwargs.get("cover_url") or "")
    cover_result = upload_wechat_material(access_token, cover_path)
    if not cover_result.get("ok"):
        return cover_result

    try:
        wechat_content = replace_wechat_local_images(access_token, html_to_wechat(content))
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}

    draft_payload = {
        "articles": [
            {
                "title": title[:64] or "未命名文章",
                "author": str(config.get("author") or "").strip(),
                "digest": str(kwargs.get("summary") or "")[:120],
                "content": wechat_content,
                "content_source_url": str(config.get("content_source_url") or "").strip(),
                "thumb_media_id": cover_result["media_id"],
                "need_open_comment": 0,
                "only_fans_can_comment": 0,
            }
        ]
    }
    draft_result = post_wechat_json(
        f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={access_token}",
        draft_payload,
        timeout=40,
    )
    if not draft_result.get("ok"):
        return draft_result
    draft_media_id = draft_result["data"].get("media_id")
    if not draft_media_id:
        return {"ok": False, "error": "微信草稿创建成功但未返回 media_id", "raw": draft_result["data"]}

    if config.get("auto_publish"):
        submit_result = post_wechat_json(
            f"https://api.weixin.qq.com/cgi-bin/freepublish/submit?access_token={access_token}",
            {"media_id": draft_media_id},
            timeout=30,
        )
        if not submit_result.get("ok"):
            return submit_result
        return {
            "ok": True,
            "platform": "wechat",
            "draft_media_id": draft_media_id,
            "publish_id": submit_result["data"].get("publish_id"),
            "platform_article_id": submit_result["data"].get("publish_id") or draft_media_id,
            "platform_url": "",
            "publish_status": "submitted",
            "message": "微信公众号草稿已提交发布",
        }

    return {
        "ok": True,
        "platform": "wechat",
        "draft_media_id": draft_media_id,
        "thumb_media_id": cover_result["media_id"],
        "platform_article_id": draft_media_id,
        "platform_url": "",
        "publish_status": "draft_created",
        "message": "微信公众号草稿已创建",
    }


async def publish_wechat(title, content, config=None, **kwargs):
    config = config or {}
    if config.get("mode") == "api":
        return await publish_wechat_api(title, content, config=config, **kwargs)
    return await publish_wechat_browser(title, content, config=config, **kwargs)


async def publish_to_platform(platform_name, title, content, **kwargs):
    key = platform_key(platform_name)
    if key == "zhihu":
        return await publish_zhihu(title, content, **kwargs)
    if key == "wechat":
        return await publish_wechat(title, content, **kwargs)
    return {"ok": False, "error": f"暂不支持发布到 {platform_name}"}

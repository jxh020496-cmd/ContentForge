# ContentForge

## 这是什么

一个面向多平台内容运营的 AI 文章生成、编辑、发布和数据统计工具。

## 一句话描述

用 Unity2.ai API 生成文章，并通过浏览器/API 方案发布到微信公众号、知乎等平台。

## 怎么跑

```bash
git clone <your-repo-url>
cd <your-repo>
```

安装 Python 依赖：

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

配置 Unity2.ai API key：复制 `.env.example` 为 `.env`，并填写：

```env
UNITY2_API_KEY=xxx
UNITY2_BASE_URL=https://unity2.ai/v1
UNITY2_MODEL=gpt-5.5
FLASK_SECRET_KEY=change-me
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin123
```

启动后端：

```bash
python main.py
```

启动前端：

```bash
cd frontend
npm install
npm run dev
```

默认地址：

- 后端 API：`http://localhost:5000`
- 前端页面：`http://localhost:3000`

## 用了什么

- Unity2.ai API：`gpt-5.5`
- Python / Flask
- SQLite
- Playwright
- Vue 3 / Vite
- Axios / Pinia / Vue Router

## 主要功能

- AI 自动生成文章
- 文章管理、状态切换与微信风格编辑器
- 封面选择、图片上传、正文排版
- 平台管理：扫码登录、API/浏览器方案配置
- 平台状态：查看已配置平台的浏览器页面
- 微信公众号、知乎等平台发布
- 发布成功后绑定平台文章记录，便于后续统计
- 数据看板、平台账号信息与发布数据统计
- 定时任务：按天/周/月自动生成文章并发布

## 注意

- `.env`、`cookies/`、`browser_profiles/`、`contentforge.db` 等为本地私密或运行时文件，不应提交到仓库。
- 扫码登录产生的 cookie 和浏览器会话只保存在本地运行环境。

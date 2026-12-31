# Extra18：Agent 应用部署实战

> 从本地开发到公网访问——以 HelloAgents 智能旅行助手为例

很多同学学完第十三章，在本地顺利跑通了 `helloagents-trip-planner`，但真想发个链接给朋友体验，或者放到简历作品集里展示时，往往就卡在了“最后一步”：本地 `localhost` 跑得好好的，怎么部署到公网上？

和普通的增删改查 Web 应用相比，Agent 应用在部署时多出几处容易踩坑的工程细节：后端通常要串行调用多轮大模型并拉起 MCP 工具子进程（比如 `amap-mcp-server`），单次请求耗时动辄几十秒；前端又涉及构建期环境变量注入、跨域（CORS）以及高德地图域名白名单；如果直接裸跑本地开发命令，上线后很容易遇到超时、端口绑定失败或请求打偏。

本篇以 **HelloAgents 智能旅行助手** 为实战对象，带你完整走通两条最常用的部署路线：

- **路线一（极速上线）**：Vercel + Render 托管部署，零成本、几分钟拿到公网 HTTPS 链接，适合 Demo 演示和快速分享；
- **路线二（标准化交付）**：Docker Compose + Nginx 容器编排，同源反向代理消除跨域、可控超时与资源边界，适合长期运行和私有化交付。

---

## 目录

- [开始前准备](#开始前准备)
- [一、极速上线：Vercel + Render 部署](#一极速上线vercel--render-部署)
  - [1.1 方案简介](#11-方案简介)
  - [1.2 后端部署至 Render](#12-后端部署至-render)
  - [1.3 前端部署至 Vercel](#13-前端部署至-vercel)
  - [1.4 联调配置与效果展示](#14-联调配置与效果展示)
  - [1.5 当前方案局限](#15-当前方案局限)
- [二、标准化交付：Docker Compose + Nginx 容器编排](#二标准化交付docker-compose--nginx-容器编排)
  - [2.1 方案简介](#21-方案简介)
  - [2.2 核心配置编写](#22-核心配置编写)
  - [2.3 前端代码适配（同源反代关键修改）](#23-前端代码适配同源反代关键修改)
  - [2.4 构建、启动与公网暴露](#24-构建启动与公网暴露)
- [三、总结与进阶优化](#三总结与进阶优化)
  - [3.1 两种部署方案选型对比](#31-两种部署方案选型对比)
  - [3.2 生产级优化方向（延伸阅读）](#32-生产级优化方向延伸阅读)

---

## 开始前准备

你可以按自己的习惯选择以下任一仓库方式：

- **方式一：直接使用当前 `hello-agents` 仓库**（Fork 一份到自己账号下即可），项目路径为 `code/chapter13/helloagents-trip-planner`；
- **方式二：新建独立仓库**（本文截图以 `agents-monorepo` 为例），克隆到本地后将 `helloagents-trip-planner` 目录完整复制进去，结构更清爽、构建拉取也更快。

无论选哪种方式，先在本地把前后端完整跑通一次，确认表单提交、行程生成和地图渲染都没问题后，再提交并推送到 GitHub（注意检查 `.gitignore`，**切勿把 `.env` 密钥文件推上远程仓库**）。

---

## 一、极速上线：Vercel + Render 部署

### 1.1 方案简介

这套方案的核心思路是**前后端分离托管**：

```text
用户浏览器 ──► Vercel（托管 Vue3 静态页面 + 全球 CDN + 自动 HTTPS）
                    │
                    ▼ 跨域调用 /api/*
               Render（运行 FastAPI 后端 + HelloAgents + amap-mcp-server）
                    │
                    ▼
             大模型 API / 高德地图 API / Unsplash API
```

- **前端放 Vercel**：天然适配 Vite/Vue 项目，代码一推 GitHub 就会自动触发构建和全球 CDN 分发，自带 HTTPS 域名。
- **后端放 Render**：支持原生 Python 3 运行时，免运维服务器，免费套餐就能直接跑起 FastAPI 和 `uv` 工具链。

全程不需要买云服务器，也不需要折腾 SSL 证书，非常适合把本地 Demo 快速变成一个可访问的公网作品。

### 1.2 后端部署至 Render

打开 Render 官网：<https://render.com/>，登录并点击右上角 **Dashboard** 进入控制台。

![Render 官网首页，点击右上角 Dashboard](./images/Extra18-figures/01-render-dashboard.png)

点击右上角 **+ New** → **Web Service**。

![在 Render 控制台新建 Web Service](./images/Extra18-figures/02-render-new-web-service.png)

选择 **Git Provider** 中的 **GitHub**，按页面引导授权 Render 访问你的目标仓库（建议勾选 `Only select repositories` 仅授权 `agents-monorepo`），完成安装后回到 Render 选中该仓库。

![选择 GitHub 作为代码源](./images/Extra18-figures/03-render-connect-github.png)

![在 GitHub 授权页勾选目标仓库并安装 Render](./images/Extra18-figures/04-github-install-render.png)

![回到 Render 选择已授权的 agents-monorepo 仓库](./images/Extra18-figures/05-render-select-repo.png)

接下来按下面表格填写服务基础配置：

| 配置项 | 填写值 | 说明 |
| :--- | :--- | :--- |
| **Name** | `helloagents-trip-planner-backend` | 服务名称，可自定义 |
| **Language / Runtime** | `Python 3` | 选择原生 Python 环境（**不要选 Docker**） |
| **Branch** | `main` | 你的代码分支 |
| **Region** | `Singapore` | 相对靠近国内及高德 API，延迟更低 |
| **Root Directory** | `helloagents-trip-planner/backend` | 按你仓库里的实际后端路径填写（若直接用原 `hello-agents` 仓库则填 `code/chapter13/helloagents-trip-planner/backend`） |
| **Build Command** | `pip install -r requirements.txt && uv tool install amap-mcp-server` | 构建期安装依赖并预装 `amap-mcp-server`，避免首次请求现场拉取超时 |
| **Start Command** | `uvicorn app.api.main:app --host 0.0.0.0 --port $PORT` | 禁止使用 `python run.py`（含 `reload=True`）；必须绑定 `0.0.0.0` 和 `$PORT` |
| **Instance Type** | `Free` | 零成本验证选 Free（如需常驻不休眠、避免 512MB 内存 OOM 可选 Starter） |

![配置服务名称、Python 3 运行时、分支与 Singapore 区域](./images/Extra18-figures/06-render-basic-config.png)

![配置 Root Directory、Build/Start Command 与 Free 实例](./images/Extra18-figures/07-render-build-start-compute.png)

继续向下滚动到 **Environment Variables**，添加后端运行所需的环境变量：

| Key | Value 示例 | 必填 |
| :--- | :--- | :--- |
| `AMAP_API_KEY` | 你的高德 Web 服务 Key | **是** |
| `LLM_API_KEY` | 你的大模型 API Key | **是** |
| `LLM_MODEL_ID` | 模型名称（如 `deepseek-chat`） | 推荐 |
| `LLM_BASE_URL` | LLM 接口地址（如 `https://api.deepseek.com`） | 推荐 |
| `LLM_TIMEOUT` | `60` | 否 |
| `CORS_ORIGINS` | `https://your-trip-planner.vercel.app`（**无尾部斜杠**；还没部署 Vercel 时可先填 `http://localhost:5173` 占位） | **上线必填** |
| `UNSPLASH_ACCESS_KEY` | 你的 Unsplash Access Key | 否 |
| `LOG_LEVEL` | `INFO` | 否 |
| `PYTHON_VERSION` | `3.11.11` | 推荐 |

> **小提示**：页面底部提供 **Add from .env** 按钮，可以直接粘贴本地 `.env` 内容批量导入，省去逐条复制的麻烦。另外建议显式加上 `PYTHON_VERSION=3.11.11`，避免 Render 默认的 Python 版本与依赖不兼容。

![在 Render 中配置后端环境变量](./images/Extra18-figures/08-render-env-vars.png)

展开页面底部的 **Advanced**，将 **Health Check Path** 改为 `/health`。

![在 Advanced 中设置健康检查路径为 /health](./images/Extra18-figures/09-render-health-check.png)

确认无误后点击 **Deploy Web Service**，等待构建与部署完成。当日志出现 `Your service is live` 且顶部状态变为绿色 **Live** 时，说明后端已经跑起来了。

![后端部署成功，状态变为绿色 Live](./images/Extra18-figures/10-render-deploy-live.png)

**验证后端是否正常：**

复制 Render 分配的公网地址（形如 `https://helloagents-trip-planner-backend.onrender.com`），在本地终端执行健康检查：

```bash
curl -sf https://你的Render域名/health
```

看到如下 JSON 返回，就说明后端服务已经就绪：

```json
{"status":"healthy","service":"HelloAgents智能旅行助手","version":"1.0.0"}
```

### 1.3 前端部署至 Vercel

打开 Vercel 官网：<https://vercel.com/>，登录后在概览页点击 **Import Project**（或右上角 **Add New** → **Project**），导入同一个 GitHub 仓库。

![在 Vercel 控制台点击 Import Project 导入仓库](./images/Extra18-figures/11-vercel-import-project.png)

按下面表格填写前端构建配置：

| 配置项 | 填写值 | 说明 |
| :--- | :--- | :--- |
| **Root Directory** | `helloagents-trip-planner/frontend` | 按你仓库里的实际前端路径填写 |
| **Framework Preset** | `Vite` | Vercel 通常会自动识别 |
| **Build Command** | `npm run build` | 默认构建命令 |
| **Output Directory** | `dist` | Vite 默认打包输出目录 |

![在 Vercel 中配置前端 Root Directory 与构建参数](./images/Extra18-figures/12-vercel-project-config.png)

展开 **Environment Variables**，填入前端构建期环境变量：

| Key | Value 示例 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `VITE_API_BASE_URL` | `https://your-render-service.onrender.com` | **是** | 填入你的 Render 后端公网域名，**末尾不要带斜杠** |
| `VITE_AMAP_WEB_JS_KEY` | 你的高德 Web 端（JS API）Key | **是** | 用于 `Result.vue` 加载高德地图 |
| `VITE_AMAP_WEB_KEY` | 你的高德 Web Key | 否 | 可不填（环境变量模板预留项，前端地图加载只用 `VITE_AMAP_WEB_JS_KEY`） |

> **小提示**：`VITE_AMAP_WEB_KEY` 可以不填，不影响页面和地图功能，实际只需配置 `VITE_API_BASE_URL` 和 `VITE_AMAP_WEB_JS_KEY` 两个变量即可（如截图中所示）。

![配置前端环境变量并点击 Deploy](./images/Extra18-figures/13-vercel-env-vars.png)

点击 **Deploy**，大约半分钟即可完成构建并获得一个 `*.vercel.app` 公网访问域名。

![Vercel 前端部署成功页面](./images/Extra18-figures/14-vercel-deployed.png)

### 1.4 联调配置与效果展示

前端拿到真实域名后，别忘了补齐最后两步联调配置，否则浏览器的跨域拦截或高德地图鉴权会直接报错：

1. **回填后端 `CORS_ORIGINS`**：回到 Render 控制台 → 你的后端服务 → **Environment**，将 `CORS_ORIGINS` 更新为真实 Vercel 域名（例如 `https://agents-monorepo.vercel.app`，**注意不要带尾部斜杠**），点击保存后 Render 会自动重新部署生效。

![在 Render 环境变量中回填真实 Vercel 域名到 CORS_ORIGINS](./images/Extra18-figures/15-render-cors-update.png)

2. **配置高德控制台域名白名单**：在高德开放平台控制台，找到你的 Web 端（JS API）Key，将 Vercel 域名加入 **域名白名单**，防止地图加载失败或 Key 被盗刷。

![在高德开放平台为 Web 端 JS Key 添加域名白名单](./images/Extra18-figures/16-amap-referer-whitelist.png)

关掉本地开发服务，直接用浏览器访问你的 Vercel 公网域名，就能看到完整跑在云端的 HelloAgents 智能旅行助手了：

![公网域名访问旅行助手首页](./images/Extra18-figures/17-vercel-home-page.png)

![公网部署结果页：行程概览与高德景点地图](./images/Extra18-figures/18-vercel-result-overview-map.png)

![公网部署结果页：预算、每日行程与天气卡片](./images/Extra18-figures/19-vercel-result-days-weather.png)

### 1.5 当前方案局限

Vercel + Render 非常适合“先上线跑起来”，但真拿来做长期服务或团队交付时，很快会碰到几个硬伤：

- **免费实例休眠与冷启动**：Render Free 实例在无请求 15 分钟后会自动休眠，正如上面部署成功截图顶部提示的那样，下次访问可能带来 **50 秒以上的冷启动延迟**，叠加 Agent 本身的调用耗时，用户体验会很割裂。
- **内存与算力天花板**：Free 套餐只有 `512MB RAM / 0.1 CPU`，多智能体串行运行再拉起 `amap-mcp-server` 子进程，并发稍微一高就容易触发 OOM 或请求超时。
- **跨域与多平台维护成本**：前后端拆在两个平台，每次更换域名都要同步改 `CORS_ORIGINS`、重新构建前端静态变量、更新高德白名单，排错时还要两边来回切日志。
- **难以私有化或内网交付**：代码与运行态都托管在境外第三方 PaaS，无法直接打包交付给企业内网或自有云服务器。

要彻底解决这些问题，就需要进入下一节的标准化容器编排方案。

---

## 二、标准化交付：Docker Compose + Nginx 容器编排

### 2.1 方案简介

这一套方案把前后端打包成标准 Docker 镜像，通过 Docker Compose 编排到同一个内部网络 `trip-net` 中，并由 **Nginx 承担唯一对外入口**：

```text
用户浏览器 ──► Nginx 容器（:80，唯一对外暴露端口）
                 ├── /          ──► 直接返回 Vue3 静态资源（带 SPA 回退）
                 ├── /health    ──► 反向代理到 http://backend:8000/health
                 └── /api/*     ──► 反向代理到 http://backend:8000/api/*（长超时 + 禁用缓冲）
                                        │
                                  Docker 内部网络 trip-net
                                        │
                                        ▼
                             FastAPI 后端容器（仅 expose 8000，不暴露公网）
```

这样做有三个非常直接的工程收益：

1. **天然同源，彻底告别 CORS**：浏览器只跟同一个域名/端口的 Nginx 通信，API 走相对路径 `/api/*`，前后端不再有跨域烦恼；
2. **后端隐身在内部网络**：`backend` 只做 `expose: 8000` 而不映射到宿主机端口，外部无法绕过网关直接打后端；
3. **专为 Agent 场景调优**：Nginx 层可以显式把超时放宽到 300 秒、关闭响应缓冲（为后续 SSE 流式输出留好口子），整套环境打包后一条命令就能在本地、测试机或云服务器上原样复现。

### 2.2 核心配置编写

#### 1）后端 Docker 配置

创建 `backend/.dockerignore`（防止将本地密钥和虚拟环境打入镜像）：

```gitignore
.env
.env.*
!.env.example
venv/
.venv/
__pycache__/
*.pyc
.git/
```

创建 `backend/Dockerfile`：

```dockerfile
FROM python:3.11-slim

# 避免 Python 输出缓冲，确保容器日志实时输出；固定 uv 缓存/工具目录
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_TOOL_DIR=/opt/uv/tools \
    UV_CACHE_DIR=/opt/uv/cache \
    PATH="/opt/uv/tools/amap-mcp-server/bin:/home/appuser/.local/bin:${PATH}"

WORKDIR /app

# curl 仅用于 Docker HEALTHCHECK
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# 先复制依赖文件以充分利用构建缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && mkdir -p "${UV_TOOL_DIR}" "${UV_CACHE_DIR}" \
    && uv tool install amap-mcp-server

# 复制后端源码并切换为非 root 用户运行
COPY . .
RUN useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app /opt/uv
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -sf http://127.0.0.1:8000/health || exit 1

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### 2）前端 Docker 与 Nginx 配置

创建 `frontend/.dockerignore`：

```gitignore
node_modules/
dist/
.env
.env.*
!.env.example
.git/
```

创建多阶段构建 `frontend/Dockerfile`：

```dockerfile
# 阶段 1：构建静态资源
FROM node:20-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Vite 变量在构建期静态注入；同源反代模式下 VITE_API_BASE_URL 默认留空
ARG VITE_API_BASE_URL=""
ARG VITE_AMAP_WEB_JS_KEY=""
ARG VITE_AMAP_WEB_KEY=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_AMAP_WEB_JS_KEY=$VITE_AMAP_WEB_JS_KEY \
    VITE_AMAP_WEB_KEY=$VITE_AMAP_WEB_KEY

RUN npm run build

# 阶段 2：Nginx 托管静态文件并反向代理后端 API
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

创建 `frontend/nginx.conf`（针对 Agent 长耗时请求与未来 SSE 流式输出调优）：

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # SPA History 模式回退，防止刷新 /result 返回 404
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 静态资源缓存
    location ~* \.(js|css|png|jpg|jpeg|gif|svg|ico|woff2?)$ {
        expires 7d;
        add_header Cache-Control "public, immutable";
    }

    # 后端健康检查代理（便于外部探针通过统一入口检查）
    location = /health {
        proxy_pass http://backend:8000/health;
        proxy_set_header Host $host;
    }

    # Agent API 反向代理（核心调优区）
    location /api/ {
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # 长超时对齐：防止 4-Agent 串行调用触发 504 Gateway Timeout
        proxy_connect_timeout 30s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;

        # 关闭响应缓冲与缓存，为 SSE 流式输出做好准备
        proxy_buffering off;
        proxy_cache off;
        add_header X-Accel-Buffering no always;
    }
}
```

#### 3）Docker Compose 编排文件

在项目根目录创建 `helloagents-trip-planner/docker-compose.yml`：

```yaml
services:
  backend:
    build:
      context: ./backend
    container_name: trip-planner-backend
    restart: unless-stopped
    env_file:
      - ./backend/.env
    environment:
      - HOST=0.0.0.0
      - PORT=8000
    # 后端不直接暴露到宿主机公网端口，仅通过内部网络被 Nginx 访问
    expose:
      - "8000"
    networks:
      - trip-net
    healthcheck:
      test: ["CMD", "curl", "-sf", "http://127.0.0.1:8000/health"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s
    deploy:
      resources:
        limits:
          memory: 1536M
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

  frontend:
    build:
      context: ./frontend
      args:
        # 同源反向代理：留空使前端请求走相对路径 /api/*
        VITE_API_BASE_URL: ""
        VITE_AMAP_WEB_JS_KEY: "${VITE_AMAP_WEB_JS_KEY}"
        VITE_AMAP_WEB_KEY: "${VITE_AMAP_WEB_KEY:-}"
    container_name: trip-planner-frontend
    restart: unless-stopped
    ports:
      - "80:80"
    depends_on:
      backend:
        condition: service_healthy
    networks:
      - trip-net
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

networks:
  trip-net:
    driver: bridge
```

### 2.3 前端代码适配（同源反代关键修改）

> **踩坑提醒**：构建镜像前务必先改下面两处。否则即使 `docker-compose.yml` 传入了 `VITE_API_BASE_URL: ""`，前端请求仍会绕过 Nginx 直连 `http://localhost:8000`，导致后端容器收不到请求。

#### 1）`frontend/src/services/api.ts`

- 将 `||` 改为 `??` 并导出 `API_BASE_URL`：JS 中 `""` 为 falsy，`||` 会误回退到 `http://localhost:8000`；`??` 仅在 `undefined/null` 时回退，传 `""` 才会走同源相对路径 `/api/*`。
- 将 `timeout` 由 `120000`（2 分钟）调为 `300000`（5 分钟），对齐 Nginx 的 `proxy_read_timeout 300s`。

```ts
// 修改前
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000, // 2分钟超时
  headers: {
    'Content-Type': 'application/json'
  }
})

// 修改后
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 300000, // 5分钟超时，对齐 Nginx proxy_read_timeout
  headers: {
    'Content-Type': 'application/json'
  }
})
```

#### 2）`frontend/src/views/Result.vue`

- 复用上面导出的 `API_BASE_URL`，去掉硬编码的 `http://localhost:8000`，让景点图片请求也走同一套代理路径。

```ts
// 修改前（loadAttractionPhotos 中）
const promise = fetch(`http://localhost:8000/api/poi/photo?name=${encodeURIComponent(attraction.name)}`)

// 修改后（顶部新增 import { API_BASE_URL } from '@/services/api'）
const promise = fetch(`${API_BASE_URL}/api/poi/photo?name=${encodeURIComponent(attraction.name)}`)
```

### 2.4 构建、启动与公网暴露

完成上述配置与适配后，在项目目录下执行构建与验收（若使用原 `hello-agents` 仓库，先 `cd code/chapter13/helloagents-trip-planner`）：

> **为什么要在这里传入前端的 Key？**
> 后端密钥是在容器**运行时**通过 `env_file: ./backend/.env` 自动挂载的，不需要写到命令行里；但前端使用 Vite 打包，`VITE_*` 变量会在**镜像构建期**被静态写入 JS 产物，且 `frontend/.dockerignore` 已排除 `.env`，所以必须在 `docker compose up --build` 时通过命令行或 `--env-file frontend/.env` 显式传入 `VITE_AMAP_WEB_JS_KEY`（否则构建出的前端地图会因缺少 Key 无法加载）。

```bash
cd helloagents-trip-planner

# 传入前端构建期变量（也可直接用 --env-file frontend/.env 读取）
VITE_AMAP_WEB_JS_KEY="your_js_key" docker compose up -d --build

# 确认 backend 状态为 (healthy) 且 frontend 已运行
docker compose ps

# 通过 Nginx 统一入口验证健康检查
curl -sf http://localhost/health | python3 -m json.tool

# 查看后端启动与 MCP 初始化日志
docker compose logs -f backend

# 停止并移除容器（需要关闭服务时执行）
docker compose down
```

打开浏览器访问 `http://localhost`，测试行程规划全流程，确认每日行程、地图标记和景点图片都能正常渲染：

![Docker Compose 本地部署运行效果](./images/Extra18-figures/20-docker-local-result.png)

本地验收通过后，如果要对外提供公网 HTTPS 访问，可以按场景任选下面两种零/低成本方式：

| 方案 | 操作方式 | 优点 | 局限与适用场景 |
| :--- | :--- | :--- | :--- |
| **Cloudflare Quick Tunnel** | 安装 `cloudflared` 后执行：<br/>`cloudflared tunnel --url http://localhost:80` | 无需公网 IP、无需备案、自动分配 `*.trycloudflare.com` HTTPS 域名。 | 每次重启生成随机临时域名，不提供 SLA；适合临时演示与外部联调。 |
| **云厂商免费试用机 + 自动 HTTPS** | 在 VPS 上拉取代码并运行 `docker compose up -d --build`，前置 Caddy（或 Nginx + Certbot）终止 TLS。 | 固定域名/IP、可控超时与内存、无强制休眠。 | 需基础 Linux 防火墙（仅放行 22/80/443）与域名解析配置；适合准生产长期运行。 |

---

## 三、总结与进阶优化

### 3.1 两种部署方案选型对比

| 对比维度 | Vercel + Render（PaaS 托管） | Docker Compose + Nginx（容器编排） |
| :--- | :--- | :--- |
| **上手速度** | 极快，几分钟点点鼠标即可上线 | 中等，需准备 Dockerfile / Nginx / Compose 配置 |
| **基础成本** | 免费套餐即可跑通 | 本地免费，公网常驻需云服务器或内网穿透 |
| **跨域与网络** | 前后端分属不同域名，需维护 `CORS_ORIGINS` 与白名单 | Nginx 同源反代，零跨域，后端不暴露公网端口 |
| **冷启动与稳定性** | Free 实例闲置休眠，唤醒延迟 50s+ | 常驻运行无冷启动，支持健康检查与自动重启 |
| **资源与超时控制** | 受平台套餐限制（512MB 内存、平台固定超时） | 内存上限、Nginx 超时与缓冲策略完全自主可控 |
| **适用场景** | 个人作品集、黑客松、快速对外演示 | 团队联调、私有化交付、云服务器准生产部署 |

**选型建议**：如果是第一次把 Agent 项目放到公网上做展示，先用 **Vercel + Render** 把链路跑通、拿到可分享链接；一旦需要长期在线、团队协作或准备往生产环境演进，直接切换到 **Docker Compose + Nginx**。

### 3.2 生产级优化方向（延伸阅读）

把应用成功部署上网只是第一步，如果想让它扛住更多真实用户访问，可以沿着下面四个方向继续打磨：

- **长任务超时对齐与事件循环治理**
  整条链路里，前端 `axios` 超时、Nginx `proxy_read_timeout` 和后端模型调用总耗时必须自外向内逐层对齐，否则任意一层先断都会让用户白等。另外，当前 `trip.py` 中 `async def plan_trip` 直接同步调用了 `agent.plan_trip(request)`，会阻塞 FastAPI 主事件循环（高耗时期间甚至会拖慢 `/health` 探针），生产环境建议将其改为普通 `def`（交由线程池执行）或彻底异步化。

- **SSE 流式进度推送**
  目前 `Home.vue` 靠 `setInterval` 模拟进度条，用户并不知道后端真实跑到哪一步了。后续可以用 FastAPI 的 `StreamingResponse` 实现 SSE（Server-Sent Events），按「景点搜索 → 天气查询 → 酒店推荐 → 行程整合」实时推送阶段状态；我们在 `nginx.conf` 中已经提前关掉了 `proxy_buffering` 并加上了 `X-Accel-Buffering: no`，升级时网关层基本零改动。

- **生命周期与多用户隔离**
  当前 `get_trip_planner_agent()` 使用全局单例维护多智能体实例，多人并发请求时容易出现对话状态串扰或 MCP 子进程阻塞。进入多用户场景后，应按请求隔离 Agent 上下文与历史记录，对 `amap-mcp-server` 子进程做好生命周期管理与异常自恢复，并将 API Key 统一收口到密钥管理服务或安全环境变量中。

- **可观测性与生产演进（结构化日志、缓存与异步队列）**
  线上排障不能只靠翻 `print()`：建议接入结构化日志（记录 `request_id`、各 Agent 耗时、工具入参/出参与 Token 用量），并结合 Langfuse 或 OpenTelemetry 做全链路 Trace。对于高频查询的城市天气和景点 POI，可以引入 Redis 做短时缓存减少重复调用；当规划任务更复杂、耗时长达数分钟时，则可以进一步演进为异步任务队列（如 Celery / Arq + 状态轮询或 WebSocket 推送）。

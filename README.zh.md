<div align="center">

# VoiceCover Studio

**自托管的 AI 歌声翻唱应用。训练你自己声音的模型，再用它翻唱任何歌曲。
基于 Docker 运行；GPU 训练与转换在你自己的 Google Colab 上进行，因此本机无需 GPU。**

<img alt="License" src="https://img.shields.io/badge/license-MIT-blue.svg">&nbsp;
<img alt="Docker" src="https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white">&nbsp;
<img alt="Python" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">

[English](README.md)&nbsp;|&nbsp;[日本語](README.ja.md)&nbsp;|&nbsp;简体中文

<!-- 在此放置演示。添加 docs/assets/demo.gif（15-30 秒：分离→转换→混音）以及
     转换前/后的音频样本，或 UI 截图。对音频类项目而言，这是吸引用户的最重要元素。 -->
*演示 GIF 与转换前 / 后的音频样本将放在这里。*

</div>

---

## 它能做什么

VoiceCover Studio 能把任意歌曲变成用你自己的声音演唱的翻唱。录制或上传你的声音，在你的
Colab GPU 上训练 RVC 模型，然后把歌曲的人声转换成你的声音并混回伴奏 ── 全部在本地 Web 应用中完成。

与托管式声音转换服务不同，一切都在你这一侧运行。应用、数据库和你的音频都留在本机，GPU 计算在
**你自己的** Colab 会话中进行，而非第三方服务器。

## 功能

| 能力 | 你能得到 |
| --- | --- |
| 完整翻唱流程 | 将歌曲分离为人声与伴奏，转换人声，再混回伴奏 |
| 专属声音模型 | 浏览器录音或上传音频，自动清理为训练数据集 |
| 无需本地 GPU | 训练与声音转换在你自己的 Google Colab 上通过 HTTP 运行 |
| 完全自托管 | 应用、数据库与文件都留在本地，不发送给第三方 |
| 后台任务队列 | 任务在 worker 进程中运行 —— 关掉浏览器也会继续 |
| 一条命令启动 | Docker Compose 一并启动 app、worker 和数据库 |

## 工作原理

```
浏览器 (React)               你的机器                           Google Colab (你的)
     |                            |                                     |
     |  提交任务 (HTTP)           |                                     |
     +--------------------------> [ FastAPI app ]                       |
                                  |   |                                 |
                                  |   +--> [ PostgreSQL 任务队列 ]      |
                                  |            ^  SKIP LOCKED           |
      本地CPU:                    |            |                        |
      分离 / 清理 / 混音      <-- [ Worker ] --+--- 训练 / 转换 -------+--> GPU
                                       |  (HTTP)
                                       +--> 结果保存到 ./data
```

app 提交任务并提供 UI。worker 从 PostgreSQL 取出任务并执行：分离、清理与混音在本地 CPU，
训练与声音转换在你的 Colab GPU。任务状态存于数据库，文件存于 `./data`。

## 快速开始

环境要求：Docker 与 Docker Compose，以及用于 Colab 的 Google 账号。

1. 克隆仓库并设置数据库密码：

   ```bash
   git clone <your-fork-url> voicecover && cd voicecover
   cp docker/db/.env.example docker/db/.env      # 然后修改 POSTGRES_PASSWORD
   ```

2. 启动整个栈（app、worker、数据库）：

   ```bash
   docker compose --env-file docker/db/.env -f docker-compose.local.yml up -d --build
   ```

3. 创建数据表（仅首次）：

   ```bash
   docker compose --env-file docker/db/.env -f docker-compose.local.yml \
     exec app sh -c "cd src/voicecover_db && alembic upgrade head"
   ```

打开 **http://127.0.0.1:8000**。若 8000 端口被占用，请在 `docker/db/.env` 中设置 `APP_PORT`。

## 连接你的 Colab GPU

训练与转换需要 GPU，由你自己的 Colab 会话提供。

1. 在 Google Colab 中打开 [`notebooks/voicecover_colab.ipynb`](notebooks/voicecover_colab.ipynb)，
   并选择 GPU 运行时。
2. 先运行安装单元格，再运行 **API 服务器** 单元格。它会打印一个公开 URL。
3. 在应用的 **设置** 页面粘贴该 URL 并保存。

现在应用会把训练与转换任务发送到你的会话。

## 使用方法

1. **添加声音数据。** 按提示录音或上传音频。它们会被分析并清理为某一说话人的数据集。
2. **训练。** 选择一个声音并开始训练。数据集发送到你的 Colab，训练好的模型会下载回来。
3. **制作翻唱。** 上传歌曲 → 分离 → 把人声转换为你的声音 → 混音并下载。
   转换可按歌曲调节：pitch、index rate、protect、volume envelope。

## 配置

| 项目 | 位置 | 默认值 |
| --- | --- | --- |
| 应用端口 | `docker/db/.env` 的 `APP_PORT` | `8000` |
| 数据库密码 | `docker/db/.env` 的 `POSTGRES_PASSWORD` | 必填 |
| 数据库主机端口 | `docker/db/.env` 的 `POSTGRES_PORT` | `5432` |
| 数据目录 | `VOICECOVER_DATA` | `./data` |

不使用 Docker？请自行启动 worker：

```bash
python -m voicecover.worker            # 常驻
python -m voicecover.worker --once     # 清空队列后退出（cron / 任务计划程序）
```

## 安全与适用范围

> VoiceCover Studio 是单用户、本地使用的工具。没有身份验证，且 CORS 完全开放。
> 请在 localhost 或可信网络中运行，不要直接暴露到公网 —— 任何能访问到它的人都能操作它并读取你的文件。
> 你的 Colab URL 与密钥以明文保存在 `./data` 目录下。

多用户与托管式「声音市场」是未来方向，见 [docs/PLAN_marketplace.md](docs/PLAN_marketplace.md)。目前尚未实现。

## 现状与路线图

目前可用：本地 Docker 栈、基于数据库的任务队列与 worker、完整的训练／转换／分离流程、
幂等任务提交、中断任务回收。

计划中：

- 多 worker 安全性、任务取消
- 存储抽象（本地文件 → 对象存储）
- 面向托管市场的身份验证与多租户

## 参与贡献

欢迎贡献。适合入门的方向：文档、演示 GIF、任务取消、存储抽象。开发环境可用 `./scripts/db.ps1 up`
启动数据库，再在本地运行后端与前端（见 [docs/](docs/)）。较大的改动请先开 issue 讨论。

## 负责任地使用

只训练你有权使用的声音，只转换你已获授权的歌曲。输出为 AI 生成 —— 分享时请予以说明。
你需对本软件的使用方式自行负责。

## 许可证

MIT（拟定）。发布时将添加 `LICENSE` 文件。

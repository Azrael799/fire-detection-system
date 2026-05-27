# Fire Detection System

基于深度学习的火灾烟雾检测系统，采用 YOLOv8 + OpenVINO 模型进行实时目标检测，提供 Web 界面进行监控、测试和日志管理。

## 目录

- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [系统架构](#系统架构)
- [目录结构](#目录结构)
- [技术栈](#技术栈)
- [环境配置](#环境配置)
  - [环境要求](#环境要求)
  - [安装步骤](#安装步骤)
  - [配置文件](#配置文件)
- [快速开始](#快速开始)
- [使用指南](#使用指南)
  - [登录系统](#登录系统)
  - [实时监控](#实时监控)
  - [图片/视频测试](#图片视频测试)
  - [检测历史](#检测历史)
  - [系统设置](#系统设置)
- [Docker 部署](#docker-部署)
- [API 接口](#api-接口)
- [开发指南](#开发指南)
- [常见问题](#常见问题)

---

## 项目简介

本系统是一个面向公共场所的智能火灾烟雾检测平台，利用深度学习目标检测算法实现对监控画面中火焰和烟雾的实时识别。系统支持本地摄像头、网络摄像头（IP Camera）以及离线图片/视频文件检测，并能在检测到火灾时自动发送邮件告警。

### 主要应用场景

- 仓库、工厂火灾预警
- 商场、学校等公共场所监控
- 森林防火监控
- 智能家居安全系统

## 功能特性

| 功能 | 描述 |
|------|------|
| **用户认证** | 安全的登录系统，默认管理员账号 `admin / admin123` |
| **实时监控** | 支持本地摄像头（Camera 0）和网络摄像头实时检测 |
| **图片检测** | 上传单张图片，返回检测框、置信度、目标类别 |
| **视频检测** | 上传视频文件，实时流式返回检测结果 |
| **检测日志** | 记录所有报警事件，包含时间、类型、置信度、截图 |
| **日志导出** | 支持多选记录导出为 Excel 报表（含截图） |
| **邮件告警** | 检测到火灾时自动发送邮件通知 |
| **模型管理** | 支持上传 OpenVINO IR 格式模型（XML + BIN） |
| **参数调优** | 可动态调整置信度阈值（Conf）和 IOU 阈值 |

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                      用户端浏览器                         │
│   ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│   │ Dashboard │  │   Test   │  │ History  │  │Settings│ │
│   └────┬─────┘  └────┬─────┘  └────┬─────┘  └───┬────┘ │
└────────┼───────────┼───────────┼──────────────┼──────┘
         │           │           │              │
         └───────────┴─────┬─────┴──────────────┘
                           │
                    ┌──────▼──────┐
                    │   Flask     │
                    │   Web API   │
                    └──────┬──────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
  ┌──────▼──────┐  ┌───────▼──────┐  ┌──────▼──────┐
  │ OpenVINO    │  │   SQLite     │  │   SMTP       │
  │ Detector    │  │  Database    │  │   Email      │
  └─────────────┘  └──────────────┘  └──────────────┘
```

### 工作流程

1. **实时监控模式**：摄像头捕获帧 → 异步推理 → 检测结果可视化 → 前端实时更新
2. **报警触发**：检测到 Fire/Smoke → 保存截图 → 写入数据库 → 发送邮件
3. **离线测试模式**：上传文件 → 逐帧检测 → 返回统计结果

## 目录结构

```
fire_detection_system/
├── app/                          # 应用主目录
│   ├── __init__.py              # Flask 应用工厂
│   ├── models.py                # 数据库模型（User, DetectionLog）
│   ├── routes.py                 # 路由和视图函数
│   ├── utils.py                  # YOLOv8 检测器和工具函数
│   ├── static/                   # 静态资源
│   │   ├── alerts/               # 报警截图存储
│   │   ├── css/
│   │   │   └── main.css          # 样式文件
│   │   ├── images/
│   │   │   └── fire.png          # 图标资源
│   │   ├── js/
│   │   │   ├── history.js        # 历史记录页面 JS
│   │   │   ├── monitoring.js      # 实时监控 JS
│   │   │   ├── settings.js        # 设置页面 JS
│   │   │   └── testing.js         # 测试页面 JS
│   │   ├── results/              # 检测结果存储
│   │   └── uploads/              # 用户上传文件存储
│   └── templates/                # HTML 模板
│       ├── base.html            # 基础模板
│       ├── dashboard.html        # 实时监控页面
│       ├── history.html          # 检测历史页面
│       ├── login.html            # 登录页面
│       ├── settings.html         # 系统设置页面
│       └── test.html             # 图片/视频测试页面
├── interference_models/          # OpenVINO IR 模型文件
│   ├── best.xml                 # 模型结构
│   └── best.bin                 # 模型权重
├── models/                      # PyTorch 原生模型
│   └── best.pt                  # YOLOv8 模型权重
├── instance/                    # SQLite 数据库目录
│   └── fire_detection.db        # 数据库文件
├── config.py                    # 配置文件（不上传 GitHub）
├── config.py.example            # 配置模板
├── requirements.txt            # Python 依赖
├── run.py                       # 应用入口
├── Dockerfile                   # Docker 配置
├── .dockerignore               # Docker 忽略文件
└── .gitignore                  # Git 忽略文件
```

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| **前端** | HTML5 + CSS3 + JavaScript | 响应式 Web 界面 |
| **后端** | Flask 3.0 | 轻量级 Web 框架 |
| **认证** | Flask-Login | 用户会话管理 |
| **数据库** | SQLite + SQLAlchemy | ORM 数据库访问 |
| **深度学习** | OpenVINO Runtime 2024 | Intel 推理引擎 |
| **目标检测** | YOLOv8 | 目标检测算法 |
| **图像处理** | OpenCV 4.9 + NumPy | 图像预处理 |
| **邮件** | smtplib | Python 内置邮件发送 |
| **数据导出** | Pandas + Openpyxl | Excel 报表生成 |
| **部署** | Docker | 容器化部署 |

---

## 环境配置

### 环境要求

| 要求 | 版本 | 说明 |
|------|------|------|
| Python | 3.10+ | 推荐 3.10 或 3.11 |
| pip | 22.0+ | Python 包管理器 |
| OpenVINO | 2024.x | Intel 推理运行时 |
| 系统内存 | 4GB+ | 建议 8GB |
| 磁盘空间 | 2GB+ | 用于模型和缓存 |

### 安装步骤

#### 1. 克隆项目

```bash
git clone https://github.com/你的用户名/fire-detection-system.git
cd fire-detection-system
```

#### 2. 创建虚拟环境（推荐）

```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate
```

#### 3. 安装依赖

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

如果安装 OpenCV 失败，尝试：

```bash
pip install opencv-python-headless
```

#### 4. 配置环境

```bash
# 复制配置模板
cp config.py.example config.py

# 编辑 config.py，填入你的配置：
# - SECRET_KEY: 设置一个新的随机密钥
# - SENDER_EMAIL: 你的 QQ 邮箱
# - SENDER_PASSWORD: 邮箱授权码
```

#### 5. 获取邮箱授权码（用于邮件告警）

1. 登录 [QQ 邮箱](https://mail.qq.com)
2. 设置 → 账户 → POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV服务
3. 开启 "SMTP 服务"
4. 生成授权码（16位）
5. 将授权码填入 `config.py` 的 `SENDER_PASSWORD`

### 配置文件

`config.py` 主要配置项：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `SECRET_KEY` | `bishe-fire-detection-key-123` | Session 加密密钥，生产环境请修改 |
| `SQLALCHEMY_DATABASE_URI` | `sqlite:///instance/database.db` | 数据库路径 |
| `UPLOAD_FOLDER` | `app/static/uploads` | 用户上传文件存储路径 |
| `RESULT_FOLDER` | `app/static/results` | 检测结果存储路径 |
| `MODELS_PATH` | `interference_models` | OpenVINO 模型目录 |
| `SMTP_SERVER` | `smtp.qq.com` | QQ 邮箱 SMTP 服务器 |
| `SMTP_PORT` | `465` | SSL 端口 |
| `SENDER_EMAIL` | `your-email@qq.com` | 发件邮箱 |
| `SENDER_PASSWORD` | `your-auth-code` | 邮箱授权码 |

---

## 快速开始

### 1. 启动服务

```bash
python run.py
```

终端输出类似：

```
正在创建默认管理员账号...
管理员账号初始化成功: admin / admin123
 * Running on http://127.0.0.1:5000
```

### 2. 访问系统

打开浏览器访问：**http://localhost:5000**

### 3. 登录系统

- 用户名：`admin`
- 密码：`admin123`

### 4. 开始使用

| 页面 | 路径 | 功能 |
|------|------|------|
| 仪表盘 | `/dashboard` | 实时监控 |
| 系统测试 | `/test` | 图片/视频检测 |
| 检测历史 | `/history` | 查看报警日志 |
| 系统设置 | `/settings` | 配置管理 |

---

## 使用指南

### 登录系统

1. 访问登录页面
2. 输入用户名和密码
3. 点击"登录"按钮
4. 登录成功后自动跳转到仪表盘

> ⚠️ 首次登录后请立即修改默认密码！

### 实时监控

**仪表盘页面** (`/dashboard`) 提供实时监控功能：

1. **选择视频源**：
   - Camera 0：本地默认摄像头
   - Camera 1/2：其他已连接摄像头
   - Camera 2：IP 摄像头（在设置中配置 URL）

2. **监控画面**：实时显示检测画面，检测到的目标会用彩色框标注：
   - 🔴 红色框：Fire（火焰）
   - 🔵 蓝色框：Smoke（烟雾）

3. **报警触发**：检测到火灾时，系统会：
   - 保存报警截图到 `app/static/alerts/`
   - 将记录写入数据库
   - 发送邮件通知（如已配置）

4. **动态参数调整**：
   - 置信度阈值：默认 0.25，值越高检测越严格
   - IOU 阈值：默认 0.45，用于 NMS 非极大值抑制

### 图片/视频测试

**系统测试页面** (`/test`) 提供离线检测功能：

#### 图片检测

1. 选择检测类型为"图片"
2. 上传图片文件（支持 JPG、PNG）
3. 设置置信度和 IOU 阈值
4. 点击"开始检测"
5. 查看检测结果：
   - 检测到的目标数量
   - 平均置信度
   - 各类别的检测数量
   - 标注后的图片

#### 视频检测

1. 选择检测类型为"视频"
2. 上传视频文件（支持 MP4、AVI、MOV）
3. 点击"开始检测"
4. 系统实时流式处理并显示检测画面
5. 显示实时统计信息（帧率、检测数量等）

### 检测历史

**检测历史页面** (`/history`) 管理报警记录：

1. **查看记录**：分页展示所有报警日志
2. **删除记录**：
   - 单条删除：点击删除按钮
   - 批量删除：勾选多条记录 → 点击"删除选中"
3. **导出报表**：
   - 勾选需要导出的记录
   - 点击"导出选中"
   - 下载包含截图的 Excel 文件

#### Excel 导出格式

| 列名 | 说明 |
|------|------|
| 记录ID | 日志序号 |
| 报警时间 | 精确到秒的时间戳 |
| 目标类型 | Fire 或 Smoke |
| 置信度 | 0-100% |
| 截图预览 | 报警时的图像 |

### 系统设置

**系统设置页面** (`/settings`) 配置系统参数：

#### 用户信息设置

| 字段 | 说明 |
|------|------|
| 用户名 | 登录用户名 |
| 新密码 | 留空则不修改，填写需 ≥6 位 |
| IP 摄像头地址 | RTSP/HTTP 流地址 |
| 报警接收邮箱 | 接收火灾告警邮件的地址 |

#### 邮件发送设置

| 字段 | 说明 |
|------|------|
| 发件邮箱 | 用于发送告警邮件的 QQ 邮箱 |
| 邮箱授权码 | QQ 邮箱 SMTP 授权码（非登录密码） |

#### 模型管理

1. **查看模型列表**：显示 `interference_models/` 目录下的所有 XML 模型
2. **上传新模型**：
   - 点击上传按钮
   - 同时选择 `.xml` 和 `.bin` 文件
   - 等待上传完成
3. **切换模型**：从下拉列表选择不同模型

---

## Docker 部署

### 构建镜像

```bash
docker build -t fire-detection .
```

### 运行容器

```bash
# 基础运行
docker run -d -p 5000:5000 --name fire-detection fire-detection

# 挂载数据卷（持久化数据）
docker run -d -p 5000:5000 \
  -v $(pwd)/instance:/app/instance \
  -v $(pwd)/app/static/uploads:/app/app/static/uploads \
  -v $(pwd)/app/static/alerts:/app/app/static/alerts \
  --name fire-detection \
  fire-detection
```

### 访问容器

- 容器内部端口：5000
- 映射到主机端口：5000
- 访问地址：**http://localhost:5000**

---

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 首页，重定向到登录或仪表盘 |
| `/login` | GET/POST | 用户登录 |
| `/logout` | GET | 用户登出 |
| `/dashboard` | GET | 实时监控页面 |
| `/video_feed` | GET | 视频帧流（测试模式） |
| `/video_stats` | GET | 视频检测统计 |
| `/check_alert` | GET | 检查是否有新报警 |
| `/live_feed/<id>` | GET | 实时监控帧流 |
| `/history` | GET | 检测历史页面 |
| `/delete_log/<id>` | GET | 删除单条记录 |
| `/bulk_action` | POST | 批量操作（删除/导出） |
| `/test` | GET/POST | 图片/视频测试 |
| `/settings` | GET/POST | 系统设置 |
| `/upload_model` | POST | 上传模型文件 |
| `/update_live_thresholds` | POST | 更新实时检测阈值 |

---

## 开发指南

### 添加新的检测类别

1. 修改 `app/utils.py` 中的 `self.classes` 列表：

```python
self.classes = ['Fire', 'Smoke', 'YourNewClass']
```

2. 在对应的训练脚本中导出新模型为 OpenVINO IR 格式
3. 在系统设置页面上传新模型

### 修改数据库模型

1. 编辑 `app/models.py`
2. 删除旧数据库：`rm instance/fire_detection.db`
3. 重新运行：`python run.py`（自动创建新数据库）

### 添加新的页面

1. 在 `app/templates/` 创建 HTML 模板
2. 在 `app/routes.py` 添加路由：

```python
@main.route('/new_page')
@login_required
def new_page():
    return render_template('new_page.html')
```

---

## 常见问题

### Q: 启动时报错 "No module named 'openvino'"

**A**: OpenVINO Runtime 未正确安装。执行：

```bash
pip install openvino
```

### Q: 邮件发送失败

**A**: 检查以下配置：
1. QQ 邮箱 SMTP 服务是否开启
2. 授权码是否正确（不是登录密码）
3. 收件邮箱地址是否正确

### Q: 上传文件显示 "请先上传文件"

**A**: 视频检测需要先上传文件。确保：
1. 文件大小不超过服务器限制
2. 文件格式为支持的视频格式（MP4、AVI、MOV）

### Q: 实时监控画面不显示

**A**: 检查：
1. 摄像头是否正常连接
2. IP 摄像头 URL 是否正确（需支持 MJPEG 流）
3. 浏览器是否允许摄像头访问

### Q: 模型加载失败

**A**: 确保 `interference_models/` 目录下同时存在：
- `.xml` 文件（模型结构）
- `.bin` 文件（模型权重）

---

## License

本项目仅供学习和研究使用。

## 致谢

- [YOLOv8](https://github.com/ultralytics/ultralytics) - YOLOv8 目标检测模型
- [OpenVINO](https://docs.openvino.ai/) - Intel 推理引擎
- [Flask](https://flask.palletsprojects.com/) - Web 框架

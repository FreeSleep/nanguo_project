# 南国食品项目管理系统 / Nanguo Food Project Management System

基于 Flask 的项目全生命周期管理系统，适用于海南南国食品有限公司的内部项目审批与管理。

## 功能特性

- **用户管理** — 多角色权限系统（普通员工、部门负责人、公司领导、管理员）
- **项目申报** — 员工提交新项目，选择审批部门
- **审批流程** — 部门负责人审批 → 公司领导决策 → 验收 → 完成
- **7天倒计时机制** — 每个环节超时自动退回上一阶段，并发送通知
- **临期提醒** — 到期前3-4天普通提醒，1-2天紧急提醒
- **站内消息** — 内置消息通知系统，流程节点自动推送提醒
- **项目看板** — 查看已完成项目，支持分页浏览
- **操作日志** — 所有关键操作自动记录审计日志
- **部门管理** — 支持新增和管理部门
- **项目报表** — 支持导出项目数据

## 技术栈

| 技术 | 用途 |
|------|------|
| Python Flask | Web 框架 |
| PyMySQL | 数据库连接 |
| MySQL | 数据库 |
| Bootstrap 5 | 前端 UI |
| pandas | 数据处理与导出 |
| Werkzeug | 密码加密 |

## 快速开始

### 环境要求

- Python 3.8+
- MySQL 5.7+
- pip

### 安装步骤

1. 克隆仓库
   ```bash
   git clone https://github.com/FreeSleep/nanguo_project.git
   cd nanguo_project
   ```

2. 安装依赖
   ```bash
   pip install -r requirements.txt
   ```

3. 配置数据库
   - 创建 MySQL 数据库（默认库名：`nanguo_project_db`）
   - 修改 `config.py` 中的数据库连接信息

4. 初始化数据库表（在 MySQL 中执行）
   ```sql
   -- users 用户表
   CREATE TABLE users (
       id INT AUTO_INCREMENT PRIMARY KEY,
       username VARCHAR(50) UNIQUE NOT NULL,
       password VARCHAR(255) NOT NULL,
       role ENUM('管理员','公司领导','部门负责人','普通员工') NOT NULL,
       department_id INT,
       status VARCHAR(20) DEFAULT '正常'
   );

   -- departments 部门表
   CREATE TABLE departments (
       id INT AUTO_INCREMENT PRIMARY KEY,
       name VARCHAR(100) NOT NULL
   );

   -- projects 项目表
   CREATE TABLE projects (
       id INT AUTO_INCREMENT PRIMARY KEY,
       title VARCHAR(200) NOT NULL,
       project_text TEXT,
       proposer_id INT NOT NULL,
       department_id INT NOT NULL,
       project_stage VARCHAR(20) NOT NULL DEFAULT '审批',
       create_time DATETIME DEFAULT CURRENT_TIMESTAMP
   );

   -- messages 站内消息表
   CREATE TABLE messages (
       id INT AUTO_INCREMENT PRIMARY KEY,
       getter_id INT NOT NULL,
       sender_id INT NOT NULL,
       message_text TEXT NOT NULL,
       is_read TINYINT DEFAULT 0,
       created_at DATETIME DEFAULT CURRENT_TIMESTAMP
   );

   -- operation_logs 操作日志表
   CREATE TABLE operation_logs (
       id INT AUTO_INCREMENT PRIMARY KEY,
       user_id INT,
       operation_text TEXT NOT NULL,
       operation_type VARCHAR(50),
       created_at DATETIME DEFAULT CURRENT_TIMESTAMP
   );
   ```

5. 运行应用
   ```bash
   python app.py
   ```

6. 访问 http://localhost:5000

## 角色说明

| 角色 | 权限 |
|------|------|
| 管理员 | 用户管理、部门管理、查看所有项目、操作日志 |
| 公司领导 | 项目决策、查看公司项目、项目申报 |
| 部门负责人 | 项目审批、项目验收、查看部门项目、项目申报 |
| 普通员工 | 项目申报、查看我的项目 |

## 项目流程

```
申报(普通员工) → 审批(部门负责人) → 决策(公司领导) → 验收(部门负责人) → 完成
       ↑              ↑                   ↑               ↑
       └── 驳回退回 ──┘                   └── 过期退回 ──┘
```

- 每个环节有 **7天倒计时**，超时自动退回
- 退回后可修改重新提交
- 每个节点自动发送站内消息通知

## 目录结构

```
nanguo_project/
├── app.py                 # Flask 主应用（路由与业务逻辑）
├── config.py              # 配置文件（数据库连接、密钥）
├── db.py                  # 数据库操作封装
├── requirements.txt       # Python 依赖
├── static/
│   └── css/
│       └── style.css      # 自定义样式
├── templates/             # HTML 模板（20+ 页面）
│   ├── base.html          # 基础布局模板
│   ├── index.html         # 首页/仪表盘
│   ├── login.html         # 登录页
│   ├── register.html      # 注册页
│   ├── project_submit.html    # 项目申报
│   ├── approval_list.html     # 审批列表
│   ├── approval_project.html  # 审批详情
│   ├── decision_list.html     # 决策列表
│   ├── decision_project.html  # 决策详情
│   ├── acceptance_list.html   # 验收列表
│   ├── acceptance_project.html# 验收详情
│   ├── dashboard.html         # 项目看板
│   ├── my_projects.html       # 我的项目
│   ├── messages.html          # 站内消息
│   ├── user_manage.html       # 用户管理
│   ├── operation_logs.html    # 操作日志
│   ├── project_history.html   # 项目历史
│   ├── project_report.html    # 项目报表
│   ├── reapply_project.html   # 重新申请
│   └── view_projects.html     # 查看项目
└── 导出文件/               # 导出数据
```

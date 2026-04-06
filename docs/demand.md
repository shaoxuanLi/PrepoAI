# PreproAI 数据标注平台 — 需求文档

> 版本：v2.0 | 最后更新：2026-04-06

---

## 一、项目背景

随着人工智能从判别式模型（CV/NLP）向生成式大模型（LLM）演进，高质量数据标注成为模型迭代的核心驱动力。当前主流标注平台多诞生于 CV 时代，其架构与交互逻辑难以适配 LLM 的监督微调（SFT）和 RLHF 对齐需求。

本项目为 Pacman 实验室构建一套专注于 **多模态 LLM 训练数据** 的高效标注与管理平台，聚焦于 **SFT 监督微调** 和 **RLHF 人类反馈对齐** 两大场景。

---

## 二、系统架构

采用前后端分离架构，由以下四层组成：

### 2.1 用户端（Frontend）

- **技术栈**：React + TypeScript
- **UI 风格**：Apple 风格，科技感、简洁、直观
- **国际化**：支持中/英文，本地化文件存放于 `locales/` 目录
- **交互要求**：全流程支持键盘快捷键操作，最大限度减少鼠标依赖
- **实时通知**：通过 WebSocket/SSE 接收任务状态变更推送（退回通知、积分到账等）

### 2.2 服务端（Backend）

| 组件 | 技术选型 | 职责 |
|------|----------|------|
| API 服务 | FastAPI | 异步高并发响应，任务分发与业务逻辑 |
| 任务编排 | Celery + Redis | ETL 清洗、大数据导入、数据导出、预标注等异步任务 |
| 定时调度 | Celery Beat | 租约超时扫描、定期质量统计 |
| AI 推理节点 | 独立服务 | 预标注、交互式辅助标注 |

### 2.3 存储层（Storage）

| 组件 | 技术选型 | 用途 |
|------|----------|------|
| 关系数据库 | PostgreSQL | 用户、组织、项目、任务、标注尝试、质量指标等结构化数据 |
| 文档数据库 | MongoDB | 任务原始内容、标注结果、金标准等灵活 JSON 数据 |
| 向量数据库 | Milvus | 文本/图像向量，语义去重与相似度搜索 |
| 对象存储 | MinIO/S3 | 原始大文件、图片及导出结果 |
| 缓存 | Redis | 高并发抢单锁、标注草稿（TTL）、任务队列、会话缓存 |

### 2.4 部署

- 支持 Docker 容器化部署
- 支持内网私有化部署，物理隔离外部网络

---

## 三、用户角色与权限

### 3.1 角色定义

系统定义 4 种角色：

| 角色 | 标识 | 权限说明 | 可访问页面 |
|------|------|----------|------------|
| 管理员 | `admin` | 全部权限：增删查改项目、用户、数据、质量配置 | 所有页面 |
| 雇主/甲方 | `employer` | 创建项目、导入数据、查看数据看板 | 项目管理、数据看板 |
| 标注员 | `annotator` | 认领标注、参与仲裁、管理金标准、查看个人历史与积分 | 标注工作台、仲裁工作台、收益监控、账号管理 |
| 审核员 | `auditor` | 仲裁和质量检查（不执行标注） | 质检工作台 |

> **说明**：标注员角色合并了原 `senior_annotator` 的全部权限，所有标注员均可参与仲裁和金标准管理。

### 3.2 注册与角色分配

- **公开注册**：仅允许注册为 `annotator` 角色，注册接口不接受 role 参数
- **其他角色**：由 `admin` 通过管理后台创建或通过修改角色接口分配
- 防止任何人自行注册为高权限角色

### 3.3 组织隔离

- 每个用户归属一个组织（Organization），每个项目归属一个组织
- 所有数据查询按组织维度隔离：用户仅可见本组织内的项目、任务和数据
- employer 仅可管理自己创建的项目
- annotator 仅可见本组织任务广场中的任务
- auditor 仅可审核本组织项目中的任务

### 3.4 权限矩阵

| 操作 | admin | employer | annotator | auditor |
|------|-------|----------|-----------|---------|
| 用户管理（增删改查） | 全部 | - | - | - |
| 创建用户（任意角色） | 是 | - | - | - |
| 创建项目 | 是 | 是（本组织） | - | - |
| 导入数据 | 是 | 是（自有项目） | - | - |
| 查看项目列表 | 全组织 | 自有项目 | 本组织可见 | 本组织可见 |
| 认领/执行标注 | - | - | 是 | - |
| 提交标注结果 | - | - | 是 | - |
| 审核任务 | 是 | - | - | 是 |
| 仲裁决定 | 是 | - | 是 | 是 |
| 金标准管理 | 是 | - | 是 | - |
| 数据导出 | 是 | 是（自有项目） | - | - |
| 管理看板 | 是 | 是（自有项目） | - | 是（质量维度） |
| 个人看板/收益 | 是 | - | 是 | 是 |

---

## 四、数据模型

### 4.1 PostgreSQL 数据模型

#### Organization（组织表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| name | VARCHAR(255) UNIQUE | 组织名称 |
| created_at | TIMESTAMP | 创建时间 |

#### User（用户表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| organization_id | INTEGER FK→Organization | 所属组织 |
| username | VARCHAR(64) UNIQUE | 用户名 |
| email | VARCHAR(255) UNIQUE | 邮箱 |
| password_hash | VARCHAR(255) | bcrypt 哈希密码 |
| role | ENUM | admin / employer / annotator / auditor |
| points | INTEGER DEFAULT 0 | 积分 |
| is_active | BOOLEAN DEFAULT TRUE | 账号状态 |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |

#### Project（项目表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| organization_id | INTEGER FK→Organization | 所属组织 |
| name | VARCHAR(255) | 项目名称 |
| client_name | VARCHAR(255) | 甲方名称 |
| description | TEXT | 项目描述 |
| modality | ENUM | 数据模态：text / image / audio / video |
| annotation_type | ENUM | 标注类型：rating / comparison / sft |
| status | ENUM | blank / in_progress / completed / archived |
| progress | FLOAT DEFAULT 0.0 | 完成进度 0.0~1.0 |
| total_tasks | INTEGER DEFAULT 0 | 总任务数 |
| completed_tasks | INTEGER DEFAULT 0 | 已完成任务数 |
| required_annotations_per_task | INTEGER DEFAULT 1 | 每个任务需要的标注人数（用于交叉标注） |
| show_ai_suggestions | BOOLEAN DEFAULT TRUE | 是否向标注员展示 AI 预标注建议 |
| created_by | INTEGER FK→User | 创建者 |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |

#### Task（任务表 — 数据样本单元）

> 一个 Task 代表一条待标注的数据样本。多人交叉标注时，同一个 Task 可有多条 AnnotationAttempt。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| project_id | INTEGER FK→Project | 所属项目 |
| content_doc_id | VARCHAR(64) | MongoDB 中任务内容的 ObjectId |
| modality | ENUM | 数据模态（继承自项目） |
| annotation_type | ENUM | 标注类型（继承自项目） |
| is_golden | BOOLEAN DEFAULT FALSE | 是否为金标准数据 |
| golden_doc_id | VARCHAR(64) NULL | 金标准标注在 MongoDB 中的 ObjectId |
| required_annotations | INTEGER DEFAULT 1 | 需要的标注次数 |
| current_annotations | INTEGER DEFAULT 0 | 已完成的标注次数 |
| status | ENUM | pending / in_progress / annotated / under_review / finalized |
| created_at | TIMESTAMP | 创建时间 |

**Task 状态说明**：

| 状态 | 说明 |
|------|------|
| pending | 无人认领（或所有标注位均空闲） |
| in_progress | 至少一个标注尝试正在进行 |
| annotated | 已收集足够数量的标注结果 |
| under_review | 质量检测触发审核（金标准不匹配/一致性低） |
| finalized | 终审通过 |

#### AnnotationAttempt（标注尝试表 — 标注员的一次工作）

> 一个 AnnotationAttempt 代表一个标注员对某个 Task 的一次标注工作。支持同一标注员多次修订（revision），历史结果不删除。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| task_id | INTEGER FK→Task | 所属任务 |
| annotator_id | INTEGER FK→User | 标注员 |
| revision | INTEGER DEFAULT 1 | 修订版本号（退回重标时递增） |
| status | ENUM | claimed / submitted / approved / rejected |
| result_doc_id | VARCHAR(64) NULL | 标注结果在 MongoDB 中的 ObjectId |
| draft_key | VARCHAR(128) NULL | Redis 中的草稿缓存键 |
| lease_expires_at | TIMESTAMP NULL | 租约过期时间（认领时设置） |
| started_at | TIMESTAMP NULL | 开始时间 |
| submitted_at | TIMESTAMP NULL | 提交时间 |
| created_at | TIMESTAMP | 创建时间 |

**AnnotationAttempt 状态说明**：

| 状态 | 说明 |
|------|------|
| claimed | 标注员已认领，正在标注 |
| submitted | 标注员已提交结果 |
| approved | 审核通过 |
| rejected | 审核退回，需重新标注 |

**退回重标流程**：当 attempt 被 reject 时，系统创建一条新的 AnnotationAttempt（`revision + 1`），原有 `result_doc_id` 保留不删除，确保完整的审计追溯链。

#### QualityMetric（质量指标表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| task_id | INTEGER FK→Task | 关联任务 |
| project_id | INTEGER FK→Project | 关联项目 |
| annotator_id | INTEGER FK→User NULL | 标注员（单人指标时填） |
| metric_type | ENUM | 指标类型：weighted_kappa / pairwise_agreement / kendall_tau / rubric_score / golden_match |
| metric_value | FLOAT | 指标值 |
| detail_json | JSONB | 详细计算结果 |
| arbitration_result | ENUM NULL | approved / rejected / revised |
| arbitrator_id | INTEGER FK→User NULL | 仲裁人 |
| comment | TEXT NULL | 仲裁说明 |
| created_at | TIMESTAMP | 创建时间 |

#### PointsLog（积分变更日志表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| user_id | INTEGER FK→User | 用户 |
| delta | INTEGER | 积分变化量 |
| reason | VARCHAR(255) | 变更原因 |
| operator_id | INTEGER FK→User | 操作者 |
| created_at | TIMESTAMP | 变更时间 |

#### DatasetVersion（数据集版本表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| project_id | INTEGER FK→Project | 关联项目 |
| version | VARCHAR(32) | 版本号，如 v1.0 |
| format | ENUM | 导出格式：jsonl / coco |
| status | ENUM | processing / completed / failed |
| celery_task_id | VARCHAR(128) NULL | Celery 异步任务 ID |
| filters_snapshot | JSONB | 导出时使用的筛选条件快照 |
| total_records | INTEGER DEFAULT 0 | 包含记录数 |
| file_path | VARCHAR(512) NULL | 导出文件在对象存储中的路径 |
| error_message | TEXT NULL | 导出失败时的错误信息 |
| created_by | INTEGER FK→User | 创建者 |
| created_at | TIMESTAMP | 创建时间 |

#### TokenUsageLog（AI 调用用量日志表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | SERIAL PK | 自增主键 |
| user_id | INTEGER FK→User | 调用者 |
| project_id | INTEGER FK→Project NULL | 关联项目 |
| model | VARCHAR(64) | 调用的模型名称 |
| prompt_tokens | INTEGER | 输入 token 数 |
| completion_tokens | INTEGER | 输出 token 数 |
| total_tokens | INTEGER | 总 token 数 |
| created_at | TIMESTAMP | 调用时间 |

### 4.2 MongoDB 数据模型

#### task_content 集合（任务原始数据）

根据标注类型不同，结构有所差异：

**SFT 模式**：
```json
{
  "_id": ObjectId,
  "project_id": 1,
  "conversation": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "什么是机器学习？"}
  ],
  "annotation_type": "sft",
  "ai_pre_annotation": {
    "response": "机器学习是人工智能的一个分支...",
    "model": "gpt-4",
    "reason": "基于上下文自动生成"
  },
  "metadata": {}
}
```

**Rating 模式**：
```json
{
  "_id": ObjectId,
  "project_id": 1,
  "conversation": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "什么是机器学习？"},
    {"role": "assistant", "content": "机器学习是..."}
  ],
  "annotation_type": "rating",
  "ai_pre_annotation": {
    "score": 4,
    "reason": "回答准确但缺乏深度"
  },
  "metadata": {}
}
```

**Comparison 模式**：
```json
{
  "_id": ObjectId,
  "project_id": 1,
  "conversation": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "什么是机器学习？"}
  ],
  "responses": [
    {"id": "a", "content": "机器学习是AI的一个子领域...", "model": "model_a"},
    {"id": "b", "content": "ML是一种让计算机从数据中学习...", "model": "model_b"}
  ],
  "annotation_type": "comparison",
  "ai_pre_annotation": {
    "preference": 2,
    "reason": "回答A更全面"
  },
  "metadata": {}
}
```

> **视图隔离**：`ai_pre_annotation` 字段仅在项目配置 `show_ai_suggestions = true` 时返回给标注员。`is_golden` 和 `golden_doc_id` **永远不**在标注员视图中暴露。

#### annotation_result 集合（标注结果）

> 每次提交/修订都产生独立文档，通过 `attempt_id` 和 `revision` 关联，历史结果不删除。

**SFT 结果**：
```json
{
  "_id": ObjectId,
  "task_id": 107,
  "attempt_id": 201,
  "annotator_id": 1,
  "revision": 1,
  "annotation_type": "sft",
  "response": "机器学习是人工智能的一个分支...",
  "accepted_ai_suggestion": false,
  "time_spent_seconds": 120,
  "submitted_at": "2026-04-02T11:15:00Z"
}
```

**Rating 结果**：
```json
{
  "_id": ObjectId,
  "task_id": 105,
  "attempt_id": 199,
  "annotator_id": 1,
  "revision": 1,
  "annotation_type": "rating",
  "score": 4,
  "dimensions": {
    "accuracy": 5,
    "fluency": 4,
    "helpfulness": 3
  },
  "time_spent_seconds": 30,
  "submitted_at": "2026-04-02T11:15:00Z"
}
```

**Comparison 结果**：
```json
{
  "_id": ObjectId,
  "task_id": 106,
  "attempt_id": 200,
  "annotator_id": 1,
  "revision": 1,
  "annotation_type": "comparison",
  "preference_score": 2,
  "ranking": ["a", "b"],
  "dimensions": {
    "accuracy": {"a": 5, "b": 3},
    "fluency": {"a": 4, "b": 4}
  },
  "time_spent_seconds": 45,
  "submitted_at": "2026-04-02T11:15:00Z"
}
```

#### golden_standard 集合（金标准）

```json
{
  "_id": ObjectId,
  "task_id": 105,
  "project_id": 1,
  "annotation_type": "rating",
  "golden_annotation": {
    "score": 5,
    "dimensions": {"accuracy": 5, "fluency": 5, "helpfulness": 5}
  },
  "created_by": 1,
  "created_at": "2026-04-01T08:00:00Z"
}
```

---

## 五、核心功能模块

### 5.1 用户系统

#### 5.1.1 注册与登录
- **公开注册**：不接受 `role` 参数，所有注册用户默认为 `annotator`
- **管理员创建用户**：admin 可通过专用接口创建任意角色的用户
- 用户名 + 密码登录，返回 JWT（access_token + refresh_token）
- 令牌刷新（无感续签）
- **登出**：同时吊销 access_token 和 refresh_token（双令牌黑名单）

#### 5.1.2 个人账号管理
- 查看/修改个人信息（邮箱、用户名）
- 修改密码
- 查看个人标注统计与收益

#### 5.1.3 管理员账号管理
- 创建用户（指定任意角色）
- 用户列表（分页、筛选、搜索，按组织隔离）
- 查看/修改用户角色
- 启用/停用用户账号
- 调整用户积分
- 删除用户（软删除/硬删除）
- 查看用户标注统计

### 5.2 项目管理

#### 5.2.1 项目生命周期

```
blank → in_progress → completed → archived
```

| 状态 | 说明 | 触发条件 |
|------|------|----------|
| blank | 初始状态，项目创建后 | 创建项目 |
| in_progress | 数据已导入，可进行标注 | 首次导入数据 |
| completed | 所有任务已完成 | 全部任务 finalized |
| archived | 已归档，只读 | 管理员手动归档 |

#### 5.2.2 项目配置
- `required_annotations_per_task`：每个任务需要的标注人数（默认 1，设为 2+ 启用交叉标注）
- `show_ai_suggestions`：是否向标注员展示 AI 预标注建议（盲标模式设为 false）

#### 5.2.3 项目操作
- **创建项目**（employer / admin）：设置名称、甲方、模态、标注类型、交叉标注人数、AI 建议开关
- **导入数据**（employer / admin）：批量导入 JSON 任务数据至 MongoDB，自动创建任务
- **语义去重**（employer / admin）：通过 Milvus 向量库对已导入任务做语义去重
- **查看项目列表/详情**（按组织隔离）
- **更新项目信息**
- **删除/归档项目**（admin）
- **查看项目进度与统计**

### 5.3 任务管理与分发

#### 5.3.1 任务状态机（Task 级别）

```
pending → in_progress → annotated ──→ finalized
                                   └→ under_review → finalized
                                                   → in_progress（退回重标）
```

#### 5.3.2 标注尝试状态机（AnnotationAttempt 级别）

```
claimed → submitted → approved
                    → rejected → 新建 attempt (revision+1)
```

#### 5.3.3 任务分发模式
- **抢单模式**：标注员进入"任务广场"，浏览可认领任务列表，主动选择认领
- **任务广场使用游标分页**（cursor-based pagination），避免高并发场景下 offset 分页性能退化

#### 5.3.4 租约机制（Lease）

> 解决"认领后不可退出"的后端保障问题，防止断网、浏览器崩溃导致任务卡死。

- **认领时**：服务端设置 `lease_expires_at = now + TTL`（默认 2 小时）
- **前端续约**：前端每 5 分钟调用 heartbeat 接口延长租约
- **超时回收**：Celery Beat 定期扫描 `lease_expires_at < now` 的 attempt，自动释放回任务池
- **草稿保留**：超时释放时保留 Redis 中的草稿数据，下次认领时恢复
- Redis 分布式锁防止并发重复认领

#### 5.3.5 草稿存储策略
- 草稿存储在 **Redis** 中，键格式：`draft:{task_id}:{user_id}`
- TTL 与租约时间一致，租约续约时同步刷新草稿 TTL
- 认领任务时若存在已有草稿，前端自动恢复状态
- 主动释放或超时释放时，草稿保留（不清除），供后续认领者参考或同一标注员重新认领时恢复

#### 5.3.6 任务操作
- **任务广场**：展示可认领任务列表（游标分页）
- **我的任务**：标注员查看自己的标注尝试
- **认领任务**：创建 AnnotationAttempt，设置租约
- **心跳续约**：延长租约时间
- **提交标注**
- **草稿自动保存**：标注过程中实时保存至 Redis
- **释放任务**：管理员强制释放或超时自动释放
- **审核任务**（auditor / admin）
- **终审确认**（auditor / admin / annotator）
- **退回重标**（auditor / admin / annotator）：创建新 revision，保留历史结果
- **查看标注历史**：获取某任务的全部 AnnotationAttempt 及其结果（用于交叉标注对比）

### 5.4 标注工作台

#### 5.4.1 工作台布局
- **左侧**：样本导航（任务列表，当前进度）
- **中间**：标注区（根据标注类型渲染不同界面）
- **右侧**：属性面板（AI 辅助建议 — 仅 `show_ai_suggestions = true` 时显示；标注指南）
- **底部**：状态栏（已完成/未完成样本量、平均效率、预计完成时间、租约剩余时间）

#### 5.4.2 标注类型

**文本评分（Rating）**
- 展示完整对话（System → User → Assistant）
- 标注员对回答质量打分 1~5
- 支持多维度打分（准确性、流畅性、有用性等）
- 快捷键：`1`~`5` 打分

**文本对比（Comparison）**
- 左右双栏展示两个模型的回答
- 标注员评价偏好：1 = 左侧远好于右侧，5 = 右侧远好于左侧
- 支持多维度对比评分
- 快捷键：`1`~`5` 评分

**SFT 文本输入**
- 展示对话上下文（System + User）
- 标注员撰写或编辑 Assistant 回复
- 支持多轮对话场景
- 支持 Markdown 渲染预览切换
- Enter 打开输入框或自动聚焦
- 支持一键接受 AI 预标注建议

**图像/音频/视频**
- 保留空白框架，后续开发
- 预留接口位置

#### 5.4.3 AI 辅助标注与视图隔离
- **项目级配置**：`show_ai_suggestions` 控制标注员是否可见 AI 建议
  - `true`（默认）：标注员可看到 AI 推荐分数/回答及理由
  - `false`（盲标模式）：AI 建议字段不返回给标注员
- **金标准隔离**：`is_golden` 字段在标注员视图中**永远隐藏**，标注员无法区分普通任务和质检任务
- **审核视图**：auditor/admin 可看到完整信息（含 is_golden、AI 建议、所有标注历史）

#### 5.4.4 快捷键汇总

| 快捷键 | 功能 |
|--------|------|
| `1`~`5` | 打分（Rating/Comparison 模式） |
| `W` / `↑` | 切换到上一个样本 |
| `S` / `↓` | 切换到下一个样本 |
| `Space` | 提交当前标注 |
| `Esc` | 返回上一级 |
| `Enter` | 打开输入框（SFT 模式） |
| `←` / `→` | 在 AI 建议基础上编辑（SFT 模式） |
| `Tab` | 一键接受 AI 建议 |

### 5.5 质量管理

#### 5.5.1 按标注类型区分质量指标

不同标注类型使用不同的统计学指标，而非统一使用 Human F1：

| 标注类型 | 一致性指标 | 说明 |
|----------|-----------|------|
| Rating | **Weighted Kappa** (Cohen's) | 有序分类变量的标注员间一致性，考虑等级距离 |
| Comparison | **Pairwise Agreement + Kendall's Tau** | 偏好排序的一致性和秩相关系数 |
| SFT | **Rubric 评分 + 专家抽检复审** | 开放式生成无法自动计算一致性，采用评分量表 + 人工抽检 |

#### 5.5.2 交叉标注

- 项目配置 `required_annotations_per_task >= 2` 时启用交叉标注
- 同一个 Task 由多个标注员独立标注（多条 AnnotationAttempt）
- 标注完成后自动计算一致性指标
- 一致性低于阈值的任务自动进入 `under_review` 状态

#### 5.5.3 金标准（Golden Dataset）

- admin / annotator 可创建金标准数据
- 金标准任务混入日常任务池，标注员无法识别
- 标注结果与金标准对比，不匹配则触发 `under_review`
- 金标准匹配准确率用于评估标注员质量

#### 5.5.4 仲裁（Arbitration）

- 当标注结果产生分歧时（一致性低/金标准不匹配），由 auditor 或 annotator 介入仲裁
- **仲裁认领机制**：仲裁任务需先认领再裁决，防止并发冲突（类似任务抢单，使用 Redis 锁）
- 仲裁结果：
  - `approved`：通过 → 任务 finalized
  - `rejected`：退回 → 创建新 AnnotationAttempt（revision+1），原结果保留
  - `revised`：仲裁人修正后通过 → 任务 finalized，修正结果替代原结果
- 仲裁决定提交时校验任务状态 + 数据库行锁，防止并发冲突

### 5.6 统计看板

#### 5.6.1 标注员看板
- **标注工作台**：Icon 形式选择标注任务类型
- **收益监控**：累计收益、周期收益、每日产出趋势
- **账号管理**：个人信息维护

#### 5.6.2 管理员/雇主看板
- **标注进度**：各项目完成率、各标注员产出量、任务积压情况
- **成本监控**：标注员工资成本、Token 消耗量（来自 TokenUsageLog）、项目成本分布
- **数据分布**：标注结果分布（评分分布、偏好分布等）
- **质量监控**：一致性指标趋势、金标准准确率趋势、仲裁统计

数据可视化形式：饼状图、箱形图、折线图、热力图等。

### 5.7 数据导出与版本控制

- 支持为数据集打版本号（v1.0, v2.0...）
- 导出为异步任务（Celery），通过 `DatasetVersion.status` 追踪进度
- 导出格式：
  - **JSONL**：适用于 LLM 训练（Llama 格式）
  - **COCO**：适用于视觉模型训练
- 导出内容筛选：按项目、状态、日期范围筛选（筛选条件快照存入 `filters_snapshot`）
- 导出文件存储在对象存储（MinIO/S3）中
- 导出失败时记录 `error_message`

### 5.8 语义去重

- 通过 Milvus 向量库对已导入任务内容做语义相似度搜索
- 返回重复/相似任务列表，供 employer/admin 确认后删除或合并
- 可配置相似度阈值

### 5.9 实时通知

- 通过 **WebSocket** 端点推送任务状态变更通知
- 通知事件类型：
  - `task_rejected`：任务被退回
  - `task_finalized`：任务终审通过
  - `points_earned`：积分到账
  - `lease_expiring`：租约即将到期（提前 10 分钟预警）
  - `new_arbitration`：新的待仲裁任务

---

## 六、数据流转总览

```
1. 甲方创建项目 → PostgreSQL(Project)
2. 甲方导入任务数据 → MongoDB(task_content) + PostgreSQL(Task)
   （可选）语义去重 → Milvus 向量检索 → 确认删除重复
3. 标注员抢单认领 → PostgreSQL(AnnotationAttempt.status = claimed, lease_expires_at 设置)
4. 前端定时心跳 → 续约 lease_expires_at
5. 标注员提交结果 → MongoDB(annotation_result) → PostgreSQL(AnnotationAttempt.result_doc_id)
   ⚠️ 双写一致性：先写 MongoDB，成功后更新 PostgreSQL；PG 失败则补偿删除 MongoDB 记录
6. 自动质量检测 → PostgreSQL(QualityMetric)
   - 通过 → Task.status = finalized, Attempt.status = approved
   - 未通过 → Task.status = under_review
7. 仲裁审核 → 认领仲裁 → 提交决定 → QualityMetric 更新
   - approved/revised → Task.status = finalized
   - rejected → 新建 AnnotationAttempt(revision+1), Task.status = in_progress
8. 项目完成 → 数据导出（异步 Celery）→ MinIO/S3
```

---

## 七、非功能性需求

### 7.1 性能
- 任务广场抢单：Redis 分布式锁防止重复认领，游标分页避免高并发下 offset 性能退化
- 大数据导入：Celery 异步处理，避免阻塞 API
- 前端标注界面：高性能渲染，大图懒加载
- 租约扫描：Celery Beat 每分钟扫描超时租约

### 7.2 数据一致性
- **PostgreSQL + MongoDB 双写策略**：
  1. 先写 MongoDB（获得 document_id）
  2. 再更新 PostgreSQL（写入 document_id）
  3. 若 PostgreSQL 写入失败，补偿删除 MongoDB 文档
  4. 关键操作通过 Celery 异步任务统一处理，确保最终一致性
- 所有状态变更使用数据库事务 + 行级锁

### 7.3 安全
- JWT 认证（HS256，access_token 24h，refresh_token 7d）
- 令牌轮换策略，登出同时吊销 access_token 和 refresh_token
- 密码 bcrypt 哈希存储
- RBAC 权限控制，每个接口校验角色 + 组织归属
- 公开注册仅允许 annotator，高权限角色由 admin 创建
- 组织级数据隔离
- AI forward 接口限制访问权限（admin/employer），按项目配额管控
- 支持内网物理隔离部署

### 7.4 限流策略

| 接口 | 限制 | 说明 |
|------|------|------|
| POST /login | 5 次/分钟/IP | 防暴力破解 |
| POST /register | 3 次/分钟/IP | 防批量注册 |
| POST /refresh | 10 次/分钟/用户 | 防令牌滥用 |
| POST /ai/forward | 项目级 token 配额 | 防成本失控 |
| 其他接口 | 60 次/分钟/用户 | 通用限流 |

### 7.5 可扩展性
- 模态扩展：图像/音频/视频标注预留接口框架
- 标注类型扩展：支持新增自定义标注类型
- AI 辅助扩展：支持接入不同 LLM 模型，模型白名单管控

### 7.6 国际化
- 前端支持中文/英文切换
- 本地化资源文件存放于 `locales/` 目录

### 7.7 测试策略

| 层级 | 范围 | 工具建议 |
|------|------|----------|
| 单元测试 | 业务逻辑（积分计算、状态机转换、权限校验） | pytest |
| 集成测试 | PostgreSQL + MongoDB 双写流程（使用真实数据库，不 mock） | pytest + testcontainers |
| 并发测试 | 任务广场高并发抢单、仲裁并发提交 | locust |
| E2E 测试 | 完整标注流程（认领→标注→提交→质检→终审） | Playwright / Cypress |

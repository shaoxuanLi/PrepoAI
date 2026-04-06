# PreproAI 数据标注平台 — API 文档


请注意！！！
这是人类开发者核对好的api文档，请ai agent不要修改。
如果发现了bug请在对话界面中告诉开发者


> 版本：v2.0 | 最后更新：2026-04-06

---

## 目录

- [一、通用约定](#一通用约定)
- [二、用户系统 API](#二用户系统-api)
- [三、项目管理 API](#三项目管理-api)
- [四、任务管理 API](#四任务管理-api)
- [五、标注 API](#五标注-api)
- [六、质量管理 API](#六质量管理-api)
- [七、统计看板 API](#七统计看板-api)
- [八、数据导出 API](#八数据导出-api)
- [九、文件管理 API](#九文件管理-api)
- [十、AI 辅助 API](#十ai-辅助-api)
- [十一、实时通知 API](#十一实时通知-api)
- [十二、语义去重 API](#十二语义去重-api)
- [附录](#附录)

---

## 一、通用约定

### 1.1 基础信息

| 项目 | 说明 |
|------|------|
| Base URL | `/api/v1` |
| 协议 | HTTPS |
| 数据格式 | JSON（Content-Type: application/json） |
| 认证方式 | JWT Bearer Token（HS256） |
| 字符编码 | UTF-8 |
| 组织隔离 | 所有数据查询自动按当前用户的 `organization_id` 过滤 |

### 1.2 认证

登录成功后，将返回的 `access_token` 添加到后续请求的请求头：

```
Authorization: Bearer <access_token>
```

- Access Token 有效期：24 小时
- Refresh Token 有效期：7 天
- 登出时同时吊销 access_token 和 refresh_token

### 1.3 组织隔离规则

所有接口自动根据当前用户的 `organization_id` 进行数据隔离：

| 角色 | 可见范围 |
|------|----------|
| admin | 本组织所有数据 |
| employer | 本组织 + 自有项目数据 |
| annotator | 本组织任务广场 + 自有标注尝试 |
| auditor | 本组织需审核的任务 |

### 1.4 通用错误响应格式

```json
{
  "detail": "错误描述信息"
}
```

422 校验错误（FastAPI 自动返回）：

```json
{
  "detail": [
    {
      "loc": ["body", "email"],
      "msg": "value is not a valid email address",
      "type": "value_error"
    }
  ]
}
```

### 1.5 分页

**Offset 分页**（大多数列表接口）：

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "total_pages": 0
}
```

**Cursor 分页**（任务广场等高并发接口）：

```json
{
  "items": [],
  "next_cursor": "eyJpZCI6MTA1fQ==",
  "has_more": true
}
```

### 1.6 状态码速查

| HTTP | 含义 |
|------|------|
| 200 | 请求成功 |
| 201 | 资源创建成功 |
| 202 | 异步任务已接受 |
| 400 | 业务逻辑错误 |
| 401 | 未认证或认证失败 |
| 403 | 权限不足 |
| 404 | 资源不存在 |
| 409 | 并发冲突 |
| 422 | 请求参数校验失败 |
| 429 | 请求过于频繁 |
| 500 | 服务器内部错误 |

### 1.7 枚举定义

**用户角色（Role）**：

| 值 | 说明 |
|----|------|
| `admin` | 管理员 |
| `employer` | 雇主/甲方 |
| `annotator` | 标注员（含仲裁、金标准权限） |
| `auditor` | 审核员 |

**项目状态（ProjectStatus）**：

| 值 | 说明 |
|----|------|
| `blank` | 初始状态 |
| `in_progress` | 进行中 |
| `completed` | 已完成 |
| `archived` | 已归档 |

**任务状态（TaskStatus）**：

| 值 | 说明 |
|----|------|
| `pending` | 待认领 |
| `in_progress` | 标注中（至少一个活跃 attempt） |
| `annotated` | 已收集足够标注 |
| `under_review` | 审核中 |
| `finalized` | 终审完成 |

**标注尝试状态（AttemptStatus）**：

| 值 | 说明 |
|----|------|
| `claimed` | 已认领，标注中 |
| `submitted` | 已提交 |
| `approved` | 审核通过 |
| `rejected` | 退回重标 |

**数据模态（Modality）**：

| 值 | 说明 |
|----|------|
| `text` | 文本 |
| `image` | 图像（预留） |
| `audio` | 音频（预留） |
| `video` | 视频（预留） |

**标注类型（AnnotationType）**：

| 值 | 说明 |
|----|------|
| `rating` | 评分（1-5 分） |
| `comparison` | 对比（双回答偏好评价） |
| `sft` | SFT 文本撰写/编辑 |

### 1.8 限流策略

| 接口 | 限制 | 说明 |
|------|------|------|
| `POST /auth/login` | 5 次/分钟/IP | 防暴力破解 |
| `POST /auth/register` | 3 次/分钟/IP | 防批量注册 |
| `POST /auth/refresh` | 10 次/分钟/用户 | 防令牌滥用 |
| `POST /ai/forward` | 项目级 token 配额 | 防成本失控 |
| 其他接口 | 60 次/分钟/用户 | 通用限流 |

---

## 二、用户系统 API

基础路径：`/api/v1/auth`

### 2.1 POST /api/v1/auth/register

- **功能**：公开注册新用户（固定为 annotator 角色）
- **权限**：公开（无需认证）

**请求体**

```json
{
  "username": "john_doe",
  "email": "john@example.com",
  "password": "SecurePass123",
  "organization_id": 1
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 用户名，3~64 字符，全局唯一 |
| email | string | 是 | 合法邮箱格式，全局唯一 |
| password | string | 是 | 明文密码，6~128 字符，存储时 bcrypt 哈希 |
| organization_id | integer | 是 | 所属组织 ID |

> **安全说明**：此接口不接受 `role` 参数，所有公开注册用户一律为 `annotator`。其他角色需由 admin 通过 [2.16 创建用户](#216-post-apiv1authusers) 接口创建。

**成功响应（201）**

```json
{
  "id": 1,
  "organization_id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 0,
  "is_active": true,
  "created_at": "2026-04-02T08:30:00Z"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| id | integer | 用户唯一 ID |
| organization_id | integer | 所属组织 ID |
| username | string | 用户名 |
| email | string | 邮箱 |
| role | string | 固定为 `annotator` |
| points | integer | 积分，默认 0 |
| is_active | boolean | 账号是否激活 |
| created_at | string | 注册时间，ISO 8601 |

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "User already exists"}` — 用户名或邮箱已注册 |
| 404 | `{"detail": "Organization not found"}` — 组织不存在 |
| 422 | 请求体字段校验失败 |

---

### 2.2 POST /api/v1/auth/login

- **功能**：用户登录，获取 JWT 令牌
- **权限**：公开

**请求体**

```json
{
  "username": "john_doe",
  "password": "SecurePass123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

**成功响应（200）**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| access_token | string | JWT 访问令牌（24h），Payload 含 `sub`、`role`、`org_id` |
| refresh_token | string | JWT 刷新令牌（7d） |
| token_type | string | 固定 `bearer` |
| expires_in | integer | 有效期（秒） |

**错误**

| HTTP | 说明 |
|------|------|
| 401 | `{"detail": "Invalid credentials"}` |
| 403 | `{"detail": "Account is disabled"}` |

---

### 2.3 POST /api/v1/auth/refresh

- **功能**：刷新令牌（无感续签）
- **权限**：需要有效的 refresh_token

**请求体**

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```

**成功响应（200）**

返回新的 access_token 和 refresh_token（令牌轮换，旧 refresh_token 失效）。

**错误**

| HTTP | 说明 |
|------|------|
| 401 | `{"detail": "Invalid or expired refresh token"}` |
| 403 | `{"detail": "Account is disabled"}` |

---

### 2.4 POST /api/v1/auth/logout

- **功能**：登出，同时吊销 access_token 和 refresh_token
- **权限**：需要有效的 access_token
- **请求头**：`Authorization: Bearer <access_token>`

**请求体**

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh_token | string | 是 | 一并吊销的刷新令牌 |

> **安全说明**：access_token 和 refresh_token 同时加入服务端黑名单，防止 refresh_token 被用于重新换取 access_token。

**成功响应（200）**

```json
{
  "message": "Successfully logged out"
}
```

**错误**

| HTTP | 说明 |
|------|------|
| 401 | access_token 缺失、格式错误或已过期 |

---

### 2.5 GET /api/v1/auth/me

- **功能**：获取当前用户信息
- **权限**：需要有效的 access_token

**成功响应（200）**

```json
{
  "id": 1,
  "organization_id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 20,
  "is_active": true,
  "created_at": "2026-04-01T10:00:00Z"
}
```

---

### 2.6 PATCH /api/v1/auth/me

- **功能**：更新当前用户个人信息
- **权限**：需要有效的 access_token

**请求体**（所有字段可选，至少传一个）

```json
{
  "email": "new_email@example.com"
}
```

**成功响应（200）**：返回更新后的用户对象。

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "Email already in use"}` |
| 422 | 字段校验失败 |

---

### 2.7 POST /api/v1/auth/me/change-password

- **功能**：修改密码（需验证旧密码）
- **权限**：需要有效的 access_token

**请求体**

```json
{
  "old_password": "OldPass123",
  "new_password": "NewSecurePass456"
}
```

**成功响应（200）**

```json
{
  "message": "Password changed successfully"
}
```

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "Old password is incorrect"}` |
| 400 | `{"detail": "New password must differ from old"}` |

---

### 2.8 GET /api/v1/auth/me/stats

- **功能**：获取当前用户标注统计与收益
- **权限**：需要有效的 access_token

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| start_date | string | 否 | - | 起始日期 ISO 8601 |
| end_date | string | 否 | - | 截止日期 ISO 8601 |

**成功响应（200）**

```json
{
  "user_id": 1,
  "username": "john_doe",
  "role": "annotator",
  "total_tasks_completed": 150,
  "total_tasks_in_progress": 3,
  "avg_completion_time_seconds": 180.5,
  "quality_scores": {
    "weighted_kappa_avg": 0.85,
    "pairwise_agreement_avg": 0.90,
    "golden_match_accuracy": 0.88,
    "arbitration_pass_rate": 0.95
  },
  "points_total": 120,
  "points_earned_period": 45,
  "earnings": {
    "total_earnings": 2400.00,
    "period_earnings": 450.00,
    "currency": "CNY"
  },
  "daily_output": [
    {"date": "2026-03-30", "count": 12},
    {"date": "2026-03-31", "count": 18}
  ]
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| quality_scores.weighted_kappa_avg | float | Rating 任务的加权 Kappa 均值 |
| quality_scores.pairwise_agreement_avg | float | Comparison 任务的两两一致率均值 |
| quality_scores.golden_match_accuracy | float | 金标准匹配准确率 |
| quality_scores.arbitration_pass_rate | float | 仲裁通过率 |

---

### 2.9 GET /api/v1/auth/users

- **功能**：获取用户列表（分页、筛选、搜索）
- **权限**：仅限 `admin`（按组织隔离）

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | integer | 否 | 1 | 页码 |
| page_size | integer | 否 | 20 | 每页条数，最大 100 |
| role | string | 否 | - | 按角色筛选 |
| is_active | boolean | 否 | - | 按激活状态筛选 |
| search | string | 否 | - | 模糊搜索用户名或邮箱 |
| sort_by | string | 否 | id | 排序字段：id / username / points / created_at |
| order | string | 否 | asc | 排序方向：asc / desc |

**成功响应（200）**：标准分页响应，items 为用户对象数组。

**错误**

| HTTP | 说明 |
|------|------|
| 403 | `{"detail": "Insufficient permissions"}` |

---

### 2.10 GET /api/v1/auth/users/{user_id}

- **功能**：获取指定用户详情
- **权限**：仅限 `admin`（同组织）

**错误**

| HTTP | 说明 |
|------|------|
| 403 | `{"detail": "Insufficient permissions"}` |
| 404 | `{"detail": "User not found"}` |

---

### 2.11 PATCH /api/v1/auth/users/{user_id}/role

- **功能**：修改用户角色
- **权限**：仅限 `admin`

**请求体**

```json
{
  "role": "auditor"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| role | string | 是 | 新角色：admin / employer / annotator / auditor |

**业务规则**
- admin 不可修改自身角色
- 角色变更即时生效

---

### 2.12 PATCH /api/v1/auth/users/{user_id}/active

- **功能**：启用/停用用户
- **权限**：仅限 `admin`

**请求体**

```json
{
  "is_active": false
}
```

**业务规则**
- admin 不可停用自身
- 停用后 JWT 在下次请求时被拒绝
- 停用用户的活跃 AnnotationAttempt 自动释放（租约到期后回收）

---

### 2.13 PATCH /api/v1/auth/users/{user_id}/points

- **功能**：调整用户积分
- **权限**：仅限 `admin`

**请求体**

```json
{
  "delta": 50,
  "reason": "高质量标注奖励"
}
```

**业务规则**
- 积分不可为负
- 每次变更记录 PointsLog

---

### 2.14 DELETE /api/v1/auth/users/{user_id}

- **功能**：删除用户
- **权限**：仅限 `admin`

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| hard | boolean | 否 | false | true 物理删除，false 软删除 |

**业务规则**
- 默认软删除（`is_active = false`）
- 硬删除需确认无关联标注数据
- admin 不可删除自己

---

### 2.15 GET /api/v1/auth/users/{user_id}/stats

- **功能**：获取指定用户标注统计
- **权限**：仅限 `admin`

结构同 [2.8 GET /me/stats](#28-get-apiv1authmestats)，但不含 earnings 字段。

---

### 2.16 POST /api/v1/auth/users

- **功能**：管理员创建用户（可指定任意角色）
- **权限**：仅限 `admin`

**请求体**

```json
{
  "username": "jane_employer",
  "email": "jane@example.com",
  "password": "TempPass123",
  "role": "employer",
  "organization_id": 1
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 用户名 |
| email | string | 是 | 邮箱 |
| password | string | 是 | 初始密码 |
| role | string | 是 | 角色：admin / employer / annotator / auditor |
| organization_id | integer | 是 | 所属组织 ID |

**成功响应（201）**：返回完整用户对象。

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "User already exists"}` |
| 403 | `{"detail": "Insufficient permissions"}` |

---

## 三、项目管理 API

基础路径：`/api/v1/projects`

### 3.1 POST /api/v1/projects

- **功能**：创建标注项目
- **权限**：`employer` / `admin`（项目绑定到当前用户的组织）

**请求体**

```json
{
  "name": "医疗文本评分项目",
  "client_name": "某医院",
  "description": "对医疗问答进行质量评分",
  "modality": "text",
  "annotation_type": "rating",
  "required_annotations_per_task": 2,
  "show_ai_suggestions": true
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 是 | 项目名称 |
| client_name | string | 是 | 甲方名称 |
| description | string | 否 | 项目描述 |
| modality | string | 是 | 数据模态 |
| annotation_type | string | 是 | 标注类型 |
| required_annotations_per_task | integer | 否 | 交叉标注人数，默认 1（设 >=2 启用交叉标注） |
| show_ai_suggestions | boolean | 否 | 是否向标注员展示 AI 建议，默认 true |

**成功响应（201）**

```json
{
  "id": 1,
  "organization_id": 1,
  "name": "医疗文本评分项目",
  "client_name": "某医院",
  "description": "对医疗问答进行质量评分",
  "modality": "text",
  "annotation_type": "rating",
  "status": "blank",
  "progress": 0.0,
  "total_tasks": 0,
  "completed_tasks": 0,
  "required_annotations_per_task": 2,
  "show_ai_suggestions": true,
  "created_by": 1,
  "created_at": "2026-04-02T08:30:00Z",
  "updated_at": "2026-04-02T08:30:00Z"
}
```

---

### 3.2 GET /api/v1/projects

- **功能**：获取项目列表
- **权限**：需要有效的 access_token（按组织隔离，employer 仅见自有项目）

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | integer | 否 | 1 | 页码 |
| page_size | integer | 否 | 20 | 每页条数 |
| status | string | 否 | - | 按状态筛选 |
| modality | string | 否 | - | 按模态筛选 |
| annotation_type | string | 否 | - | 按标注类型筛选 |
| search | string | 否 | - | 模糊搜索名称/甲方 |

**成功响应（200）**：标准分页响应，items 为项目对象数组。

---

### 3.3 GET /api/v1/projects/{project_id}

- **功能**：获取项目详情
- **权限**：需要有效的 access_token（同组织）

---

### 3.4 PATCH /api/v1/projects/{project_id}

- **功能**：更新项目信息
- **权限**：`employer`（项目创建者）/ `admin`

**请求体**（所有字段可选）

```json
{
  "name": "更新后的名称",
  "description": "更新后的描述",
  "status": "archived",
  "show_ai_suggestions": false
}
```

**业务规则**
- 状态转换约束：blank → in_progress → completed → archived，不可回退
- 仅项目创建者或 admin 可修改

---

### 3.5 DELETE /api/v1/projects/{project_id}

- **功能**：删除项目
- **权限**：仅限 `admin`

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "Project has active tasks"}` |

---

### 3.6 POST /api/v1/projects/{project_id}/import

- **功能**：批量导入任务数据
- **权限**：`employer`（项目创建者）/ `admin`

**请求体**

根据项目 `annotation_type` 不同，`task_contents` 内元素结构不同：

**Rating 类型**：

```json
{
  "task_contents": [
    {
      "conversation": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "什么是机器学习？"},
        {"role": "assistant", "content": "机器学习是..."}
      ],
      "metadata": {"source": "dataset_v1"}
    }
  ]
}
```

**Comparison 类型**：

```json
{
  "task_contents": [
    {
      "conversation": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "什么是机器学习？"}
      ],
      "responses": [
        {"id": "a", "content": "回答A...", "model": "model_a"},
        {"id": "b", "content": "回答B...", "model": "model_b"}
      ],
      "metadata": {}
    }
  ]
}
```

**SFT 类型**：

```json
{
  "task_contents": [
    {
      "conversation": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "什么是机器学习？"}
      ],
      "metadata": {}
    }
  ]
}
```

**成功响应（200）**

```json
{
  "imported_count": 2,
  "project_status": "in_progress",
  "tasks": [
    {
      "id": 101,
      "project_id": 1,
      "content_doc_id": "507f1f77bcf86cd799439011",
      "status": "pending",
      "modality": "text",
      "annotation_type": "rating",
      "required_annotations": 2,
      "current_annotations": 0,
      "is_golden": false,
      "created_at": "2026-04-02T08:30:00Z"
    }
  ]
}
```

**业务规则**
- 任务内容存储在 MongoDB `task_content` 集合
- 首次导入时项目状态从 `blank` 变为 `in_progress`
- 新任务继承项目的 `modality`、`annotation_type`、`required_annotations_per_task`
- `is_golden` 默认 false，金标准通过 [6.1 创建金标准](#61-post-apiv1qualitygolden) 单独设置

---

### 3.7 GET /api/v1/projects/{project_id}/stats

- **功能**：获取项目统计数据
- **权限**：`employer`（项目创建者）/ `admin`

**成功响应（200）**

```json
{
  "project_id": 1,
  "project_name": "医疗文本评分项目",
  "status": "in_progress",
  "progress": 0.65,
  "total_tasks": 200,
  "task_breakdown": {
    "pending": 30,
    "in_progress": 10,
    "annotated": 20,
    "under_review": 10,
    "finalized": 130
  },
  "annotator_stats": [
    {
      "user_id": 1,
      "username": "john_doe",
      "attempts_completed": 50,
      "avg_time_seconds": 120.5,
      "quality_metric_avg": 0.91,
      "golden_accuracy": 0.88
    }
  ],
  "quality_summary": {
    "avg_consistency_metric": 0.89,
    "avg_golden_accuracy": 0.85,
    "arbitration_total": 15,
    "arbitration_approved": 12
  },
  "cost_summary": {
    "total_points_spent": 5000,
    "total_cost_cny": 10000.00,
    "total_ai_tokens": 150000
  },
  "daily_progress": [
    {"date": "2026-04-01", "finalized": 20, "submitted": 25}
  ]
}
```

---

## 四、任务管理 API

基础路径：`/api/v1/tasks`

### 4.1 GET /api/v1/tasks/square

- **功能**：任务广场（可认领的任务），使用游标分页
- **权限**：`annotator`（同组织）

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| cursor | string | 否 | - | 分页游标（首次请求不传） |
| limit | integer | 否 | 20 | 每页条数，最大 50 |
| modality | string | 否 | - | 按模态筛选 |
| annotation_type | string | 否 | - | 按标注类型筛选 |
| project_id | integer | 否 | - | 按项目筛选 |

> **游标分页**：高并发抢单场景下，offset 分页在大数据量下有性能退化。此接口使用基于 task.id 的游标分页。

**成功响应（200）**

```json
{
  "items": [
    {
      "id": 105,
      "project_id": 1,
      "project_name": "医疗文本评分项目",
      "status": "pending",
      "modality": "text",
      "annotation_type": "rating",
      "required_annotations": 2,
      "current_annotations": 0,
      "created_at": "2026-04-02T08:30:00Z"
    }
  ],
  "next_cursor": "eyJpZCI6MTA0fQ==",
  "has_more": true
}
```

> **视图隔离**：任务广场不返回 `is_golden`、`golden_doc_id`、`content_doc_id` 等敏感字段。标注员无法区分普通任务与金标准质检任务。

---

### 4.2 GET /api/v1/tasks/my

- **功能**：获取当前用户的标注尝试列表
- **权限**：需要有效的 access_token

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | integer | 否 | 1 | 页码 |
| page_size | integer | 否 | 20 | 每页条数 |
| status | string | 否 | - | 按 attempt 状态筛选 |
| project_id | integer | 否 | - | 按项目筛选 |

**成功响应（200）**

```json
{
  "items": [
    {
      "attempt_id": 201,
      "task_id": 105,
      "project_id": 1,
      "project_name": "医疗文本评分项目",
      "annotator_id": 1,
      "revision": 1,
      "status": "claimed",
      "modality": "text",
      "annotation_type": "rating",
      "result_doc_id": null,
      "lease_expires_at": "2026-04-02T12:30:00Z",
      "started_at": "2026-04-02T10:30:00Z",
      "submitted_at": null
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

---

### 4.3 GET /api/v1/tasks/{task_id}

- **功能**：获取任务元数据
- **权限**：需要有效的 access_token（同组织）

**成功响应（200）**

```json
{
  "id": 105,
  "project_id": 1,
  "project_name": "医疗文本评分项目",
  "content_doc_id": "507f1f77bcf86cd799439015",
  "status": "in_progress",
  "modality": "text",
  "annotation_type": "rating",
  "required_annotations": 2,
  "current_annotations": 1,
  "created_at": "2026-04-02T08:30:00Z"
}
```

> **视图隔离**：标注员视图**不返回** `is_golden`、`golden_doc_id`。仅 auditor/admin 视图包含这些字段。

---

### 4.4 GET /api/v1/tasks/{task_id}/content

- **功能**：获取任务内容（从 MongoDB 读取）
- **权限**：需要有效的 access_token（同组织）

**成功响应（200）**

**标注员视图**（`show_ai_suggestions = false` 或角色为 annotator 且项目配置关闭）：

```json
{
  "_id": "507f1f77bcf86cd799439011",
  "project_id": 1,
  "conversation": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "什么是机器学习？"},
    {"role": "assistant", "content": "机器学习是..."}
  ],
  "annotation_type": "rating",
  "metadata": {"source": "dataset_v1"}
}
```

**标注员视图**（`show_ai_suggestions = true`）：

```json
{
  "_id": "507f1f77bcf86cd799439011",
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
  "metadata": {"source": "dataset_v1"}
}
```

**审核视图**（auditor / admin）：

返回完整数据，包含 `ai_pre_annotation`（无论项目配置）以及 `is_golden` 信息。

> **视图隔离规则**：
> - `ai_pre_annotation`：仅在 `project.show_ai_suggestions = true` 时返回给 annotator
> - `is_golden` / `golden_doc_id`：**永远不**返回给 annotator

---

### 4.5 POST /api/v1/tasks/{task_id}/claim

- **功能**：认领任务（创建 AnnotationAttempt，设置租约）
- **权限**：`annotator`
- **并发控制**：Redis 分布式锁

**请求体**：无（从 JWT 获取用户信息）

**成功响应（200）**

```json
{
  "attempt_id": 201,
  "task_id": 105,
  "annotator_id": 1,
  "revision": 1,
  "status": "claimed",
  "lease_expires_at": "2026-04-02T12:30:00Z",
  "started_at": "2026-04-02T10:30:00Z",
  "draft": null
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| attempt_id | integer | 标注尝试 ID |
| lease_expires_at | string | 租约到期时间（默认 started_at + 2h） |
| draft | object\|null | 若存在之前的草稿数据，自动恢复 |

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "No available annotation slots"}` — 所有标注位已满 |
| 400 | `{"detail": "You already have an active attempt for this task"}` |
| 409 | `{"detail": "Concurrent claim conflict"}` — 并发抢单冲突，请重试 |
| 404 | `{"detail": "Task not found"}` |

**业务规则**
- 仅当 `current_annotations < required_annotations` 且用户无活跃 attempt 时可认领
- 创建 AnnotationAttempt，状态为 `claimed`
- 设置 `lease_expires_at = now + 2h`
- 若 Redis 中存在该用户之前的草稿（`draft:{task_id}:{user_id}`），在 `draft` 字段中返回
- Task 状态变为 `in_progress`（如果之前是 `pending`）

---

### 4.6 POST /api/v1/tasks/{task_id}/heartbeat

- **功能**：续约租约（前端每 5 分钟调用一次）
- **权限**：当前任务认领人

**请求体**：无

**成功响应（200）**

```json
{
  "attempt_id": 201,
  "lease_expires_at": "2026-04-02T12:35:00Z"
}
```

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "No active attempt for this task"}` |
| 400 | `{"detail": "Lease already expired"}` — 租约已过期，attempt 已被回收 |
| 404 | `{"detail": "Task not found"}` |

**业务规则**
- 每次续约延长 `lease_expires_at += 30min`
- 同时刷新 Redis 中草稿的 TTL
- 若租约已过期，返回 400，前端应跳转回任务广场

---

### 4.7 POST /api/v1/tasks/{task_id}/submit

- **功能**：提交标注结果
- **权限**：当前任务认领人

**请求体**

根据标注类型不同，`annotation_payload` 结构不同：

**Rating**：

```json
{
  "annotation_payload": {
    "score": 4,
    "dimensions": {
      "accuracy": 5,
      "fluency": 4,
      "helpfulness": 3
    }
  }
}
```

**Comparison**：

```json
{
  "annotation_payload": {
    "preference_score": 2,
    "ranking": ["a", "b"],
    "dimensions": {
      "accuracy": {"a": 5, "b": 3},
      "fluency": {"a": 4, "b": 4}
    }
  }
}
```

**SFT**：

```json
{
  "annotation_payload": {
    "response": "机器学习是人工智能的一个分支...",
    "accepted_ai_suggestion": false
  }
}
```

**成功响应（200）**

```json
{
  "attempt_id": 201,
  "task_id": 105,
  "status": "submitted",
  "result_doc_id": "507f1f77bcf86cd799439020",
  "submitted_at": "2026-04-02T11:15:00Z",
  "task_status": "annotated"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| task_status | string | 提交后的 Task 状态（可能触发质量检测变为 `under_review`） |

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "No active attempt for this task"}` |
| 400 | `{"detail": "Lease expired, attempt reclaimed"}` |
| 422 | annotation_payload 校验失败 |

**业务规则**
- **双写一致性**：先写 MongoDB（annotation_result），成功后更新 PostgreSQL（result_doc_id、status）；PG 失败则补偿删除 MongoDB 文档
- Attempt 状态变为 `submitted`
- Task 的 `current_annotations += 1`
- 若 `current_annotations >= required_annotations`，Task 状态变为 `annotated`
- 提交后自动触发质量检测（金标准匹配、交叉一致性）
- 清除 Redis 中的草稿

---

### 4.8 POST /api/v1/tasks/{task_id}/save-draft

- **功能**：保存标注草稿
- **权限**：当前任务认领人

**请求体**

```json
{
  "draft_payload": {
    "score": 3
  }
}
```

**成功响应（200）**

```json
{
  "message": "Draft saved",
  "task_id": 105,
  "saved_at": "2026-04-02T10:45:00Z"
}
```

**业务规则**
- 草稿存储在 **Redis**，键格式 `draft:{task_id}:{user_id}`
- TTL 与租约时间同步
- 续约时自动刷新草稿 TTL

---

### 4.9 POST /api/v1/tasks/{task_id}/release

- **功能**：释放任务（管理员强制 / 系统超时自动）
- **权限**：`admin`

**请求体**

```json
{
  "reason": "标注员超时未完成",
  "attempt_id": 201
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| reason | string | 否 | 释放原因 |
| attempt_id | integer | 是 | 要释放的标注尝试 ID |

**成功响应（200）**

```json
{
  "attempt_id": 201,
  "task_id": 105,
  "attempt_status": "rejected",
  "task_status": "pending",
  "draft_preserved": true
}
```

**业务规则**
- Attempt 状态变为 `rejected`（保留记录）
- 若 Task 无其他活跃 attempt，Task 状态回退为 `pending`
- 草稿保留在 Redis 中（不清除）

---

### 4.10 POST /api/v1/tasks/{task_id}/review

- **功能**：将任务标记为审核中
- **权限**：`auditor` / `admin`

**请求体**：无

**业务规则**
- 仅 `annotated` 状态的任务可标记
- 系统自动质量检测触发时也会自动调用此逻辑

---

### 4.11 POST /api/v1/tasks/{task_id}/finalize

- **功能**：终审确认完成
- **权限**：`auditor` / `admin` / `annotator`（仲裁场景）

**请求体**：无

**成功响应（200）**

```json
{
  "task_id": 105,
  "status": "finalized"
}
```

**业务规则**
- `annotated` 或 `under_review` 状态的任务可终审
- 所有关联 submitted attempt 状态变为 `approved`
- 认领人获得积分奖励
- 项目 `completed_tasks` 计数更新

---

### 4.12 POST /api/v1/tasks/{task_id}/reject

- **功能**：退回任务要求重新标注
- **权限**：`auditor` / `admin` / `annotator`（仲裁场景）

**请求体**

```json
{
  "attempt_id": 201,
  "reason": "评分不准确，请重新评估"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| attempt_id | integer | 是 | 要退回的标注尝试 ID |
| reason | string | 是 | 退回原因 |

**成功响应（200）**

```json
{
  "rejected_attempt_id": 201,
  "new_attempt_id": 205,
  "new_revision": 2,
  "task_id": 105,
  "task_status": "in_progress"
}
```

**业务规则**
- 原 attempt 状态变为 `rejected`，**result_doc_id 保留不删除**
- 创建新的 AnnotationAttempt（`revision = 原revision + 1`），分配给同一标注员
- 新 attempt 状态为 `claimed`，自动设置租约
- Task 状态变为 `in_progress`
- 通过 WebSocket 通知标注员

---

### 4.13 GET /api/v1/tasks/{task_id}/attempts

- **功能**：获取任务的所有标注尝试（用于交叉标注对比和审核）
- **权限**：`auditor` / `admin` / `annotator`（仅自己的 attempt）

**成功响应（200）**

```json
{
  "task_id": 105,
  "required_annotations": 2,
  "attempts": [
    {
      "attempt_id": 201,
      "annotator_id": 1,
      "annotator_username": "john_doe",
      "revision": 1,
      "status": "submitted",
      "result_doc_id": "507f1f77bcf86cd799439020",
      "started_at": "2026-04-02T10:30:00Z",
      "submitted_at": "2026-04-02T11:15:00Z"
    },
    {
      "attempt_id": 202,
      "annotator_id": 2,
      "annotator_username": "jane_doe",
      "revision": 1,
      "status": "submitted",
      "result_doc_id": "507f1f77bcf86cd799439021",
      "started_at": "2026-04-02T10:45:00Z",
      "submitted_at": "2026-04-02T11:30:00Z"
    }
  ]
}
```

> **权限说明**：annotator 仅可见自己的 attempt 详情；auditor/admin 可见所有 attempt。

---

## 五、标注 API

基础路径：`/api/v1/annotations`

### 5.1 GET /api/v1/annotations/{attempt_id}

- **功能**：获取指定标注尝试的结果
- **权限**：attempt 所有者 / `auditor` / `admin`

**成功响应（200）**

返回 MongoDB 中的标注结果文档（结构因标注类型而异，参见 demand.md 4.2 节）。

---

### 5.2 GET /api/v1/annotations/task/{task_id}

- **功能**：获取某任务的所有标注结果（用于交叉标注对比）
- **权限**：`auditor` / `admin`

**成功响应（200）**

```json
{
  "task_id": 105,
  "annotation_type": "rating",
  "results": [
    {
      "attempt_id": 201,
      "annotator_id": 1,
      "revision": 1,
      "annotation": {
        "score": 4,
        "dimensions": {"accuracy": 5, "fluency": 4, "helpfulness": 3}
      },
      "submitted_at": "2026-04-02T11:15:00Z"
    },
    {
      "attempt_id": 202,
      "annotator_id": 2,
      "revision": 1,
      "annotation": {
        "score": 3,
        "dimensions": {"accuracy": 4, "fluency": 3, "helpfulness": 3}
      },
      "submitted_at": "2026-04-02T11:30:00Z"
    }
  ]
}
```

---

### 5.3 POST /api/v1/annotations/{attempt_id}/accept-ai

- **功能**：一键接受 AI 预标注建议
- **权限**：attempt 所有者

**请求体**：无

**成功响应（200）**

```json
{
  "message": "AI suggestion accepted",
  "attempt_id": 201,
  "annotation_payload": {
    "score": 4,
    "dimensions": {}
  }
}
```

返回的 `annotation_payload` 为 AI 建议转化后的标注格式，标注员可直接提交或修改后提交。

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "No AI pre-annotation available"}` |
| 400 | `{"detail": "AI suggestions disabled for this project"}` — 项目关闭了 AI 建议 |

---

## 六、质量管理 API

基础路径：`/api/v1/quality`

### 6.1 POST /api/v1/quality/golden

- **功能**：创建金标准数据
- **权限**：`admin` / `annotator`

**请求体**

```json
{
  "task_id": 105,
  "golden_annotation": {
    "score": 5,
    "dimensions": {"accuracy": 5, "fluency": 5, "helpfulness": 5}
  }
}
```

**成功响应（201）**

```json
{
  "message": "Golden standard created",
  "task_id": 105,
  "golden_doc_id": "507f1f77bcf86cd799439030"
}
```

**业务规则**
- 金标准存储在 MongoDB `golden_standard` 集合
- Task 的 `is_golden = true`，`golden_doc_id` 更新
- 金标准任务混入日常任务池，标注员**无法识别**

---

### 6.2 GET /api/v1/quality/golden

- **功能**：获取金标准列表
- **权限**：`admin` / `annotator`

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | integer | 否 | 1 | 页码 |
| page_size | integer | 否 | 20 | 每页条数 |
| project_id | integer | 否 | - | 按项目筛选 |

**成功响应（200）**：标准分页响应。

---

### 6.3 GET /api/v1/quality/consistency

- **功能**：获取标注一致性指标（按标注类型自动选择合适的统计方法）
- **权限**：`admin` / `auditor`

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| project_id | integer | 是 | - | 项目 ID |
| annotator_id | integer | 否 | - | 按标注员筛选 |
| start_date | string | 否 | - | 起始日期 |
| end_date | string | 否 | - | 截止日期 |

**成功响应（200）**

**Rating 类型项目**（使用 Weighted Kappa）：

```json
{
  "project_id": 1,
  "annotation_type": "rating",
  "metric_name": "weighted_kappa",
  "metric_description": "Cohen's Weighted Kappa — 有序分类变量一致性",
  "overall_value": 0.85,
  "annotator_pairs": [
    {
      "annotator_a": {"id": 1, "username": "john"},
      "annotator_b": {"id": 2, "username": "jane"},
      "weighted_kappa": 0.87,
      "sample_count": 50
    }
  ],
  "trend": [
    {"date": "2026-03-28", "value": 0.82},
    {"date": "2026-03-29", "value": 0.84}
  ]
}
```

**Comparison 类型项目**（使用 Pairwise Agreement + Kendall's Tau）：

```json
{
  "project_id": 2,
  "annotation_type": "comparison",
  "metric_name": "pairwise_agreement_and_kendall_tau",
  "metric_description": "偏好排序一致率 + Kendall 秩相关系数",
  "overall_pairwise_agreement": 0.90,
  "overall_kendall_tau": 0.78,
  "annotator_pairs": [
    {
      "annotator_a": {"id": 1, "username": "john"},
      "annotator_b": {"id": 2, "username": "jane"},
      "pairwise_agreement": 0.92,
      "kendall_tau": 0.80,
      "sample_count": 40
    }
  ],
  "trend": [
    {"date": "2026-03-28", "agreement": 0.88, "tau": 0.75}
  ]
}
```

**SFT 类型项目**（使用 Rubric 评分 + 抽检复审）：

```json
{
  "project_id": 3,
  "annotation_type": "sft",
  "metric_name": "rubric_score",
  "metric_description": "评分量表 + 专家抽检复审",
  "avg_rubric_score": 4.2,
  "spot_check_rate": 0.15,
  "spot_check_pass_rate": 0.92,
  "rubric_distribution": {"5": 30, "4": 45, "3": 15, "2": 8, "1": 2}
}
```

---

### 6.4 GET /api/v1/quality/arbitration/pending

- **功能**：获取待仲裁任务列表
- **权限**：`auditor` / `annotator` / `admin`

**成功响应（200）**

```json
{
  "items": [
    {
      "task_id": 110,
      "project_id": 1,
      "project_name": "医疗文本评分项目",
      "annotation_type": "rating",
      "assignee": {"id": 1, "username": "john_doe"},
      "status": "under_review",
      "trigger_reason": "golden_mismatch",
      "claimed_by_arbitrator": null,
      "submitted_at": "2026-04-02T11:15:00Z"
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| trigger_reason | string | 触发原因：`golden_mismatch` / `low_consistency` / `manual` |
| claimed_by_arbitrator | integer\|null | 已认领此仲裁的审核员 ID，null 表示未认领 |

---

### 6.5 POST /api/v1/quality/arbitration/claim

- **功能**：认领仲裁任务（防止多人同时仲裁同一任务）
- **权限**：`auditor` / `annotator` / `admin`
- **并发控制**：Redis 分布式锁

**请求体**

```json
{
  "task_id": 110
}
```

**成功响应（200）**

```json
{
  "message": "Arbitration claimed",
  "task_id": 110,
  "arbitrator_id": 3
}
```

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "Task is not under review"}` |
| 409 | `{"detail": "Arbitration already claimed by another user"}` |

---

### 6.6 POST /api/v1/quality/arbitration

- **功能**：提交仲裁决定
- **权限**：已认领该仲裁的 `auditor` / `annotator` / `admin`

**请求体**

```json
{
  "task_id": 110,
  "decision": "approved",
  "revised_annotation": null,
  "comment": "标注结果准确"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| task_id | integer | 是 | 任务 ID |
| decision | string | 是 | `approved` / `rejected` / `revised` |
| revised_annotation | object | 条件必填 | decision 为 `revised` 时必填 |
| comment | string | 否 | 仲裁说明 |

**成功响应（200）**

```json
{
  "message": "Arbitration submitted",
  "task_id": 110,
  "decision": "approved",
  "new_task_status": "finalized",
  "quality_metric_id": 25
}
```

**业务规则**
- 提交时校验 `claimed_by_arbitrator` 与当前用户一致 + 数据库行锁，防止并发
- `approved`：Task → `finalized`，相关 attempt → `approved`
- `rejected`：创建新 AnnotationAttempt（revision+1），Task → `in_progress`，**原结果保留**
- `revised`：替换标注结果为修正版，Task → `finalized`
- 记录 QualityMetric

---

### 6.7 GET /api/v1/quality/metrics

- **功能**：质量监控概览
- **权限**：`admin` / `auditor`

**成功响应（200）**

```json
{
  "summary": {
    "avg_golden_accuracy": 0.85,
    "total_arbitrations": 50,
    "arbitration_approved": 40,
    "arbitration_rejected": 5,
    "arbitration_revised": 5
  },
  "by_annotation_type": {
    "rating": {"metric": "weighted_kappa", "avg_value": 0.85},
    "comparison": {"metric": "pairwise_agreement", "avg_value": 0.90},
    "sft": {"metric": "rubric_score", "avg_value": 4.2}
  },
  "annotator_quality": [
    {
      "user_id": 1,
      "username": "john_doe",
      "golden_accuracy": 0.88,
      "consistency_avg": 0.92,
      "arbitration_pass_rate": 0.95,
      "tasks_reviewed": 20
    }
  ],
  "trend": [
    {"date": "2026-03-28", "golden_accuracy": 0.82, "consistency": 0.85}
  ]
}
```

---

## 七、统计看板 API

基础路径：`/api/v1/dashboard`

### 7.1 GET /api/v1/dashboard/overview

- **功能**：平台总览（管理员/雇主首页）
- **权限**：`admin` / `employer`（按组织隔离，employer 仅见自有项目数据）

**成功响应（200）**

```json
{
  "total_projects": 10,
  "active_projects": 5,
  "total_tasks": 5000,
  "finalized_tasks": 3500,
  "total_annotators": 20,
  "active_annotators": 15,
  "avg_quality_metric": 0.89,
  "total_cost_cny": 50000.00,
  "total_ai_tokens_used": 500000,
  "daily_summary": [
    {
      "date": "2026-04-01",
      "tasks_finalized": 120,
      "tasks_submitted": 150,
      "active_annotators": 12
    }
  ]
}
```

---

### 7.2 GET /api/v1/dashboard/annotators

- **功能**：标注员绩效排行
- **权限**：`admin`

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | integer | 否 | 1 | 页码 |
| page_size | integer | 否 | 20 | 每页条数 |
| sort_by | string | 否 | tasks_completed | 排序字段 |
| order | string | 否 | desc | 排序方向 |
| project_id | integer | 否 | - | 按项目筛选 |

**成功响应（200）**：标准分页响应，items 为标注员绩效对象数组。

---

### 7.3 GET /api/v1/dashboard/costs

- **功能**：成本监控
- **权限**：`admin` / `employer`（按组织/项目隔离）

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| project_id | integer | 否 | - | 按项目筛选 |
| start_date | string | 否 | - | 起始日期 |
| end_date | string | 否 | - | 截止日期 |
| group_by | string | 否 | day | 时间粒度：day / week / month |

**成功响应（200）**

```json
{
  "total_cost_cny": 50000.00,
  "period_cost_cny": 5000.00,
  "ai_token_cost": {
    "total_tokens": 500000,
    "estimated_cost_cny": 2500.00
  },
  "cost_by_project": [
    {
      "project_id": 1,
      "project_name": "医疗文本评分项目",
      "annotation_cost_cny": 10000.00,
      "ai_cost_cny": 500.00,
      "tasks_finalized": 200
    }
  ],
  "cost_trend": [
    {"date": "2026-03-28", "cost_cny": 1200.00}
  ]
}
```

---

### 7.4 GET /api/v1/dashboard/distribution

- **功能**：标注数据分布
- **权限**：`admin` / `employer`

**查询参数**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | integer | 是 | 项目 ID |

**成功响应（200）**

**Rating 类型**：

```json
{
  "project_id": 1,
  "annotation_type": "rating",
  "total_annotations": 500,
  "score_distribution": {"1": 20, "2": 50, "3": 150, "4": 200, "5": 80},
  "dimension_distributions": {
    "accuracy": {"1": 10, "2": 30, "3": 100, "4": 250, "5": 110}
  }
}
```

**Comparison 类型**：

```json
{
  "project_id": 2,
  "annotation_type": "comparison",
  "total_annotations": 300,
  "preference_distribution": {"1": 30, "2": 80, "3": 100, "4": 60, "5": 30},
  "model_win_rates": {"model_a": 0.55, "model_b": 0.45}
}
```

**SFT 类型**：

```json
{
  "project_id": 3,
  "annotation_type": "sft",
  "total_annotations": 200,
  "avg_response_length": 256,
  "ai_acceptance_rate": 0.35,
  "response_length_distribution": {"0-100": 20, "100-200": 60, "200-500": 80, "500+": 40}
}
```

---

### 7.5 GET /api/v1/dashboard/progress

- **功能**：标注进度详情
- **权限**：`admin` / `employer`

**成功响应（200）**

```json
{
  "projects": [
    {
      "project_id": 1,
      "project_name": "医疗文本评分项目",
      "status": "in_progress",
      "progress": 0.65,
      "total_tasks": 200,
      "pending": 30,
      "in_progress": 10,
      "annotated": 20,
      "under_review": 10,
      "finalized": 130,
      "estimated_completion": "2026-04-10T00:00:00Z"
    }
  ],
  "annotator_progress": [
    {
      "user_id": 1,
      "username": "john_doe",
      "tasks_today": 8,
      "tasks_week": 45,
      "avg_daily_output": 15,
      "active_attempt_count": 1
    }
  ]
}
```

---

## 八、数据导出 API

基础路径：`/api/v1/export`

### 8.1 POST /api/v1/export/projects/{project_id}/versions

- **功能**：创建数据集版本并异步导出
- **权限**：`employer`（项目创建者）/ `admin`

**请求体**

```json
{
  "version": "v1.0",
  "format": "jsonl",
  "filters": {
    "status": "finalized",
    "start_date": "2026-03-01",
    "end_date": "2026-04-01"
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| version | string | 是 | 版本号 |
| format | string | 是 | `jsonl` / `coco` |
| filters | object | 否 | 筛选条件 |

**成功响应（202 Accepted）**

```json
{
  "message": "Export task created",
  "version_id": 1,
  "version": "v1.0",
  "format": "jsonl",
  "status": "processing",
  "celery_task_id": "abc123-def456",
  "filters_snapshot": {"status": "finalized", "start_date": "2026-03-01", "end_date": "2026-04-01"},
  "estimated_records": 130
}
```

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "Version already exists"}` |

---

### 8.2 GET /api/v1/export/projects/{project_id}/versions

- **功能**：获取数据集版本列表
- **权限**：`employer`（项目创建者）/ `admin`

**成功响应（200）**

```json
{
  "items": [
    {
      "id": 1,
      "project_id": 1,
      "version": "v1.0",
      "format": "jsonl",
      "status": "completed",
      "total_records": 130,
      "file_path": "/exports/project_1/v1.0.jsonl",
      "download_url": "/api/v1/export/download/1",
      "filters_snapshot": {"status": "finalized"},
      "error_message": null,
      "created_by": 1,
      "created_at": "2026-04-02T12:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| status | string | `processing` / `completed` / `failed` |
| error_message | string\|null | 失败时的错误信息 |
| filters_snapshot | object | 导出时使用的筛选条件快照 |

---

### 8.3 GET /api/v1/export/download/{version_id}

- **功能**：下载导出文件
- **权限**：`employer`（项目创建者）/ `admin`

返回文件流（`Content-Type: application/octet-stream`）。

**错误**

| HTTP | 说明 |
|------|------|
| 400 | `{"detail": "Export not completed"}` |
| 400 | `{"detail": "Export failed"}` — 附带 error_message |

---

## 九、文件管理 API

基础路径：`/api/v1/files`

### 9.1 POST /api/v1/files/upload

- **功能**：上传文件至对象存储
- **权限**：`employer` / `admin`
- **Content-Type**：`multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| file | file | 是 | 上传的文件 |
| project_id | integer | 否 | 关联项目 ID |
| category | string | 否 | 分类：raw_data / image / audio / export |

**成功响应（201）**

```json
{
  "file_id": "abc123def456",
  "filename": "data_batch_01.jsonl",
  "file_size": 1048576,
  "content_type": "application/jsonl",
  "download_url": "/api/v1/files/abc123def456",
  "uploaded_at": "2026-04-02T08:30:00Z"
}
```

---

### 9.2 GET /api/v1/files/{file_id}

- **功能**：下载文件
- **权限**：需要有效的 access_token（同组织）

返回文件流。

---

## 十、AI 辅助 API

基础路径：`/api/v1/ai`

### 10.1 POST /api/v1/ai/pre-annotate

- **功能**：批量生成 AI 预标注建议
- **权限**：`admin` / `employer`（仅自有项目）

**请求体**

```json
{
  "task_ids": [101, 102, 103],
  "model": "gpt-4",
  "project_id": 1
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| task_ids | array[integer] | 是 | 任务 ID 数组 |
| model | string | 否 | AI 模型（须在白名单中），默认系统配置 |
| project_id | integer | 是 | 项目 ID（用于配额计算） |

**成功响应（202 Accepted）**

```json
{
  "message": "Pre-annotation task created",
  "task_count": 3,
  "status": "processing",
  "celery_task_id": "abc123-def456"
}
```

**业务规则**
- 异步任务（Celery），完成后写入 MongoDB `task_content.ai_pre_annotation`
- Token 用量记录到 TokenUsageLog
- 受项目级 token 配额限制

---

### 10.2 POST /api/v1/ai/forward

- **功能**：代理转发 LLM 请求
- **权限**：`admin` / `employer`

> **安全说明**：此接口仅对 admin 和 employer 开放，防止标注员滥用导致成本失控。每次调用记录 TokenUsageLog，受项目级配额限制。

**请求体**

```json
{
  "model": "gpt-3.5-turbo",
  "messages": [{"role": "user", "content": "hello"}],
  "stream": false,
  "project_id": 1
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| model | string | 是 | 须在模型白名单中 |
| messages | array | 是 | 对话消息数组 |
| stream | boolean | 否 | 是否流式返回，默认 false |
| project_id | integer | 是 | 关联项目（用于配额和审计） |

**成功响应（200）**

- 非流式：返回 OpenAI 兼容格式（含 usage 字段）
- 流式：返回 `text/event-stream`

**错误**

| HTTP | 说明 |
|------|------|
| 400 | model 不在白名单中 |
| 403 | `{"detail": "Insufficient permissions"}` |
| 429 | `{"detail": "Project token quota exceeded"}` — 项目配额耗尽 |

---

## 十一、实时通知 API

### 11.1 WebSocket /api/v1/ws/notifications

- **功能**：实时推送任务状态变更通知
- **协议**：WebSocket
- **认证**：连接时通过 query parameter 传递 token

**连接**

```
ws://host/api/v1/ws/notifications?token=<access_token>
```

**推送消息格式**

```json
{
  "event": "task_rejected",
  "data": {
    "task_id": 105,
    "attempt_id": 201,
    "reason": "评分不准确",
    "timestamp": "2026-04-02T14:00:00Z"
  }
}
```

**事件类型**

| event | 说明 | 接收者 |
|-------|------|--------|
| `task_rejected` | 任务被退回 | 对应标注员 |
| `task_finalized` | 任务终审通过 | 对应标注员 |
| `points_earned` | 积分到账 | 对应用户 |
| `lease_expiring` | 租约即将到期（提前 10 分钟） | 对应标注员 |
| `new_arbitration` | 新的待仲裁任务 | 所有 auditor/annotator |
| `export_completed` | 数据导出完成 | 创建者 |

---

## 十二、语义去重 API

基础路径：`/api/v1/dedup`

### 12.1 POST /api/v1/dedup/projects/{project_id}

- **功能**：对项目已导入任务做语义去重（通过 Milvus 向量检索）
- **权限**：`employer`（项目创建者）/ `admin`

**请求体**

```json
{
  "similarity_threshold": 0.95
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| similarity_threshold | float | 否 | 相似度阈值，默认 0.95（0~1） |

**成功响应（200）**

```json
{
  "project_id": 1,
  "total_tasks_scanned": 200,
  "duplicate_groups": [
    {
      "representative_task_id": 101,
      "duplicates": [
        {"task_id": 115, "similarity": 0.98},
        {"task_id": 142, "similarity": 0.96}
      ]
    }
  ],
  "total_duplicates_found": 5
}
```

**业务规则**
- 返回重复组，由 employer/admin 确认后手动删除
- 不自动删除数据，仅提供建议

---

## 附录

### A. JWT Token Payload

**Access Token**：

```json
{
  "sub": "1",
  "role": "annotator",
  "org_id": 1,
  "type": "access",
  "exp": 1743638400,
  "iat": 1743552000
}
```

| 字段 | 说明 |
|------|------|
| sub | 用户 ID |
| role | 用户角色 |
| org_id | 组织 ID |
| type | `access` / `refresh` |

### B. 权限矩阵

| 操作 | admin | employer | annotator | auditor |
|------|-------|----------|-----------|---------|
| 创建用户（任意角色） | 是 | - | - | - |
| 用户管理 | 全组织 | - | - | - |
| 创建项目 | 是 | 是 | - | - |
| 导入数据 | 是 | 自有项目 | - | - |
| 查看项目 | 全组织 | 自有项目 | 本组织 | 本组织 |
| 认领/执行标注 | - | - | 是 | - |
| 提交标注 | - | - | 是 | - |
| 审核任务 | 是 | - | - | 是 |
| 仲裁 | 是 | - | 是 | 是 |
| 金标准管理 | 是 | - | 是 | - |
| 数据导出 | 是 | 自有项目 | - | - |
| AI 调用 | 是 | 自有项目 | - | - |
| 管理看板 | 是 | 自有项目 | - | 质量维度 |
| 个人看板 | 是 | - | 是 | 是 |

### C. 任务状态流转图

```
                      release / lease timeout
                    ┌──────────────────────────────────────┐
                    │                                      │
                    ▼                                      │
  ┌─────────┐   claim    ┌──────────────┐   submit    ┌───┴──────┐
  │ pending │ ────────→  │ in_progress  │ ─────────→  │ annotated│
  └─────────┘            └──────────────┘             └─────┬────┘
                               ▲                            │
                               │ reject                     │ 自动质量检测
                               │ (创建新 revision)           │
                         ┌─────┴────────┐              ┌────▼────┐
                         │ under_review │ ◄────────────│ 检测失败 │
                         └──────┬───────┘              └─────────┘
                                │                            │
                                │ approve/revise             │ 检测通过
                                ▼                            ▼
                         ┌─────────────┐              ┌───────────┐
                         │  finalized  │ ◄────────────│ finalized │
                         └─────────────┘              └───────────┘
```

### D. 标注尝试（Attempt）状态流转

```
  claimed ──→ submitted ──→ approved
                       └──→ rejected ──→ (new attempt, revision+1)
```

> `rejected` 时原 `result_doc_id` 保留，不删除。新 attempt 的 `revision` 递增。

### E. 项目状态流转

```
  blank ──(首次导入)──→ in_progress ──(全部终审)──→ completed ──(归档)──→ archived
```

### F. 租约（Lease）机制

```
  claim ──→ lease_expires_at = now + 2h
  heartbeat (每5min) ──→ lease_expires_at += 30min
  Celery Beat (每1min) ──→ 扫描 lease_expires_at < now ──→ 释放 attempt，保留草稿
```

### G. MongoDB 集合

| 集合 | 用途 | 关联字段 |
|------|------|----------|
| `task_content` | 任务原始数据 | Task.content_doc_id |
| `annotation_result` | 标注结果（含历史修订） | AnnotationAttempt.result_doc_id |
| `golden_standard` | 金标准标注 | Task.golden_doc_id |

### H. Redis 键

| 键模式 | 用途 | TTL |
|--------|------|-----|
| `draft:{task_id}:{user_id}` | 标注草稿 | 与租约同步 |
| `lock:claim:{task_id}` | 认领分布式锁 | 10s |
| `lock:arbitration:{task_id}` | 仲裁认领锁 | 10s |
| `token_blacklist:{jti}` | 吊销的 JWT | 与原 token 过期时间一致 |

### I. 导出格式

**JSONL（LLM 训练）**：

```jsonl
{"conversation": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}
```

**COCO（视觉训练）**：

```json
{
  "images": [...],
  "annotations": [...],
  "categories": [...]
}
```

### J. 快捷键

| 快捷键 | 功能 | 适用模式 |
|--------|------|----------|
| `1`~`5` | 打分 | Rating / Comparison |
| `W` / `↑` | 上一个样本 | 全部 |
| `S` / `↓` | 下一个样本 | 全部 |
| `Space` | 提交当前标注 | 全部 |
| `Esc` | 返回上一级 | 全部 |
| `Enter` | 打开输入框 | SFT |
| `←` / `→` | 编辑 AI 建议 | SFT |
| `Tab` | 接受 AI 建议 | 全部 |

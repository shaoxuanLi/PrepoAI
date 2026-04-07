# 任务管理 API 文档

> 基础路径：`/api/v1/tasks`  
> 认证方式：JWT Bearer Token（HS256，有效期 24 小时）  
> 数据库：PostgreSQL + MongoDB  
> 版本：v1.0

---

## 目录

1. [GET /square — 任务广场](#get-apiv1taskssquare)
2. [GET /{task_id}/content — 获取任务内容](#get-apiv1taskstask_idcontent)
3. [POST /{task_id}/claim — 认领任务](#post-apiv1taskstask_idclaim)
4. [POST /{task_id}/submit — 提交标注](#post-apiv1taskstask_idsubmit)
5. [POST /{task_id}/under-review — 标记审核中](#post-apiv1taskstask_idunder-review)
6. [POST /{task_id}/finalize — 完成任务](#post-apiv1taskstask_idfinalize)

---

## GET /api/v1/tasks/square

### 基本信息

- **功能：** 获取任务广场列表（可认领的任务）
- **方法：** GET
- **URL：** `/api/v1/tasks/square`
- **权限：** 需要有效的 access_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数    | 类型    | 必填 | 默认值 | 说明               |
| ------- | ------- | ---- | ------ | ------------------ |
| `limit` | integer | 否   | `50`   | 返回任务数量上限   |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |

#### 请求体

无

### 响应

#### 成功（200）

```json
[
  {
    "id": 105,
    "project_id": 1,
    "task_content_doc_id": "507f1f77bcf86cd799439015",
    "assignee_id": null,
    "status": "pending",
    "modality": "text",
    "result_doc_id": null,
    "started_at": null,
    "completed_at": null
  },
  {
    "id": 104,
    "project_id": 1,
    "task_content_doc_id": "507f1f77bcf86cd799439014",
    "assignee_id": null,
    "status": "pending",
    "modality": "text",
    "result_doc_id": null,
    "started_at": null,
    "completed_at": null
  }
]
```

返回数组，包含可认领的任务对象。每个任务对象字段：

| 字段                  | 类型             | 说明                              |
| --------------------- | ---------------- | --------------------------------- |
| `id`                  | integer          | 任务唯一 ID                       |
| `project_id`          | integer          | 所属项目 ID                       |
| `task_content_doc_id` | string           | 任务内容在 MongoDB 中的文档 ID    |
| `assignee_id`         | integer \| null  | 当前认领人 ID，未认领时为 null     |
| `status`              | string           | 任务状态                          |
| `modality`            | string           | 数据模态                          |
| `result_doc_id`       | string \| null   | 标注结果在 MongoDB 中的文档 ID    |
| `started_at`          | string \| null   | 任务开始时间，ISO 8601 格式       |
| `completed_at`        | string \| null   | 任务完成时间，ISO 8601 格式       |

#### 错误

| HTTP | 说明                                     |
| ---- | ---------------------------------------- |
| 401  | token 缺失、格式错误或已过期              |

---

## GET /api/v1/tasks/{task_id}/content

### 基本信息

- **功能：** 获取指定任务的详细内容（从 MongoDB 读取）
- **方法：** GET
- **URL：** `/api/v1/tasks/{task_id}/content`
- **权限：** 需要有效的 access_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |

#### 路径参数

| 参数      | 类型    | 必填 | 说明       |
| --------- | ------- | ---- | ---------- |
| `task_id` | integer | 是   | 目标任务 ID |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "_id": "507f1f77bcf86cd799439011",
  "text": "这是一段需要分类的文本内容",
  "metadata": {
    "source": "news",
    "date": "2026-04-01"
  }
}
```

返回 MongoDB 中存储的任务内容文档，字段结构取决于导入时的 `task_contents` 格式。

| 字段   | 类型   | 说明                                   |
| ------ | ------ | -------------------------------------- |
| `_id`  | string | MongoDB 文档 ID（ObjectId 的字符串形式） |
| 其他字段 | any    | 根据数据模态和导入内容而定              |

#### 错误

| HTTP | 说明                                                        |
| ---- | ----------------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                                |
| 404  | `{"detail": "Task not found"}` — 任务不存在                 |
| 404  | `{"detail": "Task content not found"}` — 任务内容不存在      |

---

## POST /api/v1/tasks/{task_id}/claim

### 基本信息

- **功能：** 认领指定任务（将任务分配给当前用户）
- **方法：** POST
- **URL：** `/api/v1/tasks/{task_id}/claim`
- **权限：** 需要有效的 access_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |
| `Content-Type`  | string | 是   | `application/json`      |

#### 路径参数

| 参数      | 类型    | 必填 | 说明       |
| --------- | ------- | ---- | ---------- |
| `task_id` | integer | 是   | 目标任务 ID |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "user_id": 1
}
```

| 字段      | 类型    | 必填 | 说明           |
| --------- | ------- | ---- | -------------- |
| `user_id` | integer | 是   | 认领人用户 ID  |

### 响应

#### 成功（200）

```json
{
  "id": 105,
  "project_id": 1,
  "task_content_doc_id": "507f1f77bcf86cd799439015",
  "assignee_id": 1,
  "status": "claimed",
  "modality": "text",
  "result_doc_id": null,
  "started_at": "2026-04-02T10:30:00Z",
  "completed_at": null
}
```

| 字段                  | 类型             | 说明                              |
| --------------------- | ---------------- | --------------------------------- |
| `id`                  | integer          | 任务唯一 ID                       |
| `project_id`          | integer          | 所属项目 ID                       |
| `task_content_doc_id` | string           | 任务内容文档 ID                   |
| `assignee_id`         | integer          | 认领人用户 ID                     |
| `status`              | string           | 任务状态，更新为 `claimed`        |
| `modality`            | string           | 数据模态                          |
| `result_doc_id`       | string \| null   | 标注结果文档 ID                   |
| `started_at`          | string           | 认领时间，ISO 8601 格式           |
| `completed_at`        | string \| null   | 完成时间                          |

#### 错误

| HTTP | 说明                                                                   |
| ---- | ---------------------------------------------------------------------- |
| 400  | `{"detail": "Task is already claimed"}` — 任务已被认领                  |
| 400  | 其他业务逻辑错误（如任务状态不允许认领）                                |
| 401  | token 缺失、格式错误或已过期                                            |
| 404  | `{"detail": "Task not found"}` — 任务不存在                             |

### 业务规则

- 只有状态为 `pending` 的任务可以被认领
- 认领后任务状态变更为 `claimed`，同时记录 `started_at` 时间

---

## POST /api/v1/tasks/{task_id}/submit

### 基本信息

- **功能：** 提交任务标注结果
- **方法：** POST
- **URL：** `/api/v1/tasks/{task_id}/submit`
- **权限：** 需要有效的 access_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |
| `Content-Type`  | string | 是   | `application/json`      |

#### 路径参数

| 参数      | 类型    | 必填 | 说明       |
| --------- | ------- | ---- | ---------- |
| `task_id` | integer | 是   | 目标任务 ID |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "user_id": 1,
  "annotation_payload": {
    "label": "正面",
    "confidence": 0.95,
    "keywords": ["优质", "推荐"]
  }
}
```

| 字段                | 类型   | 必填 | 说明                                                  |
| ------------------- | ------ | ---- | ----------------------------------------------------- |
| `user_id`           | integer | 是   | 提交标注的用户 ID                                      |
| `annotation_payload` | object | 是   | 标注结果数据，内容可根据任务类型自定义                |

### 响应

#### 成功（200）

```json
{
  "id": 105,
  "project_id": 1,
  "task_content_doc_id": "507f1f77bcf86cd799439015",
  "assignee_id": 1,
  "status": "submitted",
  "modality": "text",
  "result_doc_id": "507f1f77bcf86cd799439020",
  "started_at": "2026-04-02T10:30:00Z",
  "completed_at": "2026-04-02T11:15:00Z"
}
```

| 字段                  | 类型             | 说明                              |
| --------------------- | ---------------- | --------------------------------- |
| `id`                  | integer          | 任务唯一 ID                       |
| `project_id`          | integer          | 所属项目 ID                       |
| `task_content_doc_id` | string           | 任务内容文档 ID                   |
| `assignee_id`         | integer          | 认领人用户 ID                     |
| `status`              | string           | 任务状态，更新为 `submitted`      |
| `modality`            | string           | 数据模态                          |
| `result_doc_id`       | string           | 标注结果在 MongoDB 中的文档 ID    |
| `started_at`          | string           | 开始时间                          |
| `completed_at`        | string           | 完成时间，ISO 8601 格式           |

#### 错误

| HTTP | 说明                                                                   |
| ---- | ---------------------------------------------------------------------- |
| 400  | `{"detail": "Task is not claimed by user"}` — 任务未由该用户认领        |
| 400  | `{"detail": "Task already submitted"}` — 任务已提交                     |
| 400  | 其他业务逻辑错误                                                        |
| 401  | token 缺失、格式错误或已过期                                            |
| 404  | `{"detail": "Task not found"}` — 任务不存在                             |

### 业务规则

- 只有认领该任务的用户才能提交标注
- 提交后任务状态变更为 `submitted`
- 标注结果存储在 MongoDB，同时记录 `completed_at` 时间和 `client_submitted_at` 字段

---

## POST /api/v1/tasks/{task_id}/under-review

### 基本信息

- **功能：** 将任务标记为审核中状态（通常由审核员操作）
- **方法：** POST
- **URL：** `/api/v1/tasks/{task_id}/under-review`
- **权限：** 需要有效的 access_token（通常为 auditor 或 admin）
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |

#### 路径参数

| 参数      | 类型    | 必填 | 说明       |
| --------- | ------- | ---- | ---------- |
| `task_id` | integer | 是   | 目标任务 ID |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "id": 105,
  "project_id": 1,
  "task_content_doc_id": "507f1f77bcf86cd799439015",
  "assignee_id": 1,
  "status": "under_review",
  "modality": "text",
  "result_doc_id": "507f1f77bcf86cd799439020",
  "started_at": "2026-04-02T10:30:00Z",
  "completed_at": "2026-04-02T11:15:00Z"
}
```

| 字段                  | 类型             | 说明                              |
| --------------------- | ---------------- | --------------------------------- |
| `id`                  | integer          | 任务唯一 ID                       |
| `project_id`          | integer          | 所属项目 ID                       |
| `task_content_doc_id` | string           | 任务内容文档 ID                   |
| `assignee_id`         | integer          | 认领人用户 ID                     |
| `status`              | string           | 任务状态，更新为 `under_review`   |
| `modality`            | string           | 数据模态                          |
| `result_doc_id`       | string           | 标注结果文档 ID                   |
| `started_at`          | string           | 开始时间                          |
| `completed_at`        | string           | 完成时间                          |

#### 错误

| HTTP | 说明                                                        |
| ---- | ----------------------------------------------------------- |
| 400  | `{"detail": "Task not submitted"}` — 任务未提交，无法进入审核 |
| 400  | 其他业务逻辑错误                                            |
| 401  | token 缺失、格式错误或已过期                                |
| 404  | `{"detail": "Task not found"}` — 任务不存在                 |

### 业务规则

- 只有状态为 `submitted` 的任务可以标记为审核中
- 标记后任务状态变更为 `under_review`

---

## POST /api/v1/tasks/{task_id}/finalize

### 基本信息

- **功能：** 完成任务（审核通过后最终确认完成）
- **方法：** POST
- **URL：** `/api/v1/tasks/{task_id}/finalize`
- **权限：** 需要有效的 access_token（通常为 auditor 或 admin）
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |

#### 路径参数

| 参数      | 类型    | 必填 | 说明       |
| --------- | ------- | ---- | ---------- |
| `task_id` | integer | 是   | 目标任务 ID |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "id": 105,
  "project_id": 1,
  "task_content_doc_id": "507f1f77bcf86cd799439015",
  "assignee_id": 1,
  "status": "completed",
  "modality": "text",
  "result_doc_id": "507f1f77bcf86cd799439020",
  "started_at": "2026-04-02T10:30:00Z",
  "completed_at": "2026-04-02T11:15:00Z"
}
```

| 字段                  | 类型             | 说明                              |
| --------------------- | ---------------- | --------------------------------- |
| `id`                  | integer          | 任务唯一 ID                       |
| `project_id`          | integer          | 所属项目 ID                       |
| `task_content_doc_id` | string           | 任务内容文档 ID                   |
| `assignee_id`         | integer          | 认领人用户 ID                     |
| `status`              | string           | 任务状态，更新为 `completed`      |
| `modality`            | string           | 数据模态                          |
| `result_doc_id`       | string           | 标注结果文档 ID                   |
| `started_at`          | string           | 开始时间                          |
| `completed_at`        | string           | 完成时间                          |

#### 错误

| HTTP | 说明                                                        |
| ---- | ----------------------------------------------------------- |
| 400  | `{"detail": "Task not under review"}` — 任务未在审核中       |
| 400  | 其他业务逻辑错误                                            |
| 401  | token 缺失、格式错误或已过期                                |
| 404  | `{"detail": "Task not found"}` — 任务不存在                 |

### 业务规则

- 只有状态为 `under_review` 的任务可以完成
- 完成后任务状态变更为 `completed`
- 任务完成后，认领人可获得相应积分奖励

---

## 附录

### A. 任务状态流转图

```
pending → claimed → submitted → under_review → completed
    ↑                                      ↓
    └────────────── 释放任务 ──────────────┘
```

| 状态          | 说明                       | 可转换至                     |
| ------------- | -------------------------- | ---------------------------- |
| `pending`     | 待认领                     | `claimed`                    |
| `claimed`     | 已认领，标注中             | `submitted` / `pending`（释放）|
| `submitted`   | 已提交，待审核             | `under_review` / `claimed`（退回）|
| `under_review` | 审核中                     | `completed` / `claimed`（退回）|
| `completed`   | 已完成                     | 终态                         |

### B. 通用错误响应格式

所有错误响应均遵循以下 JSON 结构：

```json
{
  "detail": "错误描述信息"
}
```

对于 422 校验错误，FastAPI 自动返回如下结构：

```json
{
  "detail": [
    {
      "loc": ["body", "user_id"],
      "msg": "field required",
      "type": "value_error"
    }
  ]
}
```

### C. MongoDB 数据结构说明

**任务内容集合 (`task_content`)：**

```json
{
  "_id": ObjectId("507f1f77bcf86cd799439011"),
  "text": "待标注文本内容",
  "metadata": {
    "source": "news",
    "date": "2026-04-01"
  }
}
```

**标注结果集合：**

标注结果存储在提交时指定的 MongoDB 集合中，结构由 `annotation_payload` 决定：

```json
{
  "_id": ObjectId("507f1f77bcf86cd799439020"),
  "label": "正面",
  "confidence": 0.95,
  "keywords": ["优质", "推荐"],
  "client_submitted_at": "2026-04-02T11:15:00Z"
}
```

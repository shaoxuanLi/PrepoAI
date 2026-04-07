# 项目管理 API 文档

> 基础路径：`/api/v1/projects`  
> 认证方式：JWT Bearer Token（HS256，有效期 24 小时）  
> 数据库：PostgreSQL + MongoDB  
> 版本：v1.0

---

## 目录

1. [POST / — 创建项目](#post-apiv1projects)
2. [GET / — 获取项目列表](#get-apiv1projects)
3. [POST /{project_id}/import-data — 导入任务数据](#post-apiv1projectsproject_idimport-data)

---

## POST /api/v1/projects

### 基本信息

- **功能：** 创建新的标注项目
- **方法：** POST
- **URL：** `/api/v1/projects`
- **权限：** 需要有效的 access_token（通常为 employer 或 admin）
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

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "name": "医疗文本分类项目",
  "client_name": "某医院",
  "created_by": 1
}
```

| 字段         | 类型    | 必填 | 说明                                          |
| ------------ | ------- | ---- | --------------------------------------------- |
| `name`       | string  | 是   | 项目名称                                      |
| `client_name` | string  | 是   | 客户/甲方名称                                  |
| `created_by` | integer | 是   | 创建者用户 ID                                  |

### 响应

#### 成功（201 Created）

```json
{
  "id": 1,
  "name": "医疗文本分类项目",
  "client_name": "某医院",
  "status": "preparing",
  "progress": 0.0,
  "dashboard_endpoint": null,
  "created_by": 1
}
```

| 字段                 | 类型             | 说明                          |
| -------------------- | ---------------- | ----------------------------- |
| `id`                 | integer          | 项目唯一 ID（自增主键）        |
| `name`               | string           | 项目名称                      |
| `client_name`        | string           | 客户/甲方名称                  |
| `status`             | string           | 项目状态，枚举：`preparing` / `active` / `completed` / `archived` |
| `progress`           | float            | 项目进度（0.0~1.0）            |
| `dashboard_endpoint` | string \| null   | 数据看板 URL                  |
| `created_by`         | integer          | 创建者用户 ID                  |

#### 错误

| HTTP | 说明                                                        |
| ---- | ----------------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                                |
| 422  | 请求体字段校验失败                                          |

---

## GET /api/v1/projects

### 基本信息

- **功能：** 获取项目列表
- **方法：** GET
- **URL：** `/api/v1/projects`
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

#### 请求体

无

### 响应

#### 成功（200）

```json
[
  {
    "id": 2,
    "name": "图像分类项目B",
    "client_name": "科技公司A",
    "status": "active",
    "progress": 0.65,
    "dashboard_endpoint": "https://dashboard.example.com/project/2",
    "created_by": 1
  },
  {
    "id": 1,
    "name": "医疗文本分类项目",
    "client_name": "某医院",
    "status": "preparing",
    "progress": 0.0,
    "dashboard_endpoint": null,
    "created_by": 1
  }
]
```

返回数组，按项目 ID 倒序排列。每个项目对象字段：

| 字段                 | 类型             | 说明                      |
| -------------------- | ---------------- | ------------------------- |
| `id`                 | integer          | 项目唯一 ID               |
| `name`               | string           | 项目名称                  |
| `client_name`        | string           | 客户/甲方名称              |
| `status`             | string           | 项目状态                  |
| `progress`           | float            | 项目进度（0.0~1.0）        |
| `dashboard_endpoint` | string \| null   | 数据看板 URL              |
| `created_by`         | integer          | 创建者用户 ID              |

#### 错误

| HTTP | 说明                                     |
| ---- | ---------------------------------------- |
| 401  | token 缺失、格式错误或已过期              |

---

## POST /api/v1/projects/{project_id}/import-data

### 基本信息

- **功能：** 向指定项目批量导入任务数据
- **方法：** POST
- **URL：** `/api/v1/projects/{project_id}/import-data`
- **权限：** 需要有效的 access_token（通常为 employer 或 admin）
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

| 参数         | 类型    | 必填 | 说明       |
| ------------ | ------- | ---- | ---------- |
| `project_id` | integer | 是   | 目标项目 ID |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "modality": "text",
  "task_contents": [
    {
      "text": "这是一段需要分类的文本内容",
      "metadata": {"source": "news", "date": "2026-04-01"}
    },
    {
      "text": "另一段待标注文本",
      "metadata": {"source": "social", "date": "2026-04-02"}
    }
  ]
}
```

| 字段            | 类型   | 必填 | 说明                                                  |
| --------------- | ------ | ---- | ----------------------------------------------------- |
| `modality`      | string | 是   | 数据模态，如：`text` / `image` / `audio` / `video` 等 |
| `task_contents` | array  | 是   | 任务内容数组，每个元素为 dict 类型，可包含任意字段    |

### 响应

#### 成功（200）

```json
[
  {
    "id": 101,
    "project_id": 1,
    "task_content_doc_id": "507f1f77bcf86cd799439011",
    "assignee_id": null,
    "status": "pending",
    "modality": "text",
    "result_doc_id": null,
    "started_at": null,
    "completed_at": null
  },
  {
    "id": 102,
    "project_id": 1,
    "task_content_doc_id": "507f1f77bcf86cd799439012",
    "assignee_id": null,
    "status": "pending",
    "modality": "text",
    "result_doc_id": null,
    "started_at": null,
    "completed_at": null
  }
]
```

返回数组，包含创建的所有任务对象。每个任务对象字段：

| 字段                  | 类型             | 说明                              |
| --------------------- | ---------------- | --------------------------------- |
| `id`                  | integer          | 任务唯一 ID                       |
| `project_id`          | integer          | 所属项目 ID                       |
| `task_content_doc_id` | string           | 任务内容在 MongoDB 中的文档 ID    |
| `assignee_id`         | integer \| null  | 当前认领人 ID，未认领时为 null     |
| `status`              | string           | 任务状态，枚举：`pending` / `claimed` / `submitted` / `under_review` / `completed` |
| `modality`            | string           | 数据模态                          |
| `result_doc_id`       | string \| null   | 标注结果在 MongoDB 中的文档 ID    |
| `started_at`          | string \| null   | 任务开始时间，ISO 8601 格式       |
| `completed_at`        | string \| null   | 任务完成时间，ISO 8601 格式       |

#### 错误

| HTTP | 说明                                                        |
| ---- | ----------------------------------------------------------- |
| 400  | `{"detail": "task_contents is empty"}` — 任务内容为空        |
| 401  | token 缺失、格式错误或已过期                                |
| 404  | `{"detail": "Project not found"}` — 项目不存在              |
| 422  | 请求体字段校验失败                                          |

### 业务规则

- 任务内容存储在 MongoDB 的 `task_content` 集合中
- 每个任务内容文档生成唯一的 ObjectId，作为 `task_content_doc_id`
- 新创建的任务状态默认为 `pending`，处于待认领状态

---

## 附录

### A. 项目状态说明

| 状态       | 说明                       |
| ---------- | -------------------------- |
| `preparing` | 准备中，数据导入阶段        |
| `active`   | 活跃中，可进行标注         |
| `completed` | 已完成                     |
| `archived` | 已归档                     |

### B. 任务状态说明

| 状态          | 说明                       |
| ------------- | -------------------------- |
| `pending`     | 待认领                     |
| `claimed`     | 已认领，标注中             |
| `submitted`   | 已提交，待审核             |
| `under_review` | 审核中                     |
| `completed`   | 已完成                     |

### C. 通用错误响应格式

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
      "loc": ["body", "name"],
      "msg": "field required",
      "type": "value_error"
    }
  ]
}
```

# 用户系统 API 文档

> 基础路径：`/api/v1/auth`  
> 认证方式：JWT Bearer Token（HS256，有效期 24 小时）  
> 数据库：PostgreSQL  
> 版本：v1.0

---

## 目录

1. [POST /register — 注册新用户](#post-apiv1authregister)
2. [POST /login — 用户登录](#post-apiv1authlogin)
3. [POST /refresh — 刷新令牌](#post-apiv1authrefresh)
4. [POST /logout — 用户登出](#post-apiv1authlogout)
5. [GET /me — 获取当前用户信息](#get-apiv1authme)
6. [PATCH /me — 更新当前用户信息](#patch-apiv1authme)
7. [POST /me/change-password — 修改密码](#post-apiv1authmechange-password)
8. [GET /users — 获取用户列表（管理员）](#get-apiv1authusers)
9. [GET /users/{user_id} — 获取单个用户详情（管理员）](#get-apiv1authusersuser_id)
10. [PATCH /users/{user_id}/role — 修改用户角色（管理员）](#patch-apiv1authusersuser_idrole)
11. [PATCH /users/{user_id}/active — 启停用户账号（管理员）](#patch-apiv1authusersuser_idactive)
12. [PATCH /users/{user_id}/points — 调整用户积分（管理员）](#patch-apiv1authusersuser_idpoints)
13. [DELETE /users/{user_id} — 删除用户（管理员）](#delete-apiv1authusersuser_id)
14. [GET /users/{user_id}/stats — 获取用户统计数据（管理员）](#get-apiv1authusersuser_idstats)
15. [GET /me/stats — 获取当前用户统计数据](#get-apiv1authmestats)

---

## POST /api/v1/auth/register

### 基本信息

- **功能：** 注册新用户账号
- **方法：** POST
- **URL：** `/api/v1/auth/register`
- **权限：** 公开（无需认证）
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键             | 类型   | 必填 | 说明                      |
| -------------- | ------ | ---- | ------------------------- |
| `Content-Type` | string | 是   | `application/json`        |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "username": "john_doe",
  "email": "john@example.com",
  "password": "SecurePass123",
  "role": "annotator"
}
```

| 字段       | 类型   | 必填 | 说明                                                                                           |
| ---------- | ------ | ---- | ---------------------------------------------------------------------------------------------- |
| `username` | string | 是   | 用户名，长度 3~64 字符，全局唯一                                                               |
| `email`    | string | 是   | 合法邮箱格式，全局唯一                                                                         |
| `password` | string | 是   | 明文密码，长度 6~128 字符，存储时经 bcrypt 哈希                                                |
| `role`     | string | 是   | 用户角色，枚举：`admin` / `employer` / `annotator` / `auditor` / `senior_annotator` |

### 响应

#### 成功（201 Created）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 0,
  "is_active": true,
  "created_at": "2026-04-02T08:30:00Z"
}
```

| 字段         | 类型    | 说明                          |
| ------------ | ------- | ----------------------------- |
| `id`         | integer | 用户唯一 ID（自增主键）        |
| `username`   | string  | 用户名                        |
| `email`      | string  | 邮箱地址                      |
| `role`       | string  | 用户角色                      |
| `points`     | integer | 积分，新用户默认为 `0`         |
| `is_active`  | boolean | 账号是否激活，默认为 `true`    |
| `created_at` | string  | 注册时间，ISO 8601 格式        |

#### 错误

| HTTP | 说明                                                        |
| ---- | ----------------------------------------------------------- |
| 400  | `{"detail": "User already exists"}` — 用户名或邮箱已被注册  |
| 422  | 请求体字段校验失败（邮箱格式非法、密码过短等）               |

---

## POST /api/v1/auth/login

### 基本信息

- **功能：** 用户登录，获取 JWT 访问令牌与刷新令牌
- **方法：** POST
- **URL：** `/api/v1/auth/login`
- **权限：** 公开（无需认证）
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键             | 类型   | 必填 | 说明               |
| -------------- | ------ | ---- | ------------------ |
| `Content-Type` | string | 是   | `application/json` |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "username": "john_doe",
  "password": "SecurePass123"
}
```

| 字段       | 类型   | 必填 | 说明           |
| ---------- | ------ | ---- | -------------- |
| `username` | string | 是   | 已注册的用户名 |
| `password` | string | 是   | 用户明文密码   |

### 响应

#### 成功（200）

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

| 字段            | 类型    | 说明                                                         |
| --------------- | ------- | ------------------------------------------------------------ |
| `access_token`  | string  | JWT 访问令牌，有效期 24 小时，Payload 含 `sub`（用户ID）和 `role` |
| `refresh_token` | string  | JWT 刷新令牌，有效期 7 天，用于无感续签                        |
| `token_type`    | string  | 固定值 `bearer`                                              |
| `expires_in`    | integer | 访问令牌有效期（秒）                                          |

#### 错误

| HTTP | 说明                                                          |
| ---- | ------------------------------------------------------------- |
| 401  | `{"detail": "Invalid credentials"}` — 用户名或密码错误        |
| 403  | `{"detail": "Account is disabled"}` — 账号已被停用             |
| 422  | 请求体字段校验失败                                            |

---

## POST /api/v1/auth/refresh

### 基本信息

- **功能：** 使用刷新令牌获取新的访问令牌（无感续签）
- **方法：** POST
- **URL：** `/api/v1/auth/refresh`
- **权限：** 需要有效的 refresh_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键             | 类型   | 必填 | 说明               |
| -------------- | ------ | ---- | ------------------ |
| `Content-Type` | string | 是   | `application/json` |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

| 字段            | 类型   | 必填 | 说明                  |
| --------------- | ------ | ---- | --------------------- |
| `refresh_token` | string | 是   | 登录时获取的刷新令牌   |

### 响应

#### 成功（200）

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

| 字段            | 类型    | 说明                            |
| --------------- | ------- | ------------------------------- |
| `access_token`  | string  | 新的 JWT 访问令牌                |
| `refresh_token` | string  | 新的刷新令牌（令牌轮换策略）      |
| `token_type`    | string  | 固定值 `bearer`                  |
| `expires_in`    | integer | 访问令牌有效期（秒）              |

#### 错误

| HTTP | 说明                                                            |
| ---- | --------------------------------------------------------------- |
| 401  | `{"detail": "Invalid or expired refresh token"}` — 刷新令牌无效  |
| 403  | `{"detail": "Account is disabled"}` — 账号已被停用               |

---

## POST /api/v1/auth/logout

### 基本信息

- **功能：** 用户登出，使当前令牌失效（服务端将令牌加入黑名单）
- **方法：** POST
- **URL：** `/api/v1/auth/logout`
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
{
  "message": "Successfully logged out"
}
```

#### 错误

| HTTP | 说明                                     |
| ---- | ---------------------------------------- |
| 401  | token 缺失、格式错误或已过期              |

---

## GET /api/v1/auth/me

### 基本信息

- **功能：** 获取当前登录用户的个人信息
- **方法：** GET
- **URL：** `/api/v1/auth/me`
- **权限：** 需要有效的 access_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                        |
| --------------- | ------ | ---- | --------------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>`     |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 20,
  "is_active": true,
  "created_at": "2026-04-01T10:00:00Z"
}
```

| 字段         | 类型    | 说明             |
| ------------ | ------- | ---------------- |
| `id`         | integer | 用户唯一 ID      |
| `username`   | string  | 用户名           |
| `email`      | string  | 邮箱地址         |
| `role`       | string  | 用户角色         |
| `points`     | integer | 当前积分         |
| `is_active`  | boolean | 账号是否激活     |
| `created_at` | string  | 注册时间         |

#### 错误

| HTTP | 说明                                                   |
| ---- | ------------------------------------------------------ |
| 401  | token 缺失、格式错误或已过期                           |

---

## PATCH /api/v1/auth/me

### 基本信息

- **功能：** 更新当前登录用户的个人信息（邮箱、用户名等）
- **方法：** PATCH
- **URL：** `/api/v1/auth/me`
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

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "email": "new_email@example.com"
}
```

| 字段       | 类型   | 必填 | 说明                                          |
| ---------- | ------ | ---- | --------------------------------------------- |
| `email`    | string | 否   | 新邮箱，需为合法邮箱格式且全局唯一            |

> 所有字段均为可选，至少传一个有意义的字段。

### 响应

#### 成功（200）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "new_email@example.com",
  "role": "annotator",
  "points": 20,
  "is_active": true,
  "created_at": "2026-04-01T10:00:00Z"
}
```

| 字段         | 类型    | 说明         |
| ------------ | ------- | ------------ |
| `id`         | integer | 用户唯一 ID  |
| `username`   | string  | 用户名       |
| `email`      | string  | 更新后邮箱   |
| `role`       | string  | 用户角色     |
| `points`     | integer | 当前积分     |
| `is_active`  | boolean | 账号是否激活 |
| `created_at` | string  | 注册时间     |

#### 错误

| HTTP | 说明                                                   |
| ---- | ------------------------------------------------------ |
| 400  | `{"detail": "Email already in use"}` — 邮箱已被占用    |
| 401  | token 缺失、格式错误或已过期                           |
| 422  | 请求体字段校验失败（邮箱格式非法等）                    |

---

## POST /api/v1/auth/me/change-password

### 基本信息

- **功能：** 修改当前用户密码（需验证旧密码）
- **方法：** POST
- **URL：** `/api/v1/auth/me/change-password`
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

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "old_password": "OldPass123",
  "new_password": "NewSecurePass456"
}
```

| 字段           | 类型   | 必填 | 说明                             |
| -------------- | ------ | ---- | -------------------------------- |
| `old_password` | string | 是   | 当前密码，用于身份验证            |
| `new_password` | string | 是   | 新密码，长度 6~128 字符           |

### 响应

#### 成功（200）

```json
{
  "message": "Password changed successfully"
}
```

#### 错误

| HTTP | 说明                                                              |
| ---- | ----------------------------------------------------------------- |
| 400  | `{"detail": "Old password is incorrect"}` — 旧密码验证失败        |
| 400  | `{"detail": "New password must differ from old"}` — 新旧密码相同  |
| 401  | token 缺失、格式错误或已过期                                       |
| 422  | 请求体字段校验失败（密码过短等）                                    |

---

## GET /api/v1/auth/users

### 基本信息

- **功能：** 获取用户列表，支持分页、筛选与搜索（仅限 admin）
- **方法：** GET
- **URL：** `/api/v1/auth/users`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数        | 类型    | 必填 | 默认值 | 说明                                                                               |
| ----------- | ------- | ---- | ------ | ---------------------------------------------------------------------------------- |
| `page`      | integer | 否   | `1`    | 页码，从 1 开始                                                                     |
| `page_size` | integer | 否   | `20`   | 每页条数，最大 100                                                                  |
| `role`      | string  | 否   | -      | 按角色筛选，枚举：`admin` / `employer` / `annotator` / `auditor` / `senior_annotator` |
| `is_active` | boolean | 否   | -      | 按激活状态筛选                                                                      |
| `search`    | string  | 否   | -      | 模糊搜索用户名或邮箱                                                                |
| `sort_by`   | string  | 否   | `id`   | 排序字段：`id` / `username` / `points` / `created_at`                               |
| `order`     | string  | 否   | `asc`  | 排序方向：`asc` / `desc`                                                            |

#### 请求头

| 键              | 类型   | 必填 | 说明                         |
| --------------- | ------ | ---- | ---------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "items": [
    {
      "id": 1,
      "username": "john_doe",
      "email": "john@example.com",
      "role": "annotator",
      "points": 20,
      "is_active": true,
      "created_at": "2026-04-01T10:00:00Z"
    },
    {
      "id": 2,
      "username": "jane_admin",
      "email": "jane@example.com",
      "role": "admin",
      "points": 0,
      "is_active": true,
      "created_at": "2026-04-01T09:00:00Z"
    }
  ],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

| 字段          | 类型    | 说明             |
| ------------- | ------- | ---------------- |
| `items`       | array   | 用户对象数组      |
| `total`       | integer | 符合条件的总记录数 |
| `page`        | integer | 当前页码          |
| `page_size`   | integer | 每页条数          |
| `total_pages` | integer | 总页数            |

`items` 中每个用户对象字段：

| 字段         | 类型    | 说明         |
| ------------ | ------- | ------------ |
| `id`         | integer | 用户唯一 ID  |
| `username`   | string  | 用户名       |
| `email`      | string  | 邮箱地址     |
| `role`       | string  | 用户角色     |
| `points`     | integer | 当前积分     |
| `is_active`  | boolean | 账号是否激活 |
| `created_at` | string  | 注册时间     |

#### 错误

| HTTP | 说明                                               |
| ---- | -------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                       |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin |
| 422  | 查询参数校验失败（page_size 超限等）                |

---

## GET /api/v1/auth/users/{user_id}

### 基本信息

- **功能：** 获取指定用户的详细信息（仅限 admin）
- **方法：** GET
- **URL：** `/api/v1/auth/users/{user_id}`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                          |
| --------------- | ------ | ---- | ----------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |

#### 路径参数

| 参数      | 类型    | 必填 | 说明        |
| --------- | ------- | ---- | ----------- |
| `user_id` | integer | 是   | 目标用户 ID |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 120,
  "is_active": true,
  "created_at": "2026-04-01T10:00:00Z"
}
```

| 字段         | 类型    | 说明         |
| ------------ | ------- | ------------ |
| `id`         | integer | 用户唯一 ID  |
| `username`   | string  | 用户名       |
| `email`      | string  | 邮箱地址     |
| `role`       | string  | 用户角色     |
| `points`     | integer | 当前积分     |
| `is_active`  | boolean | 账号是否激活 |
| `created_at` | string  | 注册时间     |

#### 错误

| HTTP | 说明                                                |
| ---- | --------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                        |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin |
| 404  | `{"detail": "User not found"}` — 用户不存在         |

---

## PATCH /api/v1/auth/users/{user_id}/role

### 基本信息

- **功能：** 修改指定用户的角色（仅限 admin）
- **方法：** PATCH
- **URL：** `/api/v1/auth/users/{user_id}/role`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                          |
| --------------- | ------ | ---- | ----------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |
| `Content-Type`  | string | 是   | `application/json`            |

#### 路径参数

| 参数      | 类型    | 必填 | 说明        |
| --------- | ------- | ---- | ----------- |
| `user_id` | integer | 是   | 目标用户 ID |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "role": "auditor"
}
```

| 字段   | 类型   | 必填 | 说明                                                                             |
| ------ | ------ | ---- | -------------------------------------------------------------------------------- |
| `role` | string | 是   | 新角色，枚举：`admin` / `employer` / `annotator` / `auditor` / `senior_annotator` |

### 响应

#### 成功（200）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "auditor",
  "points": 20,
  "is_active": true,
  "created_at": "2026-04-01T10:00:00Z"
}
```

| 字段         | 类型    | 说明         |
| ------------ | ------- | ------------ |
| `id`         | integer | 用户唯一 ID  |
| `username`   | string  | 用户名       |
| `email`      | string  | 邮箱地址     |
| `role`       | string  | 更新后角色   |
| `points`     | integer | 当前积分     |
| `is_active`  | boolean | 账号是否激活 |
| `created_at` | string  | 注册时间     |

#### 错误

| HTTP | 说明                                                |
| ---- | --------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                        |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin |
| 404  | `{"detail": "User not found"}` — 用户不存在         |
| 422  | `role` 枚举值非法                                   |

### 业务规则

- admin 不可修改自身角色（防止唯一管理员降权）
- 角色变更即时生效，用户下次请求将使用新权限

---

## PATCH /api/v1/auth/users/{user_id}/active

### 基本信息

- **功能：** 启用或停用指定用户账号（仅限 admin）
- **方法：** PATCH
- **URL：** `/api/v1/auth/users/{user_id}/active`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                          |
| --------------- | ------ | ---- | ----------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |
| `Content-Type`  | string | 是   | `application/json`            |

#### 路径参数

| 参数      | 类型    | 必填 | 说明        |
| --------- | ------- | ---- | ----------- |
| `user_id` | integer | 是   | 目标用户 ID |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "is_active": false
}
```

| 字段        | 类型    | 必填 | 说明                                |
| ----------- | ------- | ---- | ----------------------------------- |
| `is_active` | boolean | 是   | `true` 启用账号，`false` 停用账号   |

### 响应

#### 成功（200）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 20,
  "is_active": false,
  "created_at": "2026-04-01T10:00:00Z"
}
```

| 字段         | 类型    | 说明           |
| ------------ | ------- | -------------- |
| `id`         | integer | 用户唯一 ID    |
| `username`   | string  | 用户名         |
| `email`      | string  | 邮箱地址       |
| `role`       | string  | 用户角色       |
| `points`     | integer | 当前积分       |
| `is_active`  | boolean | 更新后激活状态 |
| `created_at` | string  | 注册时间       |

#### 错误

| HTTP | 说明                                                |
| ---- | --------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                        |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin |
| 404  | `{"detail": "User not found"}` — 用户不存在         |
| 422  | `is_active` 字段类型非法                            |

### 业务规则

- admin 不可停用自身账号
- 停用后，该用户的已有 JWT 将在下次请求时被拒绝（`get_current_user` 会检查 `is_active`）
- 停用用户若有进行中的标注任务，任务将自动释放回任务池

---

## PATCH /api/v1/auth/users/{user_id}/points

### 基本信息

- **功能：** 调整指定用户的积分（加分或扣分，仅限 admin）
- **方法：** PATCH
- **URL：** `/api/v1/auth/users/{user_id}/points`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| -    | -    | -    | 无查询参数 |

#### 请求头

| 键              | 类型   | 必填 | 说明                          |
| --------------- | ------ | ---- | ----------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |
| `Content-Type`  | string | 是   | `application/json`            |

#### 路径参数

| 参数      | 类型    | 必填 | 说明        |
| --------- | ------- | ---- | ----------- |
| `user_id` | integer | 是   | 目标用户 ID |

#### 请求体

- **Content-Type：** `application/json`

```json
{
  "delta": 50,
  "reason": "完成高质量标注任务奖励"
}
```

| 字段     | 类型    | 必填 | 说明                                              |
| -------- | ------- | ---- | ------------------------------------------------- |
| `delta`  | integer | 是   | 积分变化量，正数为加分，负数为扣分                  |
| `reason` | string  | 否   | 变更原因备注，用于审计追溯                          |

### 响应

#### 成功（200）

```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "annotator",
  "points": 70,
  "is_active": true,
  "created_at": "2026-04-01T10:00:00Z"
}
```

| 字段         | 类型    | 说明           |
| ------------ | ------- | -------------- |
| `id`         | integer | 用户唯一 ID    |
| `username`   | string  | 用户名         |
| `email`      | string  | 邮箱地址       |
| `role`       | string  | 用户角色       |
| `points`     | integer | 更新后积分     |
| `is_active`  | boolean | 账号是否激活   |
| `created_at` | string  | 注册时间       |

#### 错误

| HTTP | 说明                                                                   |
| ---- | ---------------------------------------------------------------------- |
| 400  | `{"detail": "Insufficient points"}` — 扣分后积分为负（积分不可为负数）  |
| 401  | token 缺失、格式错误或已过期                                            |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin                    |
| 404  | `{"detail": "User not found"}` — 用户不存在                            |
| 422  | `delta` 字段类型非法                                                    |

### 业务规则

- 积分不可为负数，扣分操作导致积分低于 0 时返回 400
- 每次积分变更会记录操作日志（包含操作者、变更量、原因、时间戳），用于收益监控和审计

---

## DELETE /api/v1/auth/users/{user_id}

### 基本信息

- **功能：** 删除指定用户（仅限 admin，软删除或硬删除）
- **方法：** DELETE
- **URL：** `/api/v1/auth/users/{user_id}`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数   | 类型    | 必填 | 默认值  | 说明                                                    |
| ------ | ------- | ---- | ------- | ------------------------------------------------------- |
| `hard` | boolean | 否   | `false` | `true` 物理删除（不可恢复），`false` 逻辑删除（停用账号） |

#### 请求头

| 键              | 类型   | 必填 | 说明                          |
| --------------- | ------ | ---- | ----------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |

#### 路径参数

| 参数      | 类型    | 必填 | 说明        |
| --------- | ------- | ---- | ----------- |
| `user_id` | integer | 是   | 目标用户 ID |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "message": "User deleted successfully",
  "user_id": 1,
  "delete_type": "soft"
}
```

| 字段          | 类型    | 说明                            |
| ------------- | ------- | ------------------------------- |
| `message`     | string  | 操作结果描述                     |
| `user_id`     | integer | 被删除用户 ID                    |
| `delete_type` | string  | 删除类型：`soft` 或 `hard`       |

#### 错误

| HTTP | 说明                                                                     |
| ---- | ------------------------------------------------------------------------ |
| 400  | `{"detail": "Cannot delete yourself"}` — 不可删除自身账号                 |
| 400  | `{"detail": "User has active tasks"}` — 用户存在进行中的任务，需先处理    |
| 401  | token 缺失、格式错误或已过期                                              |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin                      |
| 404  | `{"detail": "User not found"}` — 用户不存在                              |

### 业务规则

- 默认执行软删除（`is_active = false`），保留数据用于审计
- 硬删除需确认用户无关联的标注数据；若存在关联数据，返回 400 并提示
- admin 不可删除自己

---

## GET /api/v1/auth/users/{user_id}/stats

### 基本信息

- **功能：** 获取指定用户的标注统计数据（仅限 admin，用于管理员看板）
- **方法：** GET
- **URL：** `/api/v1/auth/users/{user_id}/stats`
- **权限：** 仅限 `admin`
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数         | 类型   | 必填 | 默认值 | 说明                                              |
| ------------ | ------ | ---- | ------ | ------------------------------------------------- |
| `start_date` | string | 否   | -      | 统计起始日期，ISO 8601 格式（如 `2026-03-01`）     |
| `end_date`   | string | 否   | -      | 统计截止日期，ISO 8601 格式（如 `2026-04-01`）     |

#### 请求头

| 键              | 类型   | 必填 | 说明                          |
| --------------- | ------ | ---- | ----------------------------- |
| `Authorization` | string | 是   | `Bearer <admin_access_token>` |

#### 路径参数

| 参数      | 类型    | 必填 | 说明        |
| --------- | ------- | ---- | ----------- |
| `user_id` | integer | 是   | 目标用户 ID |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "user_id": 1,
  "username": "john_doe",
  "role": "annotator",
  "total_tasks_completed": 150,
  "total_tasks_in_progress": 3,
  "total_tasks_reviewed": 0,
  "avg_completion_time_seconds": 180.5,
  "quality_scores": {
    "human_f1_avg": 0.92,
    "golden_match_accuracy": 0.88,
    "arbitration_pass_rate": 0.95
  },
  "points_total": 120,
  "points_earned_period": 45,
  "daily_output": [
    {"date": "2026-03-30", "count": 12},
    {"date": "2026-03-31", "count": 18},
    {"date": "2026-04-01", "count": 15}
  ]
}
```

| 字段                          | 类型    | 说明                                      |
| ----------------------------- | ------- | ----------------------------------------- |
| `user_id`                     | integer | 用户 ID                                   |
| `username`                    | string  | 用户名                                    |
| `role`                        | string  | 用户角色                                  |
| `total_tasks_completed`       | integer | 总完成任务数                               |
| `total_tasks_in_progress`     | integer | 当前进行中任务数                           |
| `total_tasks_reviewed`        | integer | 已审核任务数（auditor 角色相关）            |
| `avg_completion_time_seconds` | float   | 平均任务完成时间（秒）                     |
| `quality_scores`              | object  | 质量评估指标                               |
| `quality_scores.human_f1_avg` | float   | Human F1 平均值（标注员间一致性）           |
| `quality_scores.golden_match_accuracy` | float | 金标准匹配准确率                  |
| `quality_scores.arbitration_pass_rate` | float | 仲裁通过率                        |
| `points_total`                | integer | 总积分                                    |
| `points_earned_period`        | integer | 统计周期内获得的积分                       |
| `daily_output`                | array   | 每日标注产出，含 `date` 和 `count` 字段    |

#### 错误

| HTTP | 说明                                                |
| ---- | --------------------------------------------------- |
| 401  | token 缺失、格式错误或已过期                        |
| 403  | `{"detail": "Insufficient permissions"}` — 非 admin |
| 404  | `{"detail": "User not found"}` — 用户不存在         |
| 422  | 日期格式非法                                        |

---

## GET /api/v1/auth/me/stats

### 基本信息

- **功能：** 获取当前登录用户的个人标注统计数据（用于标注员看板和收益监控）
- **方法：** GET
- **URL：** `/api/v1/auth/me/stats`
- **权限：** 需要有效的 access_token
- **负责人：** @前端负责人 / @后端负责人

### 请求

#### 查询参数

| 参数         | 类型   | 必填 | 默认值 | 说明                                              |
| ------------ | ------ | ---- | ------ | ------------------------------------------------- |
| `start_date` | string | 否   | -      | 统计起始日期，ISO 8601 格式（如 `2026-03-01`）     |
| `end_date`   | string | 否   | -      | 统计截止日期，ISO 8601 格式（如 `2026-04-01`）     |

#### 请求头

| 键              | 类型   | 必填 | 说明                    |
| --------------- | ------ | ---- | ----------------------- |
| `Authorization` | string | 是   | `Bearer <access_token>` |

#### 请求体

无

### 响应

#### 成功（200）

```json
{
  "user_id": 1,
  "username": "john_doe",
  "role": "annotator",
  "total_tasks_completed": 150,
  "total_tasks_in_progress": 3,
  "avg_completion_time_seconds": 180.5,
  "quality_scores": {
    "human_f1_avg": 0.92,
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
    {"date": "2026-03-31", "count": 18},
    {"date": "2026-04-01", "count": 15}
  ]
}
```

| 字段                           | 类型    | 说明                                      |
| ------------------------------ | ------- | ----------------------------------------- |
| `user_id`                      | integer | 用户 ID                                   |
| `username`                     | string  | 用户名                                    |
| `role`                         | string  | 用户角色                                  |
| `total_tasks_completed`        | integer | 总完成任务数                               |
| `total_tasks_in_progress`      | integer | 当前进行中任务数                           |
| `avg_completion_time_seconds`  | float   | 平均任务完成时间（秒）                     |
| `quality_scores`               | object  | 质量评估指标                               |
| `quality_scores.human_f1_avg`  | float   | Human F1 平均值                            |
| `quality_scores.golden_match_accuracy` | float | 金标准匹配准确率                  |
| `quality_scores.arbitration_pass_rate` | float | 仲裁通过率                        |
| `points_total`                 | integer | 总积分                                    |
| `points_earned_period`         | integer | 统计周期内获得的积分                       |
| `earnings`                     | object  | 收益信息                                  |
| `earnings.total_earnings`      | float   | 累计收益金额                               |
| `earnings.period_earnings`     | float   | 统计周期内收益金额                         |
| `earnings.currency`            | string  | 货币类型                                  |
| `daily_output`                 | array   | 每日标注产出                               |

#### 错误

| HTTP | 说明                                     |
| ---- | ---------------------------------------- |
| 401  | token 缺失、格式错误或已过期              |
| 422  | 日期格式非法                              |

---

## 附录

### A. 用户角色说明

| 角色               | 说明                                                 | 可访问页面                 |
| ------------------ | ---------------------------------------------------- | -------------------------- |
| `admin`            | 管理员，拥有全部管理权限，可增删查改所有资源          | 管理员看板、所有页面        |
| `employer`         | 雇主/甲方，可创建项目、导入数据、查看数据看板         | 项目管理、数据看板          |
| `annotator`        | 标注员，可认领并完成标注任务、查看个人历史与积分       | 标注工作台、收益监控        |
| `auditor`          | 审核员，可进行仲裁和质量检查                          | 质检工作台                  |
| `senior_annotator` | 高级标注员，可执行标注并参与分歧仲裁                  | 标注工作台、仲裁工作台      |

### B. JWT Token 使用方式

登录成功后，将返回的 `access_token` 添加到后续请求的请求头：

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### C. JWT Token Payload 结构

**Access Token：**

```json
{
  "sub": "1",
  "role": "annotator",
  "type": "access",
  "exp": 1743638400,
  "iat": 1743552000
}
```

| 字段   | 说明                                       |
| ------ | ------------------------------------------ |
| `sub`  | 用户 ID（字符串）                          |
| `role` | 用户角色                                   |
| `type` | 令牌类型：`access` 或 `refresh`            |
| `exp`  | 过期时间（Unix 时间戳）                     |
| `iat`  | 签发时间（Unix 时间戳）                     |

**Refresh Token：**

```json
{
  "sub": "1",
  "type": "refresh",
  "exp": 1744156800,
  "iat": 1743552000
}
```

### D. 通用错误响应格式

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
      "loc": ["body", "email"],
      "msg": "value is not a valid email address",
      "type": "value_error"
    }
  ]
}
```

### E. 分页响应通用结构

所有列表接口均采用统一分页格式：

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "total_pages": 0
}
```

### F. 状态码速查

| HTTP | 含义                                |
| ---- | ----------------------------------- |
| 200  | 请求成功                            |
| 201  | 资源创建成功                        |
| 400  | 业务逻辑错误（重复、冲突等）        |
| 401  | 未认证或认证失败                    |
| 403  | 权限不足                            |
| 404  | 资源不存在                          |
| 422  | 请求参数校验失败                    |
| 429  | 请求过于频繁（限流）                |
| 500  | 服务器内部错误                      |

### G. 限流策略

| 接口           | 限制                     | 说明                           |
| -------------- | ------------------------ | ------------------------------ |
| `POST /login`  | 5 次/分钟/IP             | 防止暴力破解                    |
| `POST /register` | 3 次/分钟/IP           | 防止批量注册                    |
| `POST /refresh` | 10 次/分钟/用户         | 防止令牌滥用                    |
| 其他接口        | 60 次/分钟/用户          | 通用限流                        |

# 博客园 OpenAPI / PAT 接口参考

本 skill 使用两类端点，同一套 PAT 认证：

```http
Authorization: Bearer <PAT>
Authorization-Type: pat
Content-Type: application/json
```

- **A. `https://i.cnblogs.com/openapi/v1`** — 博客园官方文档公开的接口（发布博文、审核状态、企业额度）
- **B. `https://write.cnblogs.com/api`** — 博客园官方 VS Code 客户端（vscode-cnb）使用的接口（列表、读取、保存/更新、删除、分类）

> B 类接口不在官方公开 API 文档中，但它是官方客户端实际使用的协议，且同一 PAT 可用（2026-12-14 实测）。

---

## A. i.cnblogs.com/openapi/v1（公开文档）

官方文档：<https://www.cnblogs.com/cmt/articles/19246558>

### 发布博文

`POST https://i.cnblogs.com/openapi/v1/posts`

请求体（JSON，大小写不敏感；这里用官方 DTO 字段名）：

| 字段 | 必填 | 说明 |
|---|---|---|
| `Title` | 是 | 标题 |
| `Body` | 是 | 正文 |
| `PostType` | 否 | `BlogPost`（默认）或 `Article` |
| `Description` | 否 | 摘要 |
| `PostFormat` | 否 | `Markdown`（默认）或 `Html` |
| `Slug` | 否 | 友好地址名 |
| `IsPublished` | 否 | 是否发布，**默认 true**（本 skill 显式传 false 作草稿） |
| `IsAllowComments` | 否 | 默认 true |
| `IsAigc` | 否 | 官方 AI 生成标识，默认 false |
| `Categories` | 否 | 分类名称数组 |
| `Tags` | 否 | 标签数组 |

成功响应：

```json
{"value":{"postId":23972094,"postUrl":"https://www.cnblogs.com/timefiles/p/23972094"},"success":true,"message":""}
```

### 审核状态

`POST https://i.cnblogs.com/openapi/v1/posts/reviewStatus:check`

请求体：`{"PostId": 123}` 或 `{"Url": "https://www.cnblogs.com/you/p/123"}`

响应：`{"value":{"postId":...,"url":"...","reviewStatus":1,"description":"审核通过"},"success":true,"message":""}`

`reviewStatus`: `0` 待审核 / `1` 审核通过 / `2` 审核不通过

### 企业博客额度

`GET https://i.cnblogs.com/openapi/v1/corp/info`（普通博客返回 `success:false`：「未开通企业博客或额度已过期」）

---

## B. write.cnblogs.com/api（官方 vscode-cnb 客户端接口）

参考实现来源：博客园官方 `vscode-cnb` 客户端契约（社区整理脚本：AceDataCloud/Skills cnblogs）。

| 用途 | 方法与路径 |
|---|---|
| 新建模板 | `GET /posts/-1` → `{"blogPost": {...模板字段...}}` |
| 文章列表 | `GET /posts/list?t=1&p=1&s=<limit>` → `{"postList":[...]}` |
| 读取文章 | `GET /posts/<id>` → `{"blogPost": {...含 postBody 全文...}}` |
| 保存/更新 | `POST /posts`，body = 整篇 blogPost 对象（带 `id` 即更新） |
| 删除 | `DELETE /posts/<id>` → 204 |
| 分类 | `GET /v2/blog-category-types/1/categories` → `{"categories":[...{"categoryId":..,"title":..}...]}` |

`blogPost` 关键字段：`id`、`title`、`postBody`、`isMarkdown`、`isPublished`、`isDraft`、`isAigc`、`tags`、`categoryIds`、`postType`、`accessPermission`、`url`、`dateUpdated` 等。

### 更新流程（本 skill 的 `update`）

1. `GET /posts/<id>` 取整篇文章对象；
2. 改 `title` / `postBody` / `tags` / `categoryIds` / `isPublished` / `isDraft` / `isAigc` 等字段；
3. `POST /posts` 回写整篇对象；
4. 再次 `GET /posts/<id>` 回读验证。

> 更新必须显式指定 `--publish` 或 `--draft`，避免意外改变可见性。

### 实测记录（2026-12-14）

- 模板 / 列表 / 读取 / 分类：HTTP 200
- 通过 `POST https://i.cnblogs.com/openapi/v1/posts`（`IsPublished:false`）创建测试草稿成功
- 通过 `GET → 改 title/postBody → POST` 更新草稿成功并回读验证
- `DELETE /posts/<id>` 返回 204，再次读取 404，已清理测试草稿

---

## 与 MetaWeblog 通道的差异

| 项目 | MetaWeblog（官方 cnblogs-publish） | OpenAPI / PAT（本 skill） |
|---|---|---|
| 认证 | 用户名 + MetaWeblog 访问令牌 | PAT（Bearer） |
| 发布 | ✅ | ✅ |
| 更新 | ✅ | ✅（客户端接口） |
| 删除 | ✅ | ✅（客户端接口） |
| 图片上传 | ✅ `newMediaObject` | ❌ 无公开接口 |
| 审核状态 | ❌ | ✅ `reviewStatus:check` |
| 官方 AI 标识 | ❌（仅正文可见声明） | ✅ `IsAigc` |
| 分类 | 名称 | 发布用名称；更新用数字 `categoryIds` |
| 凭据 | 系统凭据库 service `cnblogs-publish` | 系统凭据库 service `cnblogs-openapi` |

## 限制

- 图片上传未接入：本地图片不会自动上传。
- `write.cnblogs.com/api` 属官方客户端私有契约，不在公开 API 文档内，可能随官方客户端更新变化。
- 分类名称与分类 ID 两套并存：`publish --categories` 传名称，`update --category-ids` 传数字。
- 公开文章可能进入审核；不要因公开页暂时 404 重复发布，用 `review` 查询状态。

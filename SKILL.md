---
name: cnblogs-openapi-publish
description: 博客园（cnblogs）OpenAPI / PAT 文章发布与维护。Use when 用户要把 Markdown 发布到博客园、更新/查询/删除博客园文章、查看分类或审核状态、配置或检查博客园 Personal Access Token（PAT）。用账号中心的 PAT（Bearer）访问博客园官方 OpenAPI 与官方客户端接口；支持发布新文、更新已有文章（显式公开/草稿）、列表、读取、分类、删除、审核状态与本地 HTML 预览。
whenToUse: 用户提到“发到博客园 / 发布到 cnblogs / 更新博客园文章 / 博客园草稿 / 博客园分类 / 博客园 PAT / 博客园 OpenAPI”等，或需要把本地 Markdown 文章发布到/更新到博客园。
metadata:
  category: publishing
---

# 博客园发布（OpenAPI / PAT）

本 skill 是官方 `cnblogs-publish`（MetaWeblog 通道）的替代实现，改用博客园账号中心的 **Personal Access Token（PAT）** 认证。适合 MetaWeblog 认证不可用（401）时使用，或需要更新/删除/列表/分类/官方 AI 标识等能力时使用。

以下命令均在 **skill 根目录**执行。Windows 上把 `python3` 换成 `python` 或 `py -3`。

## 与官方 cnblogs-publish 的能力对照

| 能力 | 官方 cnblogs-publish（MetaWeblog） | 本 skill（OpenAPI / PAT） |
|---|---|---|
| 认证 | 用户名 + MetaWeblog 访问令牌 | 账号中心 PAT（`Authorization: Bearer <PAT>` + `Authorization-Type: pat`） |
| 发布新文 | ✅ | ✅（`i.cnblogs.com/openapi/v1/posts`） |
| 更新文章 | ✅ | ✅（`write.cnblogs.com/api`：读取 → 修改 → 保存） |
| 删除 | ✅ | ✅ |
| 文章列表 / 读取正文 | ✅ | ✅（`list` / `get --body`） |
| 分类 | 用分类名称 | `publish` 用分类名称；`update` 用数字 categoryIds（`categories` 命令查） |
| 审核状态 | ❌ 无 | ✅ `review`（0 待审核 / 1 通过 / 2 不通过） |
| 官方 AI 标识 IsAigc | ❌ 未接入（只能在正文加可见声明） | ✅ `--aigc` 写官方 `IsAigc` 字段 |
| 图片上传 | ✅ | ❌ 未接入（无公开 PAT 上传接口） |
| 本地 HTML 预览 | ✅ `render` | ✅ `render`（复用官方 md2html） |
| 默认非公开 | ✅ | ✅（`publish` 默认 `IsPublished=false`） |
| 凭据存储 | 系统凭据库 | 系统凭据库（service `cnblogs-openapi`，account `credentials`） |

## 安全模型（不可妥协）

**PAT 是私密凭据**，只保存在操作系统凭据库（Windows 凭据管理器 / macOS Keychain / Linux Secret Service）：

- 绝不要让用户在聊天里提供 PAT；只能由用户本人在系统弹窗（`setup`）中输入；
- 不要用 curl/wget 直接把 PAT 放到命令行或历史里；所有 API 调用只走 `scripts/cnblogs.py`；
- 不要把 PAT 写进 Markdown、配置文件、环境变量或临时文件；
- 脚本输出与错误信息不打印 PAT；
- 若 PAT 可能已泄露：立即到 <https://account.cnblogs.com/settings/tokens> 删除并重新创建，再运行 `setup`。

## 首次配置

```bash
python scripts/cnblogs.py status      # 查看是否已保存 PAT（不显示内容）
python scripts/cnblogs.py setup       # 系统弹窗输入 PAT（隐藏输入）
python scripts/cnblogs.py check       # 验证 PAT 是否有效
```

- PAT 在 <https://account.cnblogs.com/settings/tokens>（账号中心 → 安全设置 → Access Tokens）创建；创建时**不需要勾选权限**（默认即可用）。
- `setup` 用原生系统对话框（Windows WinForms / macOS osascript / Linux zenity/Tk），输入不经过对话。
- 这里的 PAT 与「MetaWeblog 访问令牌」是两套不同的凭据，不能混用。

## 常用命令

| 目的 | 命令 |
|---|---|
| 发布（默认非公开草稿） | `python scripts/cnblogs.py publish post.md --title "文章标题"` |
| 公开发布（可能需审核） | `python scripts/cnblogs.py publish post.md --title "文章标题" --publish` |
| 发布时设置标签 / 分类名 / 摘要 / slug | `... --tags "a,b" --categories "随笔,后端" --description "摘要" --slug my-post` |
| 设置官方 AI 标识 | `... --aigc` |
| 只做预演，不发送 | `... --dry-run` |
| 更新文章（必须显式选可见性） | `python scripts/cnblogs.py update <postId> new.md --draft` 或 `--publish` |
| 只改标题（不改正文） | `python scripts/cnblogs.py update <postId> --title "新标题" --draft` |
| 更新时改标签 / 分类 ID | `... --tags "a,b" --category-ids "1604357,1604339"` |
| 最近文章 | `python scripts/cnblogs.py list --limit 10` |
| 读取文章详情 | `python scripts/cnblogs.py get <postId>`（加 `--body` 输出正文） |
| 分类列表 | `python scripts/cnblogs.py categories` |
| 审核状态 | `python scripts/cnblogs.py review <postId>` 或 `python scripts/cnblogs.py review --url "<文章URL>"` |
| 删除（必须先得到用户明确同意） | `python scripts/cnblogs.py delete <postId> --yes` |
| 本地 HTML 预览 | `python scripts/cnblogs.py render post.md [--out preview.html]` |

## 文章格式（frontmatter）

`publish` / `update` 支持在 Markdown 文件开头写简单 YAML frontmatter：

```yaml
---
title: 文章标题
tags: [.NET, AI]
categories: [随笔, 后端]
slug: my-post
summary: 摘要
format: markdown      # markdown | html
ai_generated: true    # -> IsAigc=true
publish: true         # 仅 publish 命令：true 等价于 --publish；默认 false（非公开）
---
```

- 命令行参数优先于 frontmatter；`publish` 默认 `IsPublished=false`（非公开草稿），加 `--publish` 或 frontmatter `publish: true` 才公开；
- **`update` 必须显式给 `--publish` 或 `--draft`**，不会悄悄改变原文的可见性；
- `publish` 的分类用**名称**（`--categories "随笔,后端"`）；`update` 的分类用**数字 ID**（`--category-ids "1604357,..."`，先用 `categories` 命令查）。两者不要混用；
- 标题优先级：命令行 `--title` > frontmatter `title` > 正文第一个 `#` 标题（仅在没有标题时？实际需要 title；无 title 会报错，请在文件里或 --title 给出）。

## 可见性与审核

- 默认**非公开**（`isPublished=false`，`isDraft=true`），不进入审核，可立即保存、不会公开显示；
- `--publish` 公开发布，**可能进入博客园人工审核**；审核期间公开页可能 404/不可见，**不要因为看不到就重复发布**；
- 用 `review <postId>` 查审核状态：`0` 待审核 / `1` 审核通过 / `2` 审核不通过；
- 用 `get <postId>` 回读标题/正文/可见性（草稿也可读），不要用浏览器抓公开页来验证。

## 输出与退出码

所有命令输出单个 JSON（不包含 PAT）：

- `publish`：`{"httpStatus":200,"response":{"value":{"postId":123,"postUrl":"https://www.cnblogs.com/timefiles/p/123"},"success":true,"message":""}}`
- `update`：`{"ok":true,"verified":true,"id":123,"title":"...","isPublished":false,"isDraft":true,"url":"..."}`（保存后回读校验）
- `list`：`{"posts":[{"id":...,"title":"...","isPublished":...,"isDraft":...,"isMarkdown":...,"url":"...","dateUpdated":"..."}]}`
- `get`：`{"id":...,"title":"...","url":"...","isPublished":...,"isDraft":...,"isMarkdown":...,"isAigc":...,"tags":[...],"categoryIds":[...],"dateUpdated":"..."}`（`--body` 时含 `postBody`）
- `review`：`{"httpStatus":200,"response":{"value":{"postId":...,"url":"...","reviewStatus":1,"description":"审核通过"},"success":true,"message":""}}`
- `check`：`{"ok":true,"httpStatus":200,"message":"PAT 认证有效"}`
- 失败：`{"ok":false,"error":"..."}` 或 HTTP 错误 JSON，退出码 1；`setup` 取消退出码 2。

## 限制与注意

- 本 skill 的**发布**走 `https://i.cnblogs.com/openapi/v1/posts`（官方文档公开的接口）。
- **更新 / 删除 / 列表 / 读取 / 分类**走 `https://write.cnblogs.com/api`——这是博客园官方 VS Code 客户端（vscode-cnb）使用的接口，同一套 PAT 认证，但**不在公开 API 文档中**，可能随官方客户端更新而变化。如遇 404/异常，请对照官方客户端实现检查。
- **图片上传未接入**：OpenAPI 没有公开的图片上传接口；本地图片不会自动上传，请使用已有 URL 的图片。
- 官方公开文档只列了：发布博文、审核状态查询、企业额度查询；本 skill 的其它能力來自官方客户端接口，已实测可用（2026-12-14）。
- 其它字段（postType、accessPermission 等）在更新时原样回写，不会改动。

更多接口细节见 `references/openapi.md`。

# cnblogs-openapi-publish

DeepSeek Harness (DSH) skill：用博客园账号中心的 **Personal Access Token（PAT）** 通过博客园 OpenAPI 与官方客户端接口发布、更新、查询、删除博客园文章。

这是官方 [cnblogs/cnblogs-skills](https://github.com/cnblogs/cnblogs-skills) 中 `cnblogs-publish`（MetaWeblog）skill 的替代版本：
适用于 MetaWeblog 认证不可用（401），或需要更新/删除/列表/分类/审核状态/官方 AI 标识等能力时。
弹窗、系统凭据库与 Markdown 渲染模块复用自官方 `cnblogs-publish` skill。

## 安装（DSH）

把整个目录放到用户的 skills 目录：

- Windows: `%USERPROFILE%\.dsh\skills\cnblogs-openapi-publish`
- macOS / Linux: `~/.dsh/skills/cnblogs-openapi-publish`

DSH 会自动发现该目录，无需重启。

## 首次配置

1. 打开 <https://account.cnblogs.com/settings/tokens>（账号中心 → 安全设置 → Access Tokens），创建一个 Personal Access Token（PAT）并复制（通常只显示一次）。
2. 在 skill 根目录执行：

```bash
python scripts/cnblogs.py setup     # 原生系统对话框输入 PAT（隐藏输入）
python scripts/cnblogs.py check     # 验证 PAT 是否有效
```

PAT 只保存在操作系统凭据库（service `cnblogs-openapi`），不会写入文件或进入对话。

## 常用命令

```bash
python scripts/cnblogs.py publish article.md --title "文章标题"                # 默认非公开草稿
python scripts/cnblogs.py publish article.md --title "文章标题" --publish       # 公开发布（可能审核）
python scripts/cnblogs.py update <postId> new.md --draft                       # 更新（必须显式 --publish 或 --draft）
python scripts/cnblogs.py update <postId> --title "新标题" --draft
python scripts/cnblogs.py list --limit 10
python scripts/cnblogs.py get <postId> --body
python scripts/cnblogs.py categories
python scripts/cnblogs.py review <postId>
python scripts/cnblogs.py delete <postId> --yes
python scripts/cnblogs.py render article.md --out preview.html
```

详细说明见 [SKILL.md](SKILL.md)，接口细节见 [references/openapi.md](references/openapi.md)。

## 能力与限制

- 发布：`https://i.cnblogs.com/openapi/v1/posts`（官方文档公开接口）
- 更新 / 删除 / 列表 / 读取 / 分类：`https://write.cnblogs.com/api`（官方 vscode-cnb 客户端使用，同一 PAT，未在公开文档中，可能随客户端更新变化）
- 审核状态：`reviewStatus:check`（0 待审核 / 1 通过 / 2 不通过）
- 官方 AI 标识：`--aigc`（IsAigc 字段）
- **不支持本地图片自动上传**（没有公开的 PAT 图片上传接口）
- 默认非公开；公开发布可能进入审核，不要因公开页 404 重复发布

## 凭据与安全

- PAT 只存系统凭据库（Windows Credential Manager / macOS Keychain / Linux Secret Service）
- 本仓库不包含任何凭据；`config.json`、`__pycache__/` 已在 `.gitignore` 中排除

## 致谢

基于博客园官方 [cnblogs/cnblogs-skills](https://github.com/cnblogs/cnblogs-skills) 的 `cnblogs-publish` skill 改编，复用其 `dialogs.py`、`secretstore.py`、`md2html.py` 模块。

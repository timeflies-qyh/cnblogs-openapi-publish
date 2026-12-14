#!/usr/bin/env python3
"""cnblogs OpenAPI (PAT) 发布 / 管理适配器（cnblogs-openapi-publish skill）。

认证：账号中心创建的 Personal Access Token（PAT）：
  Authorization: Bearer <PAT>
  Authorization-Type: pat

两套端点：
  - i.cnblogs.com/openapi/v1  官方文档公开的「发布 / 审核状态 / 企业额度」
  - write.cnblogs.com/api      官方 vscode-cnb 客户端使用的「列表 / 读取 / 保存(更新) / 删除 / 分类」

用法（在 skill 根目录）：
  python scripts/cnblogs.py status
  python scripts/cnblogs.py setup
  python scripts/cnblogs.py check
  python scripts/cnblogs.py publish article.md --title "标题" [--publish] [--tags "x,y"] [--categories "a,b"]
  python scripts/cnblogs.py review <postId>
  python scripts/cnblogs.py list --limit 10
  python scripts/cnblogs.py get <postId> [--body]
  python scripts/cnblogs.py categories
  python scripts/cnblogs.py update <postId> [article.md] (--publish | --draft) [--title T] [--tags "x,y"] [--category-ids "1,2"] [--dry-run]
  python scripts/cnblogs.py delete <postId> --yes
  python scripts/cnblogs.py render article.md [--out preview.html]

publish 默认 IsPublished=false（非公开草稿）；显式 --publish 才公开发布。
update 必须显式提供 --publish 或 --draft，不会悄悄改变文章的可见性。
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import secretstore
from dialogs import DialogError, ask_secret
import md2html

SERVICE = "cnblogs-openapi"
ACCOUNT = "credentials"
BASE = "https://i.cnblogs.com/openapi/v1"
WRITE_BASE = "https://write.cnblogs.com/api"
TIMEOUT = 60


def load_pat():
    try:
        pat = secretstore.secret_store_get(SERVICE, ACCOUNT)
    except Exception as exc:
        raise SystemExit("无法从系统凭据库读取 PAT：%s" % str(exc)[:200])
    if not pat:
        raise SystemExit("尚未配置 PAT（服务名 cnblogs-openapi）。")
    return pat.strip()


def _request(base, method, path, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/json",
        "Authorization": "Bearer " + load_pat(),
        "Authorization-Type": "pat",
        "Content-Type": "application/json",
        "User-Agent": "dsh-cnblogs-openapi",
    }
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace")
    except Exception as exc:
        return None, "%s: %s" % (type(exc).__name__, str(exc)[:200])


def api(method, path, payload=None):
    """i.cnblogs.com/openapi/v1 公开 OpenAPI。"""
    return _request(BASE, method, path, payload)


def api_write(method, path, payload=None):
    """write.cnblogs.com/api（官方 vscode-cnb 客户端使用的接口）。"""
    return _request(WRITE_BASE, method, path, payload)


def emit(status, raw):
    try:
        obj = json.loads(raw)
    except Exception:
        obj = None
    print(json.dumps({"httpStatus": status, "response": obj if obj is not None else raw[:800]}, ensure_ascii=False))
    return 0 if status == 200 and isinstance(obj, dict) and obj.get("success", True) else 1


def parse_frontmatter(text):
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    try:
        end = lines[1:].index("---") + 1
    except ValueError:
        return {}, text
    meta = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            meta[key] = [x.strip().strip('"').strip("'") for x in value[1:-1].split(",") if x.strip()]
        elif value.lower() in ("true", "false"):
            meta[key] = value.lower() == "true"
        else:
            meta[key] = value.strip('"').strip("'")
    body = "\n".join(lines[end + 1:]).lstrip("\n")
    return meta, body


def to_list(value):
    if isinstance(value, list):
        return value
    return [x.strip() for x in (value or "").split(",") if x.strip()]


def to_int_list(raw):
    return [int(x) for x in to_list(raw)]


def cmd_setup(args):
    try:
        token = ask_secret(
            "请输入在博客园账号中心创建的 Personal Access Token（PAT）。只写入本机系统凭据库，不会进入对话。",
            "博客园 OpenAPI Skill · PAT",
        )
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[:200]}, ensure_ascii=False))
        return 2
    try:
        secretstore.secret_store_set(SERVICE, ACCOUNT, token)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "保存失败: %s" % str(exc)[:200]}, ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, "saved": True, "service": SERVICE, "next": "运行 check 验证 PAT"}, ensure_ascii=False))
    return 0


def cmd_status(args):
    try:
        pat = secretstore.secret_store_get(SERVICE, ACCOUNT)
        present = bool(pat)
        err = None
    except Exception as exc:
        present = False
        err = str(exc)[:200]
    out = {"pat_present": present, "service": SERVICE, "backend": secretstore.secret_store_backend_name()}
    if err:
        out["error"] = err
    print(json.dumps(out, ensure_ascii=False))
    return 0 if present else 1


def cmd_check(args):
    status, raw = api_write("GET", "/posts/-1")
    ok = status == 200 and '"blogPost"' in raw
    msg = "PAT 认证有效" if ok else raw[:300]
    print(json.dumps({"ok": ok, "httpStatus": status, "message": msg}, ensure_ascii=False))
    return 0 if ok else 1


def cmd_render(args):
    text = Path(args.file).read_text(encoding="utf-8-sig")
    html = md2html.markdown_to_html(text)
    if args.out:
        Path(args.out).expanduser().write_text(html, encoding="utf-8")
        print(json.dumps({"ok": True, "out": args.out}, ensure_ascii=False))
    else:
        print(html, end="")
    return 0


def cmd_publish(args):
    text = Path(args.file).read_text(encoding="utf-8-sig")
    meta, body = parse_frontmatter(text)
    title = args.title or meta.get("title") or ""
    if not title:
        raise SystemExit("缺少标题：请用 --title 或 frontmatter 的 title")
    tags = to_list(args.tags) if args.tags else to_list(meta.get("tags"))
    categories = to_list(args.categories) if args.categories else to_list(meta.get("categories"))
    fmt = (args.format or meta.get("format") or "markdown").lower()
    publish = bool(args.publish or meta.get("publish") is True or meta.get("isPublished") is True)
    aigc = bool(args.aigc or meta.get("ai_generated") is True)
    payload = {
        "Title": title,
        "Body": body,
        "PostFormat": "Html" if fmt == "html" else "Markdown",
        "IsPublished": publish,
        "IsAllowComments": True,
        "IsAigc": aigc,
    }
    slug = args.slug or meta.get("slug")
    description = args.description or meta.get("summary") or meta.get("description")
    if slug:
        payload["Slug"] = slug
    if description:
        payload["Description"] = description
    if tags:
        payload["Tags"] = tags
    if categories:
        payload["Categories"] = categories
    if args.dry_run:
        print(json.dumps({"dryRun": True, "payload": payload}, ensure_ascii=False))
        return 0
    status, raw = api("POST", "/posts", payload)
    return emit(status, raw)


def cmd_review(args):
    if getattr(args, "url", None):
        payload = {"Url": args.url}
    elif getattr(args, "post_id", None):
        payload = {"PostId": int(args.post_id)}
    else:
        raise SystemExit("请提供 PostId 或 --url")
    status, raw = api("POST", "/posts/reviewStatus:check", payload)
    return emit(status, raw)


def _get_post(post_id):
    status, raw = api_write("GET", "/posts/%d" % int(post_id))
    if status != 200:
        raise SystemExit("读取文章失败 HTTP %s: %s" % (status, raw[:300]))
    obj = json.loads(raw)
    post = obj.get("blogPost") if isinstance(obj, dict) else None
    if not isinstance(post, dict):
        raise SystemExit("文章数据格式异常")
    return post


def cmd_list(args):
    status, raw = api_write("GET", "/posts/list?t=1&p=1&s=%d" % args.limit)
    if status != 200:
        print(json.dumps({"httpStatus": status, "error": raw[:500]}, ensure_ascii=False))
        return 1
    obj = json.loads(raw)
    posts = obj.get("postList") or []
    out = []
    for p in posts:
        out.append({
            "id": p.get("id"),
            "title": p.get("title"),
            "isPublished": p.get("isPublished"),
            "isDraft": p.get("isDraft"),
            "isMarkdown": p.get("isMarkdown"),
            "url": p.get("url"),
            "dateUpdated": p.get("dateUpdated"),
        })
    print(json.dumps({"posts": out}, ensure_ascii=False, indent=1))
    return 0


def cmd_get(args):
    post = _get_post(args.post_id)
    summary = {k: post.get(k) for k in ("id", "title", "url", "isPublished", "isDraft", "isMarkdown",
                                         "isAigc", "tags", "categoryIds", "dateUpdated")}
    if args.body:
        summary["postBody"] = post.get("postBody")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


def cmd_categories(args):
    status, raw = api_write("GET", "/v2/blog-category-types/1/categories")
    if status != 200:
        print(json.dumps({"httpStatus": status, "error": raw[:500]}, ensure_ascii=False))
        return 1
    print(raw[:20000])
    return 0


def cmd_update(args):
    post = _get_post(args.post_id)
    meta = {}
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8-sig")
        meta, body = parse_frontmatter(text)
        post["postBody"] = body
        post["isMarkdown"] = True
    title = args.title or meta.get("title") or post.get("title")
    post["title"] = title
    if args.tags is not None:
        post["tags"] = to_list(args.tags)
    elif meta.get("tags"):
        post["tags"] = to_list(meta["tags"])
    if args.category_ids is not None:
        post["categoryIds"] = to_int_list(args.category_ids)
    if args.aigc:
        post["isAigc"] = True
    post["isPublished"] = bool(args.publish)
    post["isDraft"] = bool(args.draft)
    summary = {
        "id": post.get("id"),
        "title": title,
        "isPublished": post["isPublished"],
        "isDraft": post["isDraft"],
        "tags": post.get("tags"),
        "categoryIds": post.get("categoryIds"),
        "bodyLength": len(post.get("postBody") or ""),
    }
    if args.dry_run:
        print(json.dumps({"dryRun": True, "willSave": summary}, ensure_ascii=False))
        return 0
    status, raw = api_write("POST", "/posts", post)
    if status != 200:
        print(json.dumps({"httpStatus": status, "error": raw[:500]}, ensure_ascii=False))
        return 1
    # 回读验证
    check = _get_post(args.post_id)
    verified = (check.get("title") == title
                and check.get("isPublished") == post["isPublished"]
                and check.get("isDraft") == post["isDraft"])
    print(json.dumps({"ok": verified, "verified": verified,
                      "id": check.get("id"), "title": check.get("title"),
                      "isPublished": check.get("isPublished"), "isDraft": check.get("isDraft"),
                      "url": check.get("url"), "dateUpdated": check.get("dateUpdated")},
                     ensure_ascii=False))
    return 0 if verified else 1


def cmd_delete(args):
    if not args.yes:
        raise SystemExit("删除需要显式 --yes 确认")
    status, raw = api_write("DELETE", "/posts/%d" % int(args.post_id))
    if status in (200, 204):
        print(json.dumps({"ok": True, "deleted": args.post_id}, ensure_ascii=False))
        return 0
    print(json.dumps({"httpStatus": status, "error": raw[:500]}, ensure_ascii=False))
    return 1


def main():
    parser = argparse.ArgumentParser(description="博客园 OpenAPI (PAT) 适配器")
    sub = parser.add_subparsers(dest="cmd", required=True)

    st = sub.add_parser("status", help="查看 PAT 是否已保存在系统凭据库")
    st.set_defaults(func=cmd_status)

    se = sub.add_parser("setup", help="在系统对话框中录入 PAT")
    se.set_defaults(func=cmd_setup)

    ck = sub.add_parser("check", help="验证 PAT 是否有效")
    ck.set_defaults(func=cmd_check)

    rn = sub.add_parser("render", help="本地 Markdown→HTML 预览（不联网）")
    rn.add_argument("file")
    rn.add_argument("--out")
    rn.set_defaults(func=cmd_render)

    pub = sub.add_parser("publish", help="通过 OpenAPI 发布文章（默认非公开）")
    pub.add_argument("file")
    pub.add_argument("--title")
    pub.add_argument("--tags")
    pub.add_argument("--categories")
    pub.add_argument("--slug")
    pub.add_argument("--description")
    pub.add_argument("--format", choices=["markdown", "html"])
    pub.add_argument("--publish", action="store_true", help="公开发布（默认非公开草稿）")
    pub.add_argument("--draft", "--private", action="store_true", help="显式非公开（默认行为）")
    pub.add_argument("--aigc", action="store_true", help="设置官方 IsAigc 标识")
    pub.add_argument("--dry-run", action="store_true")
    pub.set_defaults(func=cmd_publish)

    rev = sub.add_parser("review", help="查询文章审核状态")
    rev.add_argument("post_id", nargs="?")
    rev.add_argument("--url")
    rev.set_defaults(func=cmd_review)

    ls = sub.add_parser("list", help="最近文章列表（write API）")
    ls.add_argument("--limit", type=int, default=10)
    ls.set_defaults(func=cmd_list)

    get = sub.add_parser("get", help="读取文章详情（write API）")
    get.add_argument("post_id")
    get.add_argument("--body", action="store_true", help="同时输出正文")
    get.set_defaults(func=cmd_get)

    cat = sub.add_parser("categories", help="分类列表（write API）")
    cat.set_defaults(func=cmd_categories)

    upd = sub.add_parser("update", help="更新已有文章（write API，需显式 --publish 或 --draft）")
    upd.add_argument("post_id")
    upd.add_argument("file", nargs="?")
    upd.add_argument("--title")
    upd.add_argument("--tags")
    upd.add_argument("--category-ids")
    vis = upd.add_mutually_exclusive_group(required=True)
    vis.add_argument("--publish", action="store_true")
    vis.add_argument("--draft", action="store_true")
    upd.add_argument("--aigc", action="store_true")
    upd.add_argument("--dry-run", action="store_true")
    upd.set_defaults(func=cmd_update)

    dele = sub.add_parser("delete", help="删除文章（write API）")
    dele.add_argument("post_id")
    dele.add_argument("--yes", action="store_true")
    dele.set_defaults(func=cmd_delete)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

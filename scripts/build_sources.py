#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从上游书单里筛出小说书源，清洗、校验后输出可直接导入「阅读」的 JSON。

每份书单同时产出一份全量文件和一份仅 HTTPS 子集（`*-https.json`），
供导入页按「全部 / 仅 HTTPS」切换。

用法:
    python scripts/build_sources.py                抓取、清洗、校验、生成导入页并同步 README 统计（按地址去重）
    python scripts/build_sources.py --check        只校验仓库已有文件，不联网
    python scripts/build_sources.py --dedupe-name  按 地址 + 名字 去重，保留同址不同名的条目

要求 Python 3.10+，只用标准库。
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "sources"
PAGE_DIR = ROOT / "import"
README_PATH = ROOT / "README.md"

# 文件名 → (上游书单地址, 展示名)
SOURCES = [
    (
        "yck-novel.json",
        "https://www.yck2026.fun/yuedu/shuyuans/json/id/1067.json",
        "YCK 书单（墨辰整理系列 7.1）",
    ),
    (
        "yiove-novel.json",
        "https://shuyuan-api.yiove.com/import/book-source-collection/"
        "f3f55c6e-723b-4055-b254-124c9d88c5cb",
        "Yiove 星辰整理书源合集",
    ),
]

# README 里被自动同步的统计区块标记
STATS_BEGIN = "<!-- STATS:BEGIN -->"
STATS_END = "<!-- STATS:END -->"

# 版本对照独立放在另一个仓库，导入页和 README 都指向它
LEGADO_REPO = "https://github.com/liufuyou/Legado"

FETCH_TIMEOUT = 90
FETCH_ATTEMPTS = 2

# manifest 每个文件条目必须具备的字段
REQUIRED_FILE_KEYS = (
    "name",
    "title",
    "upstream",
    "count",
    "bytes",
    "size",
    "sha256",
    "http_count",
    "upstream_count",
    "novel_count",
    "https",
)

# manifest 里每个 https 子集条目必须具备的字段
REQUIRED_HTTPS_KEYS = ("name", "count", "bytes", "size", "sha256")


def https_name(filename: str) -> str:
    """全量文件名 → 仅 HTTPS 子集文件名，如 yck-novel.json → yck-novel-https.json。"""
    return Path(filename).stem + "-https.json"


# ---------- 抓取 ----------

def fetch(url: str, attempts: int = FETCH_ATTEMPTS) -> list:
    """拉取上游书单，要求顶层是数组；网络抖动时重试一次。"""
    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            if not isinstance(data, list):
                raise ValueError(f"上游返回的 JSON 不是数组（{type(data).__name__}）")
            return data
        except Exception as exc:
            last = exc
            if attempt < attempts:
                print(f"  拉取失败（第 {attempt} 次）：{exc}，重试…", file=sys.stderr)
                time.sleep(2)
    raise RuntimeError(str(last)) from last


# ---------- 筛选 ----------

def is_novel(source: object) -> bool:
    # bookSourceType 0 是文本，1 听书、2 图片、3 文件、4 视频都不算小说
    if not isinstance(source, dict):
        return False
    if source.get("bookSourceType") != 0:
        return False
    return "小说" in str(source.get("bookSourceGroup") or "")


# ---------- 清洗 ----------

# 地址里只允许 ASCII 可见字符
URL_OK = re.compile(r"^[!-~]+$")
# URL 里不该出现的字符（引号、尖括号、空白等）
URL_BAD_CHARS = re.compile(r'["<>\\^`{|}\s]')
# 协议默认端口
DEFAULT_PORTS = {"http": ":80", "https": ":443"}
# 尾部残留的中文备注、全角标点与空白
TRAILING_JUNK = re.compile(r"[^\x21-\x7e]+$")


def normalize_url(value: str) -> str:
    """规范化 bookSourceUrl，只动与站点无关的部分。

    - 去掉 `#` 及其后的作者标记或残留，如 `##@遇知`、`#妍希`、`#yc1101`、尾随 `#`；
      以 `#/` 开头的 hash 路由视为地址的一部分，保留。
    - 去掉尾部的空白、中文备注与全角标点。
    - 去掉协议默认端口（http `:80`、https `:443`）。
    - 去掉尾部斜杠：上游常同时收录 `https://x.com/v2` 与 `https://x.com/v2/`，
      统一后才能在去重时合并成一条。
    """
    url = str(value or "").replace("＃", "#").strip()
    head, sep, tail = url.partition("#")
    if not (sep and tail.startswith("/")):
        url = head
    url = TRAILING_JUNK.sub("", url).strip()
    m = re.match(r"^(https?)://([^/:]+)(:\d+)?(.*)$", url, re.I)
    if m and m.group(3) and m.group(3) == DEFAULT_PORTS.get(m.group(1).lower()):
        url = f"{m.group(1)}://{m.group(2)}{m.group(4)}"
    return url.rstrip("/")


def normalize(source: dict) -> dict:
    """地址做规范化，其余字段原样保留。"""
    fixed = dict(source)
    fixed["bookSourceUrl"] = normalize_url(source.get("bookSourceUrl"))
    fixed["bookSourceName"] = str(source.get("bookSourceName") or "").strip()
    return fixed


def clean_reason(source: dict) -> str | None:
    """传入已规范化的条目，返回丢弃原因；None 表示留着。

    筛选（pick）与校验（validate）共用这一套判定，手改文件也走同一口径。
    """
    if source.get("enabled") is False:
        return "上游已禁用"

    name = str(source.get("bookSourceName") or "")
    url = str(source.get("bookSourceUrl") or "")

    if not name:
        return "没有书名"
    if not url.startswith(("http://", "https://")):
        return "地址不是网址"
    if not URL_OK.match(url) or URL_BAD_CHARS.search(url):
        return "地址含无法识别的字符"

    parsed = urllib.parse.urlparse(url)
    if "." not in parsed.netloc:
        return "地址没有域名"

    has_search_url = bool(str(source.get("searchUrl") or "").strip())
    has_explore_url = bool(str(source.get("exploreUrl") or "").strip())
    has_search_rule = bool(source.get("ruleSearch"))
    has_explore_rule = bool(source.get("ruleExplore"))
    if not has_search_url and not has_explore_url:
        return "搜索和发现都为空"
    if not ((has_search_url and has_search_rule) or (has_explore_url and has_explore_rule)):
        return "搜索或发现规则与地址不匹配"

    if not source.get("ruleToc"):
        return "缺少目录规则"
    if not source.get("ruleContent"):
        return "缺少正文规则"

    return None


def pick(sources: list, dedupe_url: bool = False) -> tuple[list, dict]:
    """筛选并清洗条目，结果按（名字, 地址）排序，保证每次输出顺序稳定。"""
    novel = [s for s in sources if is_novel(s)]
    kept: list = []
    dropped: dict[str, int] = {}
    seen: set = set()

    for source in novel:
        item = normalize(source)
        reason = clean_reason(item)
        if reason:
            dropped[reason] = dropped.get(reason, 0) + 1
            continue
        key = (
            item["bookSourceUrl"]
            if dedupe_url
            else (item["bookSourceUrl"], item["bookSourceName"])
        )
        if key in seen:
            dropped["整条重复"] = dropped.get("整条重复", 0) + 1
            continue
        seen.add(key)
        kept.append(item)

    kept.sort(key=lambda s: (s["bookSourceName"], s["bookSourceUrl"]))
    stats = {
        "upstream": len(sources),
        "novel": len(novel),
        "kept": len(kept),
        "dropped": dropped,
    }
    return kept, stats


# ---------- 校验 ----------

def validate(items: list, filename: str, dedupe_url: bool = False) -> list[str]:
    problems: list[str] = []
    if not items:
        return [f"{filename}: 没有条目"]

    seen: set = set()
    for i, s in enumerate(items):
        if not isinstance(s, dict):
            problems.append(f"{filename}[{i}]: 不是 JSON 对象")
            continue
        tag = f"{filename}[{i}] {s.get('bookSourceName', '?')}"
        if s.get("bookSourceType") != 0:
            problems.append(f"{tag}: bookSourceType 不是 0")
        if "小说" not in str(s.get("bookSourceGroup") or ""):
            problems.append(f"{tag}: 分组不含「小说」")

        reason = clean_reason(s)
        if reason:
            problems.append(f"{tag}: {reason}")

        url = str(s.get("bookSourceUrl") or "")
        norm_url = normalize_url(url)
        if norm_url != url:
            problems.append(f"{tag}: 地址未规范化")
        name = str(s.get("bookSourceName") or "")
        key = norm_url if dedupe_url else (norm_url, name)
        if key in seen:
            problems.append(f"{tag}: 条目重复")
        seen.add(key)

    return problems


def json_text(items: list) -> str:
    """一条书源占一行：整份仍是合法 JSON 数组，改一条只影响一行 diff。"""
    rows = [json.dumps(it, ensure_ascii=False, separators=(",", ":")) for it in items]
    return "[\n" + ",\n".join(rows) + "\n]\n"


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1048576:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1048576:.1f} MB"


def is_https(source: dict) -> bool:
    return str(source.get("bookSourceUrl") or "").startswith("https://")


def compute_summary(entries: list[dict], items_by_name: dict[str, list]) -> dict:
    """跨文件汇总统计，写进 manifest 的 summary：条数、去重后条数、体积与明文 HTTP 占比。"""
    all_items: list = []
    for entry in entries:
        all_items.extend(items_by_name.get(str(entry.get("name")), []))

    total = len(all_items)
    http_count = sum(
        1 for s in all_items if str(s.get("bookSourceUrl") or "").startswith("http://")
    )
    total_bytes = sum(int(e.get("bytes") or 0) for e in entries)
    unique_urls = {str(s.get("bookSourceUrl") or "") for s in all_items}
    unique_url = len(unique_urls)
    unique_http = sum(1 for u in unique_urls if u.startswith("http://"))
    unique_https = sum(1 for u in unique_urls if u.startswith("https://"))
    return {
        "files": len(entries),
        "count": total,
        "unique_url_name": len(
            {
                (str(s.get("bookSourceUrl") or ""), str(s.get("bookSourceName") or ""))
                for s in all_items
            }
        ),
        "unique_url": unique_url,
        "bytes": total_bytes,
        "size": human_size(total_bytes),
        "http_count": http_count,
        "https_count": total - http_count,
        "http_percent": round(http_count * 100 / total, 1) if total else 0.0,
        "unique_http": unique_http,
        "unique_https": unique_https,
        "unique_http_percent": round(unique_http * 100 / unique_url, 1) if unique_url else 0.0,
    }


# ---------- 导入页 ----------

PAGE_CSS = """
:root{color-scheme:light dark;--bd:#d8dee4;--fg:#1f2328;--dim:#59636e;--bg:#fff;--card:#f6f8fa;--acc:#1f6feb}
@media(prefers-color-scheme:dark){:root{--bd:#30363d;--fg:#e6edf3;--dim:#9198a1;--bg:#0d1117;--card:#161b22;--acc:#4493f8}}
*{box-sizing:border-box}
body{margin:0 auto;padding:24px 18px 60px;max-width:680px;background:var(--bg);color:var(--fg);
font:16px/1.7 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
h1{font-size:22px;margin:0 0 6px}
p.lead{color:var(--dim);margin:0 0 22px;font-size:14px}
.card{border:1px solid var(--bd);border-radius:12px;padding:18px;margin-bottom:16px;background:var(--card)}
.card h2{font-size:17px;margin:0 0 4px}
.meta{color:var(--dim);font-size:13px;margin:0 0 14px}
a.go{display:block;text-align:center;padding:13px;border-radius:9px;background:var(--acc);color:#fff;
text-decoration:none;font-weight:600}
a.go:active{opacity:.8}
.fallback{margin-top:12px;font-size:13px;color:var(--dim)}
.fallback p{margin:0}
.copy{margin-top:8px;padding:8px 12px;border:1px solid var(--bd);border-radius:7px;background:var(--bg);
color:var(--fg);font:inherit;font-size:13px;cursor:pointer}
.copy:active{opacity:.8}
code{display:block;margin-top:6px;padding:9px 10px;border:1px solid var(--bd);border-radius:7px;
background:var(--bg);font-size:12px;word-break:break-all;color:var(--fg)}
.note{margin-top:24px;font-size:13px;color:var(--dim)}
.note b{color:var(--fg)}
.note code{display:inline;margin:0;padding:1px 4px;font-size:12px}
.help{margin-top:20px;padding:14px 16px;border:1px solid var(--bd);border-left:4px solid var(--acc);
border-radius:10px;background:var(--card);color:var(--fg)}
.help-title{margin:0 0 6px;font-size:15px;font-weight:600}
.help-title span{margin-left:6px;font-size:13px;font-weight:400;color:var(--dim)}
.help ul{margin:0;padding-left:18px;font-size:14px}
.help li{margin:4px 0}
.help a{color:var(--acc)}
.help-alt{margin:8px 0 0;font-size:13px;color:var(--dim)}
.scope{display:flex;gap:8px;margin:0 0 10px}
.seg{flex:1;padding:9px 10px;border:1px solid var(--bd);border-radius:8px;background:var(--bg);color:var(--fg);
font:inherit;font-size:14px;cursor:pointer}
.seg.active{background:var(--acc);border-color:var(--acc);color:#fff;font-weight:600}
.seg:active{opacity:.85}
.hint{margin:0 0 18px;font-size:13px;color:var(--dim)}
.hint code{display:inline;margin:0;padding:0;border:0;background:none;font-size:12px;color:inherit}
[hidden]{display:none!important}
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def page_html(cards: list[dict], title: str, lead: str) -> str:
    blocks = []
    for c in cards:
        rel = esc(c["rel"])
        rel_https = esc(c["rel_https"])
        blocks.append(
            f'<div class="card">\n'
            f'  <h2>{esc(c["title"])}</h2>\n'
            f'  <p class="meta">'
            f'<span class="m-all">{esc(c["count"])} 条 · {esc(c["size"])} · 仅小说</span>'
            f'<span class="m-https" hidden>{esc(c["https_count"])} 条 · {esc(c["https_size"])} · 仅 HTTPS</span>'
            f'</p>\n'
            f'  <a class="go" href="#" data-all="{rel}" data-https="{rel_https}">一键导入「阅读」</a>\n'
            f'  <div class="fallback">\n'
            f'    <p>按钮没反应就复制下面这条，去 App 里网络导入：</p>\n'
            f'    <code data-all="{rel}" data-https="{rel_https}">{rel}</code>\n'
            f'    <button type="button" class="copy">复制地址</button>\n'
            f'  </div>\n'
            f'</div>'
        )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<style>{PAGE_CSS}</style>
</head>
<body>
<h1>{esc(title)}</h1>
<p class="lead">{esc(lead)}</p>
<div class="scope" role="group" aria-label="导入范围">
  <button type="button" class="seg active" data-scope="all" aria-pressed="true">全部（含 HTTP）</button>
  <button type="button" class="seg" data-scope="https" aria-pressed="false">仅 HTTPS</button>
</div>
<p class="hint">「仅 HTTPS」对本页列出的书源生效：只导入书源地址以 <code>https://</code> 开头的书源，地址以 <code>http://</code> 开头的会被跳过。被跳过的书源在「阅读」里也能正常用，只是安全性稍低。</p>
{"".join(blocks)}
<noscript><p class="note">当前浏览器禁用了脚本，上面显示的是全量版相对路径。请把本页地址里的
<code>import/xxx.html</code> 换成 <code>sources/xxx.json</code> 得到完整地址，
或直接复制 README 里给出的 raw 地址（含仅 HTTPS 版）。</p></noscript>
<div class="help" role="note">
  <p class="help-title">按钮点了没反应？<span>多半是这两种情况</span></p>
  <ul>
    <li><b>在微信 / QQ 里打开的：</b>点右上角「···」→「在浏览器打开」，再点一次。</li>
    <li><b>还没装「阅读」：</b>先去 <a href="{LEGADO_REPO}">Legado 仓库</a> 挑一个版本装好，再回来点。</li>
  </ul>
  <p class="help-alt">都不行的话，复制卡片里的书源地址，到 App 的「网络导入」粘贴。</p>
</div>
<script>
{PAGE_JS}
</script>
</body>
</html>
"""


PAGE_JS = """
// 深链 src 必须写完整地址，按当前页面位置实时算，页面部署到哪都能用
(function () {
  var q = location.search;
  var scope = 'all';

  function abs(rel) {
    var u = new URL(rel, document.baseURI);
    if (q && !u.search) u.search = q;
    return u.href;
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-1000px';
      document.body.appendChild(ta);
      ta.select();
      try {
        if (document.execCommand('copy')) resolve();
        else reject(new Error('copy failed'));
      } catch (err) {
        reject(err);
      }
      document.body.removeChild(ta);
    });
  }

  function apply() {
    document.querySelectorAll('[data-all]').forEach(function (el) {
      var href = abs(el.dataset[scope]);
      if (el.tagName === 'A') {
        el.href = 'legado://import/bookSource?src=' + encodeURIComponent(href);
      } else {
        el.textContent = href;
      }
    });
    document.querySelectorAll('.m-all').forEach(function (el) {
      el.hidden = scope !== 'all';
    });
    document.querySelectorAll('.m-https').forEach(function (el) {
      el.hidden = scope !== 'https';
    });
    document.querySelectorAll('button.seg').forEach(function (btn) {
      var on = btn.dataset.scope === scope;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  document.querySelectorAll('button.seg').forEach(function (btn) {
    btn.addEventListener('click', function () {
      scope = btn.dataset.scope;
      apply();
    });
  });

  apply();

  document.querySelectorAll('button.copy').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var code = btn.parentNode.querySelector('code');
      if (!code) return;
      copyText(code.textContent).then(function () {
        btn.textContent = '已复制';
        setTimeout(function () { btn.textContent = '复制地址'; }, 1500);
      }, function () {
        btn.textContent = '复制失败，请长按选中';
        setTimeout(function () { btn.textContent = '复制地址'; }, 2500);
      });
    });
  });
})();
"""


def render_pages(manifest: dict) -> dict[Path, str]:
    """按 manifest 生成全部导入页，返回 路径 → 内容。"""
    cards = []
    for item in manifest["files"]:
        h = item["https"]
        cards.append(
            {
                "title": item["title"],
                "count": item["count"],
                "size": item["size"],
                "https_count": h["count"],
                "https_size": h["size"],
                # 相对页面本身的路径：import/xxx.html 与 sources/ 同级，发布时也保持同一结构
                "rel": f"../sources/{item['name']}",
                "rel_https": f"../sources/{h['name']}",
            }
        )

    pages: dict[Path, str] = {
        # 总入口：两份都列出来
        PAGE_DIR / "index.html": page_html(
            cards,
            "阅读（Legado）小说书源",
            "先选导入范围，再点「一键导入」；两份各自独立，想全要就点两次。",
        )
    }
    # 每份再单独一个页面，互不共用
    for card, item in zip(cards, manifest["files"]):
        name = str(item["name"]).replace(".json", "")
        pages[PAGE_DIR / f"{name}.html"] = page_html(
            [card], card["title"], "这一页只有这一份书源；先选导入范围，再点导入。"
        )
    return pages


# ---------- README 统计同步 ----------

def stats_line(manifest: dict) -> str:
    s = manifest["summary"]
    counts = " + ".join(str(item["count"]) for item in manifest["files"])
    return (
        f"**数据生成 {manifest['generated']}** ｜ {s['files']} 份书源 ｜ "
        f"小说书源 {counts} 条 ｜ 按地址去重后 {s['unique_url']} 条"
        f"（HTTPS {s['unique_https']} · 明文 `http://` {s['unique_http']}，"
        f"{s['unique_http_percent']:.1f}%）｜ 合计 {s['size']}"
    )


def update_readme_text(text: str, manifest: dict) -> str:
    """把 README 的统计区块、各书单标题里的条数同步成 manifest 的值。"""
    if STATS_BEGIN not in text or STATS_END not in text:
        raise ValueError(f"缺少统计区块标记 {STATS_BEGIN} / {STATS_END}")

    block_re = re.compile(
        re.escape(STATS_BEGIN) + r".*?" + re.escape(STATS_END), re.S
    )
    block = f"{STATS_BEGIN}\n{stats_line(manifest)}\n{STATS_END}"
    text, replaced = block_re.subn(lambda _m: block, text, count=1)
    if replaced != 1:
        raise ValueError("统计区块标记不成对")

    for item in manifest["files"]:
        title_re = re.compile(
            r"^### " + re.escape(str(item["title"])) + r"[^\n]*?· \d+ 条$", re.M
        )
        text, n = title_re.subn(
            lambda m, item=item: re.sub(
                r"· \d+ 条$", f"· {item['count']} 条", m.group(0)
            ),
            text,
        )
        if n == 0:
            raise ValueError(f"找不到书单标题「{item['title']}」的「### … · N 条」行")

        h_name = re.escape(str(item["https"]["name"]))
        https_re = re.compile(
            r"^只要 HTTPS 的（\d+ 条）：(.*" + h_name + r".*)$", re.M
        )
        text, n = https_re.subn(
            lambda m, count=item["https"]["count"]: f"只要 HTTPS 的（{count} 条）：{m.group(1)}",
            text,
        )
        if n == 0:
            raise ValueError(
                f"找不到「只要 HTTPS 的（N 条）：…{item['https']['name']}…」行"
            )
    return text


# ---------- 落盘 ----------

def write_atomic(files: dict[Path, str]) -> None:
    """先全部写临时文件，再逐个替换，避免失败时留下写了一半的产物。"""
    temps: list[tuple[Path, Path]] = []
    try:
        for path, text in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(text, encoding="utf-8", newline="\n")
            temps.append((tmp, path))
        for tmp, path in temps:
            os.replace(tmp, path)
    finally:
        for tmp, _ in temps:
            if tmp.exists():
                tmp.unlink()


# ---------- 校验模式 ----------

def check_repo() -> list[str]:
    """校验仓库里的书源文件、manifest、导入页与 README 统计是否互相一致。"""
    problems: list[str] = []
    manifest_path = OUT_DIR / "manifest.json"
    if not manifest_path.is_file():
        return ["找不到 sources/manifest.json，先跑一次不带 --check 的生成。"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"sources/manifest.json 解析失败：{exc}"]

    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        return ["sources/manifest.json 结构不对：缺少 files 列表"]
    if not manifest["files"]:
        return ["sources/manifest.json 结构不对：files 为空"]
    if manifest.get("dedupe") not in ("url", "url+name"):
        problems.append("sources/manifest.json 的 dedupe 取值不对")
    if not manifest.get("generated") or not manifest.get("summary"):
        problems.append("sources/manifest.json 缺少 generated 或 summary")
    for item in manifest["files"]:
        if not isinstance(item, dict):
            problems.append("sources/manifest.json 的 files 条目必须是对象")
            return problems
        missing = [k for k in REQUIRED_FILE_KEYS if k not in item]
        if missing:
            problems.append(f"manifest 条目 {item.get('name', '?')} 缺少字段：{', '.join(missing)}")
        elif not isinstance(item.get("https"), dict):
            problems.append(f"manifest 条目 {item.get('name', '?')}: https 必须是对象")
        else:
            h_missing = [k for k in REQUIRED_HTTPS_KEYS if k not in item["https"]]
            if h_missing:
                problems.append(
                    f"manifest 条目 {item.get('name', '?')} 的 https 缺少字段：{', '.join(h_missing)}"
                )
    if problems:
        return problems

    dedupe_url = manifest["dedupe"] == "url"
    items_by_name: dict[str, list] = {}
    for item in manifest["files"]:
        name = str(item["name"])
        path = OUT_DIR / name
        if not path.is_file():
            problems.append(f"{name}: 文件不存在")
            continue
        raw = path.read_bytes()
        if item["bytes"] != len(raw):
            problems.append(
                f"{name}: 字节数不一致（manifest {item['bytes']}，实际 {len(raw)}）"
            )
        actual_sha = hashlib.sha256(raw).hexdigest()
        if item["sha256"] != actual_sha:
            problems.append(f"{name}: sha256 与 manifest 不一致")
        try:
            items = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(f"{name}: JSON 解析失败：{exc}")
            continue
        if not isinstance(items, list):
            problems.append(f"{name}: 顶层不是数组")
            continue
        if item["count"] != len(items):
            problems.append(
                f"{name}: 条数不一致（manifest {item['count']}，实际 {len(items)}）"
            )
        http_count = sum(
            1 for s in items if isinstance(s, dict)
            and str(s.get("bookSourceUrl") or "").startswith("http://")
        )
        if item["http_count"] != http_count:
            problems.append(
                f"{name}: http_count 不一致（manifest {item['http_count']}，实际 {http_count}）"
            )
        if item["size"] != human_size(len(raw)):
            problems.append(f"{name}: size 字段与实际体积不一致")
        problems += validate(items, name, dedupe_url)

        h = item["https"]
        h_name = str(h["name"])
        expected_https = [s for s in items if isinstance(s, dict) and is_https(s)]
        if h_name == name:
            problems.append(f"{name}: https 子集不能与全量文件同名")
        else:
            h_path = OUT_DIR / h_name
            if not h_path.is_file():
                problems.append(f"{h_name}: 文件不存在")
            else:
                h_raw = h_path.read_bytes()
                if h["bytes"] != len(h_raw):
                    problems.append(
                        f"{h_name}: 字节数不一致（manifest {h['bytes']}，实际 {len(h_raw)}）"
                    )
                if h["sha256"] != hashlib.sha256(h_raw).hexdigest():
                    problems.append(f"{h_name}: sha256 与 manifest 不一致")
                if h["size"] != human_size(len(h_raw)):
                    problems.append(f"{h_name}: size 字段与实际体积不一致")
                try:
                    h_items = json.loads(h_raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    problems.append(f"{h_name}: JSON 解析失败：{exc}")
                else:
                    if not isinstance(h_items, list):
                        problems.append(f"{h_name}: 顶层不是数组")
                    else:
                        if h["count"] != len(h_items):
                            problems.append(
                                f"{h_name}: 条数不一致（manifest {h['count']}，实际 {len(h_items)}）"
                            )
                        if h_items != expected_https:
                            problems.append(
                                f"{h_name}: 内容与 {name} 里的 HTTPS 条目不一致，重新跑一次生成"
                            )
                        problems += validate(h_items, h_name, dedupe_url)
        items_by_name[name] = items

    if len(items_by_name) == len(manifest["files"]):
        expected_summary = compute_summary(manifest["files"], items_by_name)
        if manifest["summary"] != expected_summary:
            problems.append(
                "sources/manifest.json 的 summary 与实际文件不一致，重新跑一次生成"
            )

    expected_pages = render_pages(manifest)
    for path, text in expected_pages.items():
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            problems.append(f"{rel}: 导入页不存在")
        elif path.read_text(encoding="utf-8") != text:
            problems.append(f"{rel}: 与 manifest 不一致，重新跑一次生成")
    if PAGE_DIR.is_dir():
        for path in sorted(PAGE_DIR.glob("*.html")):
            if path not in expected_pages:
                problems.append(
                    f"{path.relative_to(ROOT).as_posix()}: 多余的导入页，manifest 里没有对应书单"
                )

    if not README_PATH.is_file():
        problems.append("README.md 不存在")
    else:
        try:
            current = README_PATH.read_text(encoding="utf-8")
            expected = update_readme_text(current, manifest)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            problems.append(f"README.md: {exc}")
        else:
            if expected != current:
                problems.append(
                    "README.md 的统计区块或书单条数与 manifest 不一致，跑一次生成"
                )

    return problems


# ---------- 主流程 ----------

def build(dedupe_url: bool = True) -> int:
    fetched = []
    for filename, url, title in SOURCES:
        try:
            raw = fetch(url)
        except Exception as exc:
            print(f"{filename}: 拉取失败 — {exc}", file=sys.stderr)
            return 1

        kept, stats = pick(raw, dedupe_url)
        problems = validate(kept, filename, dedupe_url)
        if problems:
            print(f"{filename}: 校验失败，{len(problems)} 处问题")
            for p in problems[:10]:
                print(f"  - {p}")
            return 1
        fetched.append((filename, url, title, kept, stats))

    # 全部拉取并校验通过后才落盘，避免只更新了一半文件
    manifest: dict = {
        "generated": date.today().isoformat(),
        "dedupe": "url" if dedupe_url else "url+name",
        "files": [],
    }
    outputs: dict[Path, str] = {}
    items_by_name: dict[str, list] = {}

    for filename, url, title, kept, stats in fetched:
        text = json_text(kept)
        data = text.encode("utf-8")
        size = len(data)
        http_count = sum(
            1 for s in kept if str(s.get("bookSourceUrl") or "").startswith("http://")
        )

        https_file = https_name(filename)
        https_items = [s for s in kept if is_https(s)]
        https_text = json_text(https_items)
        https_data = https_text.encode("utf-8")
        problems = validate(https_items, https_file, dedupe_url)
        if problems:
            print(f"{https_file}: 校验失败，{len(problems)} 处问题")
            for p in problems[:10]:
                print(f"  - {p}")
            return 1

        outputs[OUT_DIR / filename] = text
        outputs[OUT_DIR / https_file] = https_text
        items_by_name[filename] = kept
        manifest["files"].append(
            {
                "name": filename,
                "title": title,
                "upstream": url,
                "count": len(kept),
                "bytes": size,
                "size": human_size(size),
                "sha256": hashlib.sha256(data).hexdigest(),
                "http_count": http_count,
                "upstream_count": stats["upstream"],
                "novel_count": stats["novel"],
                "https": {
                    "name": https_file,
                    "count": len(https_items),
                    "bytes": len(https_data),
                    "size": human_size(len(https_data)),
                    "sha256": hashlib.sha256(https_data).hexdigest(),
                },
            }
        )

        dropped = "、".join(f"{k} {v}" for k, v in stats["dropped"].items()) or "无"
        print(
            f"{filename}: 上游 {stats['upstream']} → 小说 {stats['novel']} "
            f"→ 清洗后 {stats['kept']}（丢弃：{dropped}）；"
            f"{https_file}: {len(https_items)} 条仅 HTTPS"
        )

    manifest["summary"] = compute_summary(manifest["files"], items_by_name)
    outputs[OUT_DIR / "manifest.json"] = (
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    pages = render_pages(manifest)
    outputs.update(pages)

    try:
        readme_now = README_PATH.read_text(encoding="utf-8")
        readme_new = update_readme_text(readme_now, manifest)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"README.md 同步失败 — {exc}", file=sys.stderr)
        return 1
    if readme_new != readme_now:
        outputs[README_PATH] = readme_new

    try:
        write_atomic(outputs)
    except OSError as exc:
        print(f"写入失败 — {exc}", file=sys.stderr)
        return 1

    print(f"已生成 sources/manifest.json 与 import/ 下 {len(pages)} 个页面")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="筛选、清洗并生成阅读（Legado）小说书源"
    )
    parser.add_argument(
        "--check", action="store_true", help="只校验仓库已有文件，不联网"
    )
    parser.add_argument(
        "--dedupe-name",
        action="store_true",
        help="按 地址 + 名字 去重，保留同址不同名的条目（默认按地址去重）",
    )
    parser.add_argument(
        "--dedupe-url",
        action="store_true",
        help="按地址去重（默认行为，保留该参数只为兼容旧命令）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        args = parse_args(list(sys.argv[1:] if argv is None else argv))
    except SystemExit as exc:  # argparse 遇到 --help 或错误参数时会抛 SystemExit
        return int(exc.code or 0)

    if args.check:
        problems = check_repo()
        if problems:
            print("校验失败：")
            for p in problems[:30]:
                print(f"  - {p}")
            if len(problems) > 30:
                print(f"  … 另有 {len(problems) - 30} 条未列出")
            return 1
        print("校验通过：书源文件、manifest、导入页与 README 统计一致")
        return 0

    OUT_DIR.mkdir(exist_ok=True)
    return build(not args.dedupe_name)


if __name__ == "__main__":
    sys.exit(main())

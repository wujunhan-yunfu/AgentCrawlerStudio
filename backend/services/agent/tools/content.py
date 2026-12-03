"""已保存内容查看工具: 分块读取(read_content)与关键词检索(search_content)。

save_content / save_page 的完整内容只落盘, 不进入 Agent 上下文; Agent 需要查看时:
- read_content: 按行窗口(offset/limit)分批读取, 控制单次进入上下文的体量;
- search_content: 在指定文件中检索关键词, 返回匹配行及周边切片,
  优先用于在大 JSON/JSONL/HTML 中定位字段, 避免整文件读取浪费 token。
"""

from __future__ import annotations

import asyncio

from langchain_core.tools import tool

from ..core.fs import agent_normalize_path, agent_real_path

_DEFAULT_READ_LINES = 200
_MAX_READ_LINES = 2000
_MAX_READ_CHARS = 30_000
_DEFAULT_CONTEXT_LINES = 2
_MAX_CONTEXT_LINES = 10
_DEFAULT_MAX_MATCHES = 20
_MAX_MAX_MATCHES = 50
_MAX_LINE_CHARS = 600
_MAX_CONTEXT_LINE_CHARS = 300


def _load_text(path: str) -> tuple[str | None, str, str]:
    """读取虚拟路径对应的文本文件, 返回 (text, virtual_path, error)。"""
    raw = str(path or "").strip()
    if not raw:
        return None, "", "path 不能为空"
    vpath = agent_normalize_path(raw)
    if not vpath.startswith("/"):
        vpath = "/" + vpath
    try:
        real = agent_real_path(vpath)
    except Exception as exc:  # noqa: BLE001
        return None, vpath, f"路径无效: {exc}"
    if not real.exists():
        return None, vpath, f"文件不存在: {vpath}"
    if real.is_dir():
        return None, vpath, f"{vpath} 是目录, 请用 ls 查看其中的文件"
    try:
        data = real.read_bytes()
    except Exception as exc:  # noqa: BLE001
        return None, vpath, f"读取失败: {exc}"
    try:
        return data.decode("utf-8"), vpath, ""
    except UnicodeDecodeError:
        return (
            None,
            vpath,
            f"{vpath} 不是 UTF-8 文本(可能是图片/二进制, {len(data)} 字节), 不支持文本读取",
        )


def _trim_line(line: str, limit: int = _MAX_LINE_CHARS) -> str:
    if len(line) <= limit:
        return line
    return line[:limit] + f"…[本行共 {len(line)} 字符, 已截断]"


def _trim_around(line: str, query: str, ignore_case: bool) -> str:
    """把超长匹配行截成查询词附近的字符切片。"""
    if len(line) <= _MAX_LINE_CHARS:
        return line
    pos = line.casefold().find(query.casefold()) if ignore_case else line.find(query)
    if pos < 0:
        return _trim_line(line)
    half = _MAX_LINE_CHARS // 2
    start = max(0, pos - half)
    end = min(len(line), pos + half)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(line) else ""
    return f"{prefix}{line[start:end]}{suffix}[本行共 {len(line)} 字符]"


def build_content_tools() -> list:
    """已保存内容查看工具集。"""

    @tool
    async def read_content(path: str, offset: int = 0, limit: int = _DEFAULT_READ_LINES) -> str:
        """分批读取已保存文件的内容(按行窗口), 不要一次性读取整个大文件。

        save_content / save_page 保存的是全量数据, 完整内容只落盘、不进入上下文;
        本工具只把指定行窗口返回给你, 用于按需查看。
        优先用 search_content 定位关键词, 再用本工具读取附近片段; 需要更大范围时
        递增 offset 继续读取, 单次 limit 建议保持 100~200 行以节约 token。
        Args:
            path: 文件虚拟路径(如 /saved/content_ab12.json), 支持真实 tmp 路径自动归一。
            offset: 起始行偏移, 0 表示文件第 1 行(0-indexed)。
            limit: 本次最多读取的行数(默认 200, 最大 2000)。
        Returns:
            带行号的文本片段与翻页提示; 失败返回错误说明。
        """
        text, vpath, err = await asyncio.to_thread(_load_text, path)
        if text is None:
            return err
        lines = text.splitlines()
        total = len(lines)
        if total == 0:
            return f"{vpath} 是空文件"
        off = max(0, int(offset or 0))
        if off >= total:
            return f"offset={off} 超出文件行数({vpath} 共 {total} 行)"
        size = int(limit or _DEFAULT_READ_LINES)
        if size <= 0:
            size = _DEFAULT_READ_LINES
        size = min(size, _MAX_READ_LINES)
        window = lines[off:off + size]
        body = "\n".join(
            f"{lineno:>6} | {line}"
            for lineno, line in enumerate(window, start=off + 1)
        )
        if len(body) > _MAX_READ_CHARS:
            body = (
                body[:_MAX_READ_CHARS]
                + "\n...[本次读取超过字符上限, 已截断: 请减小 limit 或改用 search_content]"
            )
        end = off + len(window)
        header = f"{vpath} 第 {off + 1}-{end} 行(共 {total} 行):"
        if end < total:
            footer = f"\n[继续读取: offset={end}, limit={size}]"
        else:
            footer = "\n[已到文件末尾]"
        return f"{header}\n{body}{footer}"

    @tool
    async def search_content(
        path: str,
        query: str,
        context_lines: int = _DEFAULT_CONTEXT_LINES,
        max_matches: int = _DEFAULT_MAX_MATCHES,
        ignore_case: bool = False,
    ) -> str:
        """在指定已保存文件中检索关键词, 返回匹配行及周边上下文切片。

        适合在较大的 JSON / JSONL / HTML / 文本里定位字段或数据, 比整文件读取更省
        token。先用本工具找到位置, 再用 read_content(offset, limit) 读取更大上下文。
        Args:
            path: 文件虚拟路径(如 /saved/content_ab12.json)。
            query: 要检索的关键词(按字面文本匹配, 不是正则)。
            context_lines: 每个匹配行前后附带的上下文行数(默认 2, 最大 10)。
            max_matches: 最多返回的匹配处数(默认 20, 最大 50)。
            ignore_case: 是否忽略大小写。
        Returns:
            匹配位置、行号与上下文切片; 无匹配或失败时返回说明。
        """
        keyword = str(query or "")
        if not keyword:
            return "query 不能为空"
        text, vpath, err = await asyncio.to_thread(_load_text, path)
        if text is None:
            return err
        lines = text.splitlines()
        total = len(lines)
        ctx = max(0, min(int(context_lines or 0), _MAX_CONTEXT_LINES))
        cap = max(1, min(int(max_matches or _DEFAULT_MAX_MATCHES), _MAX_MAX_MATCHES))
        needle = keyword.casefold() if ignore_case else keyword
        matches = [
            i
            for i, line in enumerate(lines)
            if needle in (line.casefold() if ignore_case else line)
        ]
        if not matches:
            return f"未在 {vpath} 中找到 {keyword!r}(共 {total} 行)"
        # 只取前 cap 处匹配, 合并相邻/重叠的上下文窗口, 避免重复内容浪费 token。
        ranges: list[list[int]] = []
        for idx in matches[:cap]:
            start = max(0, idx - ctx)
            end = min(total, idx + ctx + 1)
            if ranges and start <= ranges[-1][1]:
                ranges[-1][1] = max(ranges[-1][1], end)
            else:
                ranges.append([start, end])
        matched_set = set(matches[:cap])
        chunks: list[str] = []
        for start, end in ranges:
            block: list[str] = []
            for i in range(start, end):
                line = (
                    _trim_around(lines[i], keyword, ignore_case)
                    if i in matched_set
                    else _trim_line(lines[i], _MAX_CONTEXT_LINE_CHARS)
                )
                mark = ">" if i in matched_set else " "
                block.append(f"{mark}{i + 1:>6} | {line}")
            chunks.append("\n".join(block))
        shown = min(len(matches), cap)
        header = (
            f"在 {vpath} 中找到 {len(matches)} 处匹配, 显示前 {shown} 处"
            f"(上下文 {ctx} 行):"
        )
        footer = ""
        if len(matches) > shown:
            footer = (
                f"\n[仅显示前 {shown} 处; 可缩小 query 或增大 max_matches(最大 "
                f"{_MAX_MAX_MATCHES})]"
            )
        return f"{header}\n" + "\n---\n".join(chunks) + footer

    return [read_content, search_content]

"""受限代码执行环境: 除 save_content / save_page 外禁止一切文件读写。

在 exec 用户爬虫脚本前, 用受限 builtins 替换内置环境:
- 移除 open 内建函数;
- 守卫 __import__, 禁止导入一切可用于文件读写/系统访问的模块
  (os / pathlib / shutil / subprocess / io / tempfile / glob / builtins / importlib / ...);
- 显式注入受限 builtins 字典, 避免用户代码经 __builtins__ 取回真实内建;
- 执行前用 AST 静态检查直接拒绝 importlib / open 等禁用能力, 给出明确报错。

文件读写只允许通过注入的 save_content / save_page 完成。
"""

from __future__ import annotations

import ast
import builtins as _real_builtins
from typing import Any

# 禁止导入的模块: 文件读写 / 系统访问 / 逃逸通道
_BLOCKED_MODULES = frozenset({
    "os", "pathlib", "shutil", "subprocess", "io", "tempfile",
    "glob", "importlib", "pkgutil", "sys", "builtins", "codecs",
    "gzip", "bz2", "lzma", "zipfile", "tarfile", "pickle", "shelve",
    "marshal", "sqlite3", "posix", "nt", "resource", "readline",
    "ctypes", "winreg", "fcntl", "mmap", "copyreg", "dill",
    "cloudpickle", "joblib", "dis", "audit", "opcode", "types",
})

# 从 builtins 中移除的危险内建
_BLOCKED_BUILTINS = frozenset({"open"})

_real_import = _real_builtins.__import__


def _guarded_import(name: str, globals: Any = None, locals: Any = None,
                    fromlist: Any = (), level: int = 0) -> Any:
    root = (name or "").split(".")[0]
    if root in _BLOCKED_MODULES:
        raise ImportError(_blocked_message(f"导入模块 {root!r}"))
    return _real_import(name, globals, locals, fromlist, level)


def _blocked_message(action: str) -> str:
    return (
        f"沙箱禁止{action}: 代码执行环境只允许通过 save_content / save_page 读写文件, "
        "禁止使用 open / importlib / os / pathlib / shutil / subprocess / io / "
        "tempfile / glob / sys 等被禁能力"
    )


class SandboxViolation(RuntimeError):
    """代码在静态检查阶段命中了沙箱禁用能力。"""


def validate_code(code: str) -> None:
    """执行前静态检查代码是否使用被禁能力(importlib / open / 禁用模块)。

    这里只拦截明确的写法(import 语句、直接调用 open / __import__), 目的是给 Agent
    一个清晰、可纠正的错误, 而不是把动态逃逸都堵死; 运行期 __import__ 仍会被守卫。
    语法错误不在这里处理, 交给正常编译流程报 SyntaxError。
    """
    try:
        # 脚本使用顶层 await, 必须带 PyCF_ALLOW_TOP_LEVEL_AWAIT 解析, 否则会误判为语法错误。
        tree = compile(
            code or "",
            "<sandbox-check>",
            "exec",
            flags=ast.PyCF_ONLY_AST | ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
            dont_inherit=True,
        )
    except (SyntaxError, ValueError):
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = (alias.name or "").split(".")[0]
                if root in _BLOCKED_MODULES:
                    raise SandboxViolation(_blocked_message(f"导入模块 {root!r}"))
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                root = node.module.split(".")[0]
                if root in _BLOCKED_MODULES:
                    raise SandboxViolation(_blocked_message(f"导入模块 {root!r}"))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "open":
                raise SandboxViolation(_blocked_message("使用内置函数 open()"))
            if node.func.id == "__import__":
                raise SandboxViolation(_blocked_message("直接调用 __import__()"))


def safe_builtins() -> dict[str, Any]:
    """构建受限 builtins 字典: 无 open, __import__ 被守卫。

    保留 __build_class__: 用户脚本常定义 dataclass/Pydantic 模型/自定义异常,
    缺少它会让合法的 class 语句直接 NameError。
    注意: 这是"防误用"而不是安全沙箱; 真正隔离需子进程/容器(见 docs)。
    """
    base: dict[str, Any] = {
        k: v
        for k, v in vars(_real_builtins).items()
        if not k.startswith("__") or k in ("__import__", "__build_class__")
    }
    for name in _BLOCKED_BUILTINS:
        base.pop(name, None)
    base["__import__"] = _guarded_import
    return base

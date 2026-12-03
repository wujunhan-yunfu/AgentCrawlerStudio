"""backend.services.sandbox 测试。"""

from __future__ import annotations

import pytest


def test_safe_builtins_no_open():
    from backend.services.sandbox import safe_builtins

    b = safe_builtins()
    assert "open" not in b
    assert "__import__" in b


def test_guarded_import_blocks():
    from backend.services.sandbox import _guarded_import

    for mod in ("os", "pathlib", "shutil", "subprocess", "io", "sys", "builtins"):
        with pytest.raises(ImportError):
            _guarded_import(mod)


def test_guarded_import_passthrough():
    from backend.services.sandbox import _guarded_import

    import json as _json

    mod = _guarded_import("json")
    assert mod is _json
    # 嵌套模块名只检查根
    mod = _guarded_import("json.decoder")
    assert mod is _json


def test_exec_sandbox_blocks_open():
    from backend.services.sandbox import safe_builtins

    env = {"__builtins__": safe_builtins(), "__name__": "__main__"}
    with pytest.raises(ImportError):
        exec("import os", env)


def test_exec_sandbox_usable():
    from backend.services.sandbox import safe_builtins

    env = {"__builtins__": safe_builtins(), "__name__": "__main__", "acc": []}
    exec("acc.append(sum([1, 2, 3]))", env)
    assert env["acc"] == [6]


def test_validate_code_blocks_builtin_open_and_importlib():
    from backend.services.sandbox import SandboxViolation, validate_code

    blocked = (
        "open('x')",
        "import importlib",
        "import importlib.util",
        "from importlib import import_module",
        "import os.path",
        "from pathlib import Path",
        "__import__('os')",
    )
    for code in blocked:
        with pytest.raises(SandboxViolation) as exc:
            validate_code(code)
        assert "沙箱禁止" in str(exc.value)


def test_validate_code_checks_top_level_await_scripts():
    """Agent 脚本常用顶层 await, 静态检查也必须能覆盖到。"""
    from backend.services.sandbox import SandboxViolation, validate_code

    with pytest.raises(SandboxViolation):
        validate_code("await page.goto('https://a')\nimport importlib\n")
    with pytest.raises(SandboxViolation):
        validate_code("await save_content(data)\nopen('x', 'w')\n")
    validate_code("await page.goto('https://a')\nawait save_content({'a': 1}, 'json')\n")


def test_validate_code_allows_safe_code():
    from backend.services.sandbox import validate_code

    validate_code(
        "import json\n"
        "import asyncio\n"
        "from tqdm.auto import tqdm\n"
        "import httpx\n"
        "await save_content({'a': 1}, 'json')\n"
    )
    # 语法错误交给编译阶段处理, 静态检查直接放行
    validate_code("await page.goto(")

"""浏览器链路服务: 管理 Xvfb / Chrome 子进程 + 抓屏 + Playwright 控制(全异步)"""

from __future__ import annotations

import asyncio
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from contextlib import suppress
from pathlib import Path
from typing import Any, Callable

import httpx

from ..config import PROJECT_ROOT, find_chrome, find_free_port
from .capture import ScreenCapture
from .cdp import CDPManager
from .console import ConsoleChannel
from .dom import DOMChannel
from .input import InputInjector
from .network import NetworkChannel
from .storage import StorageChannel

# 临时 Chrome profile 放到项目内独立目录, 不再放进 Agent 可见的 tmp/ 根目录,
# 避免 Agent 文件工具读到 profile 里的 Cookie/登录数据。
CHROME_PROFILE_ROOT = PROJECT_ROOT / ".chrome-profile"
_MAX_OUTPUT_CHARS = 2 * 1024 * 1024


class BrowserError(Exception):
    """服务层异常, 由路由层转换为 HTTP 错误"""


class BrowserBusy(BrowserError):
    """浏览器正在执行其他脚本(单实例只允许一个执行租约)。"""


class BrowserStream:
    """管理 Xvfb / Chrome 子进程 + 抓屏(纯 asyncio, 无线程)"""

    def __init__(self, cfg):
        self.cfg = cfg
        self.xvfb: subprocess.Popen | None = None
        self.xvfb_pid: int | None = None
        self.xvfb_owned: bool = False
        self.chrome: subprocess.Popen | None = None
        self.capture = ScreenCapture(cfg)
        self.cdp = CDPManager(cfg)
        self.console = ConsoleChannel(self.cdp)
        self.network = NetworkChannel(self.cdp)
        self.dom = DOMChannel(self.cdp)
        self.storage = StorageChannel(self.cdp)
        self.input = InputInjector(self)
        self.error: str | None = None
        self.started_at: float | None = None
        self.chrome_args: list[str] = []
        self.loop: asyncio.AbstractEventLoop | None = None
        self._env: dict = {}
        self._profile_dir: str | None = None
        self._http: httpx.AsyncClient | None = None
        self._http_loop: asyncio.AbstractEventLoop | None = None
        # 跨事件循环/线程的执行租约: /run 在 worker 线程, Agent 在主循环,
        # 用 threading.Lock 做非阻塞互斥, 第二个执行请求直接得到 BrowserBusy。
        self._run_guard = threading.Lock()

    @property
    def busy(self) -> bool:
        return self._run_guard.locked()

    def try_acquire_run(self) -> bool:
        """尝试获取执行租约; 已有脚本运行时返回 False。"""
        return self._run_guard.acquire(blocking=False)

    def release_run(self) -> None:
        if self._run_guard.locked():
            self._run_guard.release()

    def _client(self) -> httpx.AsyncClient:
        """返回绑定当前事件循环的 CDP HTTP 客户端。

        run_code 可能在独立 worker 事件循环中调用(见 routers.control),
        跨循环复用 httpx 客户端不安全, 这里按事件循环自动重建。
        """
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if self._http is None or self._http_loop is not loop:
            self._http = httpx.AsyncClient(timeout=1.0)
            self._http_loop = loop
        return self._http

    # ---------- 子进程 ----------
    def _xvfb_on_display(self) -> int | None:
        """返回正在服务配置显示器的存活 Xvfb 进程 PID; 无则返回 None。

        通过 X 显示器锁文件(/tmp/.X<n>-lock)中的 PID + 进程 cmdline 判断,
        可识别上次实例崩溃后遗留、仍持有该显示器的 Xvfb。
        """
        num = self.cfg.display.lstrip(":")
        lock = Path(f"/tmp/.X{num}-lock")
        if not lock.exists():
            return None
        try:
            pid = int(lock.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return None
        if pid <= 0:
            return None
        try:
            cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            return None
        return pid if b"Xvfb" in cmdline else None

    def _cleanup_stale_chrome(self) -> None:
        """清理上次实例崩溃遗留的本项目 Chrome 主进程。

        遗留的 Chrome 窗口仍占用旧虚拟屏, 会与本次新窗口重叠显示;
        仅处理 user-data-dir 指向本项目且父进程已不在的 Chrome, 不影响存活后端实例。
        """
        marker = f"--user-data-dir={PROJECT_ROOT}/".encode()
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                cmd = (entry / "cmdline").read_bytes()
            except OSError:
                continue
            # 仅处理主进程(--type= 为渲染/GPU 等子进程, 会随主进程一起退出)
            if b"--type=" in cmd:
                continue
            if marker not in cmd or b"--remote-debugging-port" not in cmd:
                continue
            pid = int(entry.name)
            try:
                stat = (entry / "stat").read_text(errors="replace")
                ppid = int(stat.rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError, ValueError):
                continue
            try:
                parent_cmd = (Path("/proc") / str(ppid) / "cmdline").read_bytes()
            except OSError:
                parent_cmd = b""
            if b"backend.main" in parent_cmd:
                continue  # 存活后端实例自己的 Chrome, 不动
            with suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)

    async def _start_xvfb(self) -> None:
        existing = self._xvfb_on_display()
        if existing is not None:
            # 显示器已被存活 Xvfb 占用(如上次实例遗留), 直接复用, 不重复启动
            self.xvfb = None
            self.xvfb_pid = existing
            self.xvfb_owned = False
            return
        self.xvfb = subprocess.Popen(
            [
                "Xvfb",
                self.cfg.display,
                "-screen",
                "0",
                f"{self.cfg.width}x{self.cfg.height}x24",
                "-nolisten",
                "tcp",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.xvfb_pid = self.xvfb.pid
        self.xvfb_owned = True
        x_sock = Path(f"/tmp/.X11-unix/X{self.cfg.display.lstrip(':')}")
        for _ in range(50):
            if self.xvfb.poll() is not None:
                if x_sock.exists():
                    raise RuntimeError(f"X 显示器 {self.cfg.display} 已被其他进程占用, 新 Xvfb 启动失败")
                raise RuntimeError("Xvfb 启动失败")
            if x_sock.exists():
                return
            await asyncio.sleep(0.1)
        raise RuntimeError("等待 Xvfb socket 超时")

    async def _start_chrome(self) -> None:
        chrome_path = self.cfg.chrome or find_chrome()
        # 每次启动用全新临时配置目录, 不残留历史记录/Cookie(隔离由临时 profile 承担,
        # 不使用 --incognito: 无痕模式下 CDP 默认 context 的 cookie API
        # (context.cookies()/add_cookies)会失效, 见 docs/cookie-detection-optimization.md)
        CHROME_PROFILE_ROOT.mkdir(parents=True, exist_ok=True)
        self._profile_dir = tempfile.mkdtemp(
            prefix="profile-", dir=str(CHROME_PROFILE_ROOT)
        )
        self.chrome_args = [
            chrome_path,
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            f"--remote-debugging-port={self.cfg.cdp_port}",
            "--remote-allow-origins=*",
            f"--user-data-dir={self._profile_dir}",
            f"--window-size={self.cfg.width},{self.cfg.height}",
            "--window-position=0,0",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--disable-background-networking",
            "--disable-background-timer-throttling",
            "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows",
            "--disable-sync",
            "--disable-default-apps",
            "--hide-crash-restore-bubble",
            "--disable-infobars",
            "--mute-audio",
            "--hide-scrollbars",
            "--force-color-profile=srgb",
            "--force-device-scale-factor=1",
        ]

        self._env = {**os.environ, "DISPLAY": self.cfg.display}
        self.chrome = subprocess.Popen(
            self.chrome_args,
            env=self._env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        await self._wait_cdp()

    async def _wait_cdp(self) -> None:
        url = f"http://127.0.0.1:{self.cfg.cdp_port}/json/version"
        for _ in range(100):
            try:
                resp = await self._client().get(url)
            except httpx.HTTPError:
                resp = None
            if resp is not None and resp.status_code < 400:
                return
            if self.chrome is not None and self.chrome.poll() is not None:
                raise RuntimeError("Chrome 进程提前退出")
            await asyncio.sleep(0.2)
        raise RuntimeError("Chrome CDP 端口就绪超时")

    # ---------- 生命周期 ----------
    async def start(self) -> None:
        self.started_at = time.time()
        try:
            self.cfg.cdp_port = find_free_port(self.cfg.cdp_port)
            self._client()
            await asyncio.to_thread(self._cleanup_stale_chrome)
            await self._start_xvfb()
            await self._start_chrome()
            await self.capture.start()
        except Exception as exc:  # noqa: BLE001
            self.error = f"{type(exc).__name__}: {exc}"
            await self.stop()

    async def _terminate(self, proc: subprocess.Popen | None) -> None:
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                await asyncio.to_thread(proc.wait, 5)
            except subprocess.TimeoutExpired:
                proc.kill()
                await asyncio.to_thread(proc.wait, 5)

    async def stop(self) -> None:
        await self.capture.stop()
        await self._terminate(self.chrome)
        self.chrome = None
        # 仅终止本次启动的 Xvfb; 复用的既有 Xvfb(上次实例遗留)留给其他进程共享
        if self.xvfb_owned:
            await self._terminate(self.xvfb)
        self.xvfb = None
        self.xvfb_pid = None
        self.xvfb_owned = False
        # 清理本次的临时配置目录, 下次启动重新生成
        if self._profile_dir is not None:
            await asyncio.to_thread(shutil.rmtree, self._profile_dir, True)
            self._profile_dir = None
        if self._http is not None:
            # 客户端可能绑定到 worker 事件循环(独立运行), 在独立线程里关闭, 避免跨循环
            try:
                await asyncio.to_thread(self._close_http_sync, self._http)
            except Exception:  # noqa: BLE001
                pass
            self._http = None
            self._http_loop = None

    @staticmethod
    def _close_http_sync(client: httpx.AsyncClient) -> None:
        """在独立线程里关闭 httpx 客户端(与它创建时的事件循环解耦)。"""
        try:
            asyncio.run(client.aclose())
        except Exception:  # noqa: BLE001
            pass

    async def restart(self) -> None:
        await self.stop()
        self.error = None
        self.capture.error = None
        await self.start()
        await self._sync_broker_connect()

    async def _sync_broker_connect(self) -> None:
        """等 CDP 监听连上新浏览器(消除 run_code 首屏事件竞态)。

        独立运行(routers.control)时 run_code 在 worker 事件循环里执行,
        若不在主事件循环, 把 CDP 重连调度回主循环, 避免跨循环共享 CDP 会话。
        """
        if isinstance(self.loop, asyncio.AbstractEventLoop):
            try:
                cur = asyncio.get_running_loop()
            except RuntimeError:
                cur = None
            if cur is not None and cur is not self.loop:
                self.loop.call_soon_threadsafe(self.cdp.rescan)
                self.loop.call_soon_threadsafe(
                    lambda: asyncio.ensure_future(self.cdp.connect_now())
                )
                return
        self.cdp.rescan()
        try:
            await self.cdp.connect_now()
        except Exception:  # noqa: BLE001
            pass

    async def restart_chrome(self) -> None:
        """仅重启 Chrome(保留 Xvfb/抓屏), 每次执行代码前得到全新无痕浏览器"""
        await self._terminate(self.chrome)
        self.chrome = None
        if self._profile_dir is not None:
            await asyncio.to_thread(shutil.rmtree, self._profile_dir, True)
            self._profile_dir = None
        self.cfg.cdp_port = find_free_port(self.cfg.cdp_port)
        await self._start_chrome()
        await self._sync_broker_connect()

    # ---------- 状态 ----------
    def _alive(self, proc: subprocess.Popen | None) -> bool:
        return proc is not None and proc.poll() is None

    def _xvfb_alive(self) -> bool:
        if self._alive(self.xvfb):
            return True
        # 兼容上次实例崩溃遗留、仍持有配置显示器的 Xvfb
        return self._xvfb_on_display() is not None

    async def status(self) -> dict:
        return {
            "uptime": round(time.time() - self.started_at, 1) if self.started_at else None,
            "error": self.error,
            "xvfb": self._xvfb_alive(),
            "chrome": self._alive(self.chrome),
            "chrome_cdp": f"http://127.0.0.1:{self.cfg.cdp_port}",
            "capture": self.capture.status(),
            "cdp": self.cdp.status(),
            "pages": await self._cdp_pages(),
        }

    async def _cdp_pages(self) -> list[dict]:
        if not self._alive(self.chrome):
            return []
        try:
            resp = await self._client().get(f"http://127.0.0.1:{self.cfg.cdp_port}/json")
            resp.raise_for_status()
            return [
                {"id": t.get("id"), "url": t.get("url"), "title": t.get("title")}
                for t in resp.json()
                if t.get("type") == "page"
            ]
        except Exception:  # noqa: BLE001
            return []

    # ---------- Playwright 控制 ----------
    async def _pw(self):
        from playwright.async_api import async_playwright

        pw = await async_playwright().start()
        browser = await pw.chromium.connect_over_cdp(
            f"http://127.0.0.1:{self.cfg.cdp_port}"
        )
        return pw, browser

    async def navigate(self, url: str, new_page: bool = False) -> dict:
        pw = None
        browser = None
        try:
            pw, browser = await self._pw()
            context = browser.contexts[0]
            if new_page or not context.pages:
                page = await context.new_page()
            else:
                page = context.pages[0]
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            return {"url": page.url, "title": await page.title()}
        except BrowserError:
            raise
        except Exception as exc:
            raise BrowserError(f"导航失败: {exc}") from exc
        finally:
            await self._close_pw(pw, browser)

    async def screenshot(self) -> bytes:
        pw = None
        browser = None
        try:
            pw, browser = await self._pw()
            context = browser.contexts[0]
            if not context.pages:
                page = await context.new_page()
            else:
                page = context.pages[0]
            return await page.screenshot()
        except BrowserError:
            raise
        except Exception as exc:
            raise BrowserError(f"截图失败: {exc}") from exc
        finally:
            await self._close_pw(pw, browser)

    async def screenshot_element(self, selector: str) -> bytes:
        """对当前页面指定选择器元素截图(用于图形验证码等)。"""
        pw = None
        browser = None
        try:
            pw, browser = await self._pw()
            context = browser.contexts[0]
            if not context.pages:
                page = await context.new_page()
            else:
                page = context.pages[0]
            return await page.locator(selector).first.screenshot()
        except BrowserError:
            raise
        except Exception as exc:
            raise BrowserError(f"元素截图失败: {exc}") from exc
        finally:
            await self._close_pw(pw, browser)

    async def _close_pw(self, pw, browser) -> None:
        """关闭 playwright 会话(幂等, 异常静默)。"""
        try:
            if browser is not None:
                await browser.close()
            if pw is not None:
                await pw.stop()
        except Exception:  # noqa: BLE001
            pass

    async def run_code(self, code: str, login_gate: Any = None,
                       restart: bool = True,
                       on_output: Callable[[str], Any] | None = None,
                       on_credential_saved: Callable[[Any, str], Any] | None = None) -> dict:
        """执行代码的外层入口: 单实例只允许一个执行租约。

        已有脚本在运行时直接抛 BrowserBusy, 避免两个 Agent/运行同时重启 Chrome。
        """
        if not self.try_acquire_run():
            raise BrowserBusy("浏览器正在执行其他任务, 请等待当前运行结束")
        try:
            from .sandbox import SandboxViolation, validate_code

            try:
                validate_code(code)
            except SandboxViolation as exc:
                return {"ok": False, "output": "", "error": str(exc), "saved": []}
            return await self._run_code_impl(
                code,
                login_gate=login_gate,
                restart=restart,
                on_output=on_output,
                on_credential_saved=on_credential_saved,
            )
        finally:
            self.release_run()

    async def _run_code_impl(self, code: str, login_gate: Any = None,
                             restart: bool = True,
                             on_output: Callable[[str], Any] | None = None,
                             on_credential_saved: Callable[[Any, str], Any] | None = None) -> dict:
        """执行用户编写的 Playwright 代码(async 风格)。

        restart=True(默认)时执行前先重启 Chrome 得到全新无痕浏览器(保留 Xvfb 与抓屏);
        restart=False 时复用当前已运行的浏览器(不重启), 可保留登录态/已打开页面做
        增量操作(如登录后探查凭据、注入测试), 便于同一浏览器内连续探查。
        代码环境中提供 page / context / browser 对象, 同时注入爬虫默认函数
        save_page / save_content / limit_items / get_login_ticket / set_login_ticket /
        page_login, print 输出会被捕获。save_page/save_content 始终保存全量数据,
        但保存内容不进入调用方上下文, 结果里只带文件路径/大小/预览摘要。
        脚本为 async 风格: 使用 page/context/browser 及内置函数时需 await
        (如 `await page.goto(url)`、`await save_page()`), 顶层 await 受支持。
        login_gate: 爬虫 Agent 会话注入的登录桥, 供 page_login 与用户交互;
          非 Agent 调用(前端直接运行)时不传, page_login 会抛明确错误。
         on_output: 可选回调, stdout/stderr 每次写入都会同步调用它(用于流式
          实时输出), 回调为同步函数, 需自行把数据交给事件循环。
         on_credential_saved: 可选回调, set_login_ticket 保存成功后被调用
          (login 模式编排层用它感知凭据保存完成, 见 runmode.login_mode)。
          代码运行在受限环境: 除 save_content / save_page 外的一切文件读写
        (open / os / pathlib / shutil / subprocess / io 等)均被禁用。
        开发测试模式下 limit_items(data, n) 可用于限制遍历长度; save_content /
        save_page 仍保存全量数据, 只是内容不进入 Agent 上下文。上线时加
        --no-dev-limit 可让 limit_items 也原样返回。
        """
        import traceback
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO

        from .crawler import CrawlerEnv
        from .sandbox import safe_builtins
        from .agent.login import LoginCancelled
        from .agent.verify.exceptions import VerificationFailed
        from .runmode.run_context import LoginComplete

        class _OutputTee:
            """捕获 stdout/stderr 的同时实时转发给回调, 兼容 redirect_stdout 接口。"""

            def __init__(self) -> None:
                self._buf = StringIO()
                self._kept = 0
                self._truncated = False

            def write(self, s: str) -> int:
                if s:
                    remaining = _MAX_OUTPUT_CHARS - self._kept
                    if remaining > 0:
                        self._buf.write(s[:remaining])
                        self._kept += min(len(s), remaining)
                    if len(s) > remaining:
                        if not self._truncated:
                            self._buf.write(
                                f"\n...[输出超过 {_MAX_OUTPUT_CHARS} 字符, 已截断]"
                            )
                            self._truncated = True
                    if on_output is not None:
                        on_output(s)
                return len(s)

            def flush(self) -> None:
                return None

            def getvalue(self) -> str:
                return self._buf.getvalue()

        if restart:
            try:
                await self.restart_chrome()
            except Exception as exc:  # noqa: BLE001
                self.error = f"{type(exc).__name__}: {exc}"
                return {"ok": False, "output": "", "error": self.error, "saved": []}
        elif not self._alive(self.chrome):
            # 不重启但当前无 Chrome 实例时, 仍需启动一个
            try:
                await self.restart_chrome()
            except Exception as exc:  # noqa: BLE001
                self.error = f"{type(exc).__name__}: {exc}"
                return {"ok": False, "output": "", "error": self.error, "saved": []}
        if self.error:
            return {"ok": False, "output": "", "error": self.error, "saved": []}

        out = _OutputTee()
        pw = None
        browser = None
        env_obj: CrawlerEnv | None = None
        try:
            pw, browser = await self._pw()
            context = browser.contexts[0]
            if not context.pages:
                page = await context.new_page()
            else:
                page = context.pages[0]
            env_obj = CrawlerEnv(
                self.cfg, page, context=context, login_gate=login_gate
            )
            await env_obj.reset_saved()

            async def _set_login_ticket(ticket: Any, host: str) -> Any:
                result = await env_obj.set_login_ticket(ticket, host)
                if on_credential_saved is not None:
                    await on_credential_saved(ticket, host)
                return result

            env = {
                "page": page,
                "context": context,
                "browser": browser,
                "save_page": env_obj.save_page,
                "save_content": env_obj.save_content,
                "limit_items": env_obj.limit_items,
                "get_login_ticket": env_obj.get_login_ticket,
                "set_login_ticket": _set_login_ticket,
                "page_login": env_obj.page_login,
                "verify_check": getattr(env_obj, "verify_check", None),
                "VerificationFailed": VerificationFailed,
                "capture_login_state": env_obj.capture_login_state,
                "restore_login_state": env_obj.restore_login_state,
                "__name__": "__main__",
                "__builtins__": safe_builtins(),
            }
            with redirect_stdout(out), redirect_stderr(out):
                await self._exec_async(code, env)
            return {"ok": True, "output": out.getvalue(), "error": "", "saved": env_obj.saved_items()}
        except LoginCancelled:
            # 用户取消登录: 脚本立即终止, 返回明确结果而非异常堆栈
            saved = env_obj.saved_items() if env_obj is not None else []
            return {"ok": False, "output": out.getvalue(), "error": "用户取消登录", "saved": saved}
        except LoginComplete:
            # login 模式: 凭据保存成功, 编排层结束运行(非错误)
            saved = env_obj.saved_items() if env_obj is not None else []
            return {
                "ok": True,
                "output": out.getvalue(),
                "error": "",
                "saved": saved,
                "login_complete": True,
            }
        except VerificationFailed as exc:
            # 产物运行期人机验证限次未通过: 本次运行直接结束(不弹窗)
            saved = env_obj.saved_items() if env_obj is not None else []
            return {"ok": False, "output": out.getvalue(), "error": str(exc), "saved": saved}
        except SystemExit as exc:
            # 脚本常用 raise SystemExit("原因") 中止(如登录失败)。SystemExit 继承
            # BaseException, 若不在此拦截会逃出事件循环并终止进程/服务, 这里按普通
            # 运行失败返回, 保留脚本给出的原因(不做堆栈包装)。
            saved = env_obj.saved_items() if env_obj is not None else []
            msg = str(exc).strip() or "脚本调用 SystemExit 提前退出"
            return {"ok": False, "output": out.getvalue(), "error": msg, "saved": saved}
        except Exception:  # noqa: BLE001
            saved = env_obj.saved_items() if env_obj is not None else []
            return {"ok": False, "output": out.getvalue(), "error": traceback.format_exc(), "saved": saved}
        finally:
            try:
                if env_obj is not None:
                    close = getattr(env_obj, "close", None)
                    if close is not None:
                        await close()
                if browser is not None:
                    await browser.close()
                if pw is not None:
                    await pw.stop()
            except Exception:  # noqa: BLE001
                pass

    @staticmethod
    async def _exec_async(code: str, env: dict) -> None:
        """执行用户脚本, 支持顶层 await。

        通过 PyCF_ALLOW_TOP_LEVEL_AWAIT 编译后 eval: 保留原始缩进/行号,
        不会像"逐行缩进包进 async def"那样破坏三引号字符串内容。
        """
        if not code.strip():
            return
        import ast
        import inspect

        compiled = None
        try:
            compiled = compile(
                code,
                "<playwright-code>",
                "exec",
                flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
            )
        except SyntaxError as exc:
            if "'return' outside function" not in str(exc):
                raise
            # 兼容旧脚本的顶层 return: 包进 async def 后可执行(极少数历史脚本
            # 才会走这里; 此时三引号字符串的缩进不保证原样)。
            indented = "async def __run__():\n" + "\n".join(
                ("    " + line if line.strip() else line)
                for line in code.splitlines()
            )
            namespace: dict = {}
            exec(compile(indented, "<playwright-code>", "exec"), env, namespace)
            await namespace["__run__"]()
            return
        result = eval(compiled, env, env)  # noqa: S307 - 沙箱环境由调用方构造
        if inspect.isawaitable(result):
            await result

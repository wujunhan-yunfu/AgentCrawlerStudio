import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import * as monaco from "monaco-editor";
import { useI18n, type MessageKey } from "../i18n";
import type { ConsoleMessage } from "../hooks/useConsole";
import type { Problem } from "../hooks/useProblems";
import type { HighlightBox } from "./ElementsPanel";
import type { RunOutputLine, SavedItem } from "../utils/api";
import { api } from "../utils/api";
import ApplicationPanel from "./ApplicationPanel";
import BrowserConsole from "./BrowserConsole";
import ElementsPanel from "./ElementsPanel";
import NetworkPanel from "./NetworkPanel";

interface Props {
  height: number;
  onResize: (height: number) => void;
  onCornerResizeStart: (e: React.MouseEvent<HTMLDivElement>) => void;
  running: boolean;
  onRun: () => void;
  onStop: () => void;
  onFormat: () => void;
  onOrganizeImports?: () => void;
  onExport?: () => void;
  output: RunOutputLine[];
  pending: RunOutputLine | null;
  error: string;
  saved: SavedItem[];
  problems: Problem[];
  onJumpToProblem: (line: number, column: number) => void;
  consoleMessages: ConsoleMessage[];
  consoleConnected: boolean;
  onClearConsole: () => void;
  onEvaluate: (expression: string) => Promise<void>;
  onHighlight: (box: HighlightBox | null) => void;
}

const MIN_HEIGHT = 80;
const STATUSBAR_HEIGHT = 24;

const SEVERITY_LABEL: Record<number, MessageKey> = {
  [monaco.MarkerSeverity.Error]: "output.sevError",
  [monaco.MarkerSeverity.Warning]: "output.sevWarning",
  [monaco.MarkerSeverity.Info]: "output.sevInfo",
  [monaco.MarkerSeverity.Hint]: "output.sevHint",
};

// 查找命中的虚拟行号: 输出行使用其在 output 数组中的下标, pending / error 使用负数
const PENDING_LINE = -1;
const ERROR_LINE = -2;
const MAX_FIND_MATCHES = 5000;

interface FindMatch {
  line: number;
  start: number;
  end: number;
}

interface FindOptions {
  caseSensitive: boolean;
  wholeWord: boolean;
  regex: boolean;
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// 编译查找表达式; 空查询或非法正则返回 null
function buildFindRegExp(query: string, opts: FindOptions): RegExp | null {
  if (!query) return null;
  let source = opts.regex ? query : escapeRegExp(query);
  if (opts.wholeWord) {
    // 同时把 CJK 字符视为单词字符, 避免对中文查询做全字匹配时永远无结果
    const wordChar = "\\w\\u3400-\\u4dbf\\u4e00-\\u9fff\\uf900-\\ufaff";
    source = `(?<![${wordChar}])(?:${source})(?![${wordChar}])`;
  }
  try {
    return new RegExp(source, opts.caseSensitive ? "g" : "gi");
  } catch {
    return null;
  }
}

function findInText(text: string, re: RegExp, line: number): FindMatch[] {
  const out: FindMatch[] = [];
  re.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m[0].length === 0) {
      re.lastIndex += 1;
      continue;
    }
    out.push({ line, start: m.index, end: m.index + m[0].length });
    if (out.length >= MAX_FIND_MATCHES) break;
  }
  return out;
}

export default function OutputBar({
  height,
  onResize,
  onCornerResizeStart,
  running,
  onRun,
  onStop,
  onFormat,
  onOrganizeImports,
  onExport,
  output,
  pending,
  error,
  saved,
  problems,
  onJumpToProblem,
  consoleMessages,
  consoleConnected,
  onClearConsole,
  onEvaluate,
  onHighlight,
}: Props) {
  const { t } = useI18n();
  const dragging = useRef(false);
  const outputRef = useRef<HTMLDivElement | null>(null);
  const [tab, setTab] = useState<"output" | "problems" | "devtools">("output");
  const [devSub, setDevSub] = useState<"console" | "elements" | "network" | "application">("console");
  const [menuOpen, setMenuOpen] = useState(false);
  const [expandedSaved, setExpandedSaved] = useState<Set<string>>(new Set());

  // ---- 输出栏查找 (Ctrl+F, 默认不区分大小写 / 非正则 / 非全字匹配) ----
  const findInputRef = useRef<HTMLInputElement | null>(null);
  const [findOpen, setFindOpen] = useState(false);
  const [findQuery, setFindQuery] = useState("");
  const [findCase, setFindCase] = useState(false);
  const [findWhole, setFindWhole] = useState(false);
  const [findRegex, setFindRegex] = useState(false);
  const [activeMatch, setActiveMatch] = useState(0);

  const findRegExp = useMemo(
    () =>
      buildFindRegExp(findQuery, {
        caseSensitive: findCase,
        wholeWord: findWhole,
        regex: findRegex,
      }),
    [findQuery, findCase, findWhole, findRegex],
  );
  const findInvalid = findQuery !== "" && findRegExp === null;

  const findMatches = useMemo(() => {
    if (!findOpen || !findRegExp) return [];
    const acc: FindMatch[] = [];
    output.forEach((line, i) => {
      if (line.kind === "marker") return;
      acc.push(...findInText(line.text, findRegExp, i));
    });
    if (pending) acc.push(...findInText(pending.text, findRegExp, PENDING_LINE));
    if (error) acc.push(...findInText(error, findRegExp, ERROR_LINE));
    return acc;
  }, [findOpen, findRegExp, output, pending, error]);

  const matchesByLine = useMemo(() => {
    const map = new Map<number, { match: FindMatch; index: number }[]>();
    findMatches.forEach((match, index) => {
      const list = map.get(match.line) ?? [];
      list.push({ match, index });
      map.set(match.line, list);
    });
    return map;
  }, [findMatches]);

  const toggleSaved = (id: string) => {
    setExpandedSaved((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const openFind = () => {
    setFindOpen(true);
    // 与 VSCode 一致: 打开时用输出区的单行选中文本预填查找框
    const selection = window.getSelection()?.toString() ?? "";
    if (selection && selection.length <= 200 && !selection.includes("\n")) {
      setFindQuery(selection);
    }
    requestAnimationFrame(() => findInputRef.current?.select());
  };

  const closeFind = () => {
    setFindOpen(false);
    findInputRef.current?.blur();
  };

  const stepMatch = (delta: number) => {
    if (findMatches.length === 0) return;
    setActiveMatch((prev) => (prev + delta + findMatches.length) % findMatches.length);
  };

  // 按行渲染查找高亮, 命中的片段用 <mark> 包裹以便定位与滚动
  const renderFindText = (text: string, line: number): ReactNode => {
    if (!findOpen || !findRegExp) return text;
    const hits = matchesByLine.get(line);
    if (!hits || hits.length === 0) return text;
    const parts: ReactNode[] = [];
    let cursor = 0;
    for (const { match, index } of hits) {
      if (match.start > cursor) parts.push(text.slice(cursor, match.start));
      parts.push(
        <mark
          key={index}
          data-find-index={index}
          className={`find-hit ${index === activeMatch ? "active" : ""}`}
        >
          {text.slice(match.start, match.end)}
        </mark>,
      );
      cursor = match.end;
    }
    if (cursor < text.length) parts.push(text.slice(cursor));
    return parts;
  };

  const formatSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  };

  const downloadSaved = async (item: SavedItem) => {
    // 保存内容只在前端展示预览, 完整文件从后端下载接口获取。
    try {
      const resp = await fetch(api(`/saved/${encodeURIComponent(item.name)}`));
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = item.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch {
      // 降级: 后端下载失败时使用当前预览内容, 避免按钮完全不可用。
      const blob = new Blob([item.content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = item.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    }
  };

  const formatTs = (ms: number): string => {
    const d = new Date(ms);
    const p = (n: number, len = 2) => String(n).padStart(len, "0");
    return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}.${p(d.getMilliseconds(), 3)}`;
  };

  const formatDur = (ms: number): string => {
    if (ms < 1000) return `${ms}ms`;
    const s = ms / 1000;
    if (s < 60) return `${s.toFixed(2)}s`;
    const m = Math.floor(s / 60);
    return `${m}m${Math.round(s % 60)}s`;
  };

  const DEV_ITEMS: { key: typeof devSub; labelKey?: MessageKey; label?: string }[] = [
    { key: "console", labelKey: "dev.console" },
    { key: "elements", label: "Elements" },
    { key: "network", label: "Network" },
    { key: "application", label: "Application" },
  ];
  const devItemLabel = (it: (typeof DEV_ITEMS)[number]): string =>
    it.labelKey ? t(it.labelKey) : it.label ?? t("dev.console");
  const devLabel = devItemLabel(DEV_ITEMS.find((i) => i.key === devSub) ?? DEV_ITEMS[0]);

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();
    dragging.current = true;
    document.body.style.cursor = "row-resize";
    document.body.style.userSelect = "none";
    document.body.classList.add("resizing");
  };

  useEffect(() => {
    const handleMove = (e: MouseEvent) => {
      if (!dragging.current) return;
      const h = window.innerHeight - STATUSBAR_HEIGHT - e.clientY;
      onResize(Math.min(window.innerHeight - STATUSBAR_HEIGHT - 80, Math.max(MIN_HEIGHT, h)));
    };
    const handleUp = () => {
      dragging.current = false;
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
      document.body.classList.remove("resizing");
    };
    window.addEventListener("mousemove", handleMove);
    window.addEventListener("mouseup", handleUp);
    return () => {
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseup", handleUp);
    };
  }, [onResize]);

  // Ctrl/Cmd+F 打开查找: 仅当输出 tab 处于激活态, 且焦点不在编辑器/输入框时接管
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
      if (e.key.toLowerCase() !== "f") return;
      if (tab !== "output") return;
      const target = e.target as HTMLElement | null;
      if (target) {
        if (target.closest(".monaco-editor") || target.closest(".output-find")) return;
        const tag = target.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || target.isContentEditable) return;
      }
      e.preventDefault();
      openFind();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  });

  // 查询条件变化时回到第一个命中
  useEffect(() => {
    setActiveMatch(0);
  }, [findQuery, findCase, findWhole, findRegex]);

  // 输出流仍在增长时, 保证当前命中下标不越界
  useEffect(() => {
    setActiveMatch((prev) => (findMatches.length === 0 ? 0 : Math.min(prev, findMatches.length - 1)));
  }, [findMatches.length]);

  // 定位当前命中项 (仅随导航/查询变化滚动, 避免流式输出时与自动跟随打架)
  useEffect(() => {
    if (!findOpen) return;
    const el = outputRef.current?.querySelector<HTMLElement>(
      `[data-find-index="${activeMatch}"]`,
    );
    if (el) el.scrollIntoView({ block: "center", inline: "nearest" });
  }, [findOpen, activeMatch, findQuery, findCase, findWhole, findRegex]);

  // 流式输出自动滚动到底部(与 Agent 面板一致), 实时跟随最新输出; 查找时暂停跟随
  const findWasOpen = useRef(false);
  useEffect(() => {
    const el = outputRef.current;
    if (!el) return;
    if (findOpen) {
      findWasOpen.current = true;
      return;
    }
    if (findWasOpen.current) {
      // 关闭查找时保持当前阅读位置, 不强制跳回底部
      findWasOpen.current = false;
      return;
    }
    el.scrollTop = el.scrollHeight;
  }, [output, pending, error, findOpen]);

  const errorCount = problems.filter((p) => p.severity === monaco.MarkerSeverity.Error).length;
  const warningCount = problems.filter((p) => p.severity === monaco.MarkerSeverity.Warning).length;
  const consoleErrorCount = consoleMessages.filter((m) => m.level === "error").length;
  const consoleWarnCount = consoleMessages.filter((m) => m.level === "warning").length;

  return (
    <section className="output-bar" style={{ height }}>
      <div className="resize-handle" title={t("output.resizeHeight")} onMouseDown={handleMouseDown} />
      <div className="output-corner-handle" title={t("output.resizeCorner")} onMouseDown={onCornerResizeStart} />
      <div className="output-bar-tabs">
        <button
          className={`tab ${tab === "output" ? "active" : ""}`}
          onClick={() => setTab("output")}
        >
          {t("output.tabOutput")}
        </button>
        <button
          className={`tab ${tab === "problems" ? "active" : ""}`}
          onClick={() => setTab("problems")}
        >
          {t("output.tabProblems")}
          {problems.length > 0 ? (
            <span className="problem-count">
              <span className="badge error">{errorCount}</span>
              <span className="badge warning">{warningCount}</span>
            </span>
          ) : null}
        </button>
        <div className="dev-menu-wrap">
          <button
            className={`tab ${tab === "devtools" ? "active" : ""}`}
            onClick={() => {
              setTab("devtools");
              setMenuOpen((o) => !o);
            }}
            title={t("output.devtoolsTitle")}
          >
            {t("output.browserConsole", { label: devLabel })} <span className="dev-caret">▾</span>
            <span className="problem-count">
              <span className="badge error">{consoleErrorCount}</span>
              <span className="badge warning">{consoleWarnCount}</span>
            </span>
          </button>
          {menuOpen ? (
            <>
              <div className="dev-menu-backdrop" onClick={() => setMenuOpen(false)} />
              <div className="dev-menu">
                {DEV_ITEMS.map((it) => (
                  <button
                    key={it.key}
                    className={`dev-menu-item ${devSub === it.key ? "active" : ""}`}
                    onClick={() => {
                      setDevSub(it.key);
                      setTab("devtools");
                      setMenuOpen(false);
                    }}
                  >
                    {devItemLabel(it)}
                    {it.key === "console" ? (
                      <span className="problem-count">
                        <span className="badge error">{consoleErrorCount}</span>
                        <span className="badge warning">{consoleWarnCount}</span>
                      </span>
                    ) : null}
                  </button>
                ))}
              </div>
            </>
          ) : null}
        </div>
        <div className="output-bar-actions">
          {tab === "devtools" && devSub === "console" ? (
            <button onClick={onClearConsole} title={t("output.clearConsole")}>{t("output.clearConsole")}</button>
          ) : null}
          <button onClick={onFormat} title="Shift+Alt+F">
            {t("output.format")}
          </button>
          {onOrganizeImports ? (
            <button onClick={onOrganizeImports} title="Shift+Alt+O">
              {t("output.organizeImports")}
            </button>
          ) : null}
          {onExport ? (
            <button onClick={onExport} title={t("output.exportTitle")}>
              {t("output.export")}
            </button>
          ) : null}
          <button
            className={`primary ${running ? "run-stop" : ""}`}
            onClick={running ? onStop : onRun}
            title={running ? t("output.stopRun") : undefined}
          >
            {running ? (
              <>
                <span className="run-stop-idle">{t("output.running")}</span>
                <span className="run-stop-hover">{t("output.stopRun")}</span>
              </>
            ) : (
              t("output.run")
            )}
          </button>
        </div>
      </div>
      <div className="panel-stack">
        {findOpen && tab === "output" ? (
          <div
            className="output-find"
            role="search"
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.preventDefault();
                closeFind();
              }
            }}
          >
            <div className={`output-find-input-wrap ${findInvalid ? "invalid" : ""}`}>
              <input
                ref={findInputRef}
                className="output-find-input"
                value={findQuery}
                onChange={(e) => setFindQuery(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") {
                    e.preventDefault();
                    e.currentTarget.select();
                  } else if (e.key === "Escape") {
                    e.preventDefault();
                    closeFind();
                  } else if (e.key === "Enter") {
                    e.preventDefault();
                    stepMatch(e.shiftKey ? -1 : 1);
                  }
                }}
                placeholder={t("output.findPlaceholder")}
                spellCheck={false}
                autoComplete="off"
                aria-label={t("output.findPlaceholder")}
              />
              <span className="output-find-count" aria-live="polite">
                {findInvalid
                  ? t("output.findInvalidRegex")
                  : findMatches.length === 0
                    ? findQuery
                      ? t("output.findNoResults")
                      : ""
                    : t("output.findCount", {
                        current: activeMatch + 1,
                        total: findMatches.length,
                      })}
              </span>
            </div>
            <button
              className={`output-find-toggle ${findCase ? "active" : ""}`}
              onClick={() => setFindCase((v) => !v)}
              title={t("output.findMatchCase")}
              aria-label={t("output.findMatchCase")}
              aria-pressed={findCase}
            >
              Aa
            </button>
            <button
              className={`output-find-toggle ${findWhole ? "active" : ""}`}
              onClick={() => setFindWhole((v) => !v)}
              title={t("output.findWholeWord")}
              aria-label={t("output.findWholeWord")}
              aria-pressed={findWhole}
            >
              <span className="find-whole">
                ab<span className="find-whole-mark" />
              </span>
            </button>
            <button
              className={`output-find-toggle ${findRegex ? "active" : ""}`}
              onClick={() => setFindRegex((v) => !v)}
              title={t("output.findRegex")}
              aria-label={t("output.findRegex")}
              aria-pressed={findRegex}
            >
              .*
            </button>
            <button
              className="output-find-nav"
              onClick={() => stepMatch(-1)}
              disabled={findMatches.length === 0}
              title={t("output.findPrevious")}
              aria-label={t("output.findPrevious")}
            >
              ↑
            </button>
            <button
              className="output-find-nav"
              onClick={() => stepMatch(1)}
              disabled={findMatches.length === 0}
              title={t("output.findNext")}
              aria-label={t("output.findNext")}
            >
              ↓
            </button>
            <button
              className="output-find-close"
              onClick={closeFind}
              title={t("output.findClose")}
              aria-label={t("output.findClose")}
            >
              ✕
            </button>
          </div>
        ) : null}
        <div className={tab === "output" ? "panel-active" : "panel-hidden"}>
          <div className="output" ref={outputRef}>
            {output.length > 0 || pending ? (
              <div className="run-log">
                {output.map((line, i) =>
                  line.kind === "marker" ? (
                    <div
                      className={`run-marker ${line.marker === "start" ? "start" : `end ${line.ok === false ? "fail" : "ok"}`}`}
                      key={i}
                    >
                      <span className="run-marker-line" />
                      <span className="run-marker-badge">
                        {line.marker === "start"
                          ? t("output.runStart")
                          : line.ok === false
                            ? t("output.runEndFail")
                            : t("output.runEndOk")}
                      </span>
                      {typeof line.dur === "number" && line.dur > 0 ? (
                        <span className="run-marker-dur">{formatDur(line.dur)}</span>
                      ) : null}
                      <span className="run-marker-ts">{formatTs(line.ts)}</span>
                      <span className="run-marker-line" />
                    </div>
                  ) : (
                    <div className="run-line" key={i}>
                      <span className="run-line-ts">{formatTs(line.ts)}</span>
                      <span className="run-line-text">{renderFindText(line.text, i)}</span>
                    </div>
                  ),
                )}
                {pending ? (
                  <div className="run-line streaming">
                    <span className="run-line-ts">{formatTs(pending.ts)}</span>
                    <span className="run-line-text">
                      {renderFindText(pending.text, PENDING_LINE)}
                      {running ? <span className="caret" /> : null}
                    </span>
                  </div>
                ) : null}
              </div>
            ) : null}
            {error ? <pre className="err">{renderFindText(error, ERROR_LINE)}</pre> : null}
            {output.length === 0 && !pending && !error ? (
              <span className="hint">{t("output.emptyHint")}</span>
            ) : null}
          </div>
          {saved.length > 0 ? (
            <div className="saved-list">
              <div className="saved-head">{t("output.savedHeader", { count: saved.length })}</div>
              {saved.map((item) => {
                const open = expandedSaved.has(item.id);
                return (
                  <div key={item.id} className="saved-item">
                    <div
                      className="saved-row"
                      role="button"
                      tabIndex={0}
                      onClick={() => toggleSaved(item.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          toggleSaved(item.id);
                        }
                      }}
                      title={t("output.savedDetailTitle")}
                    >
                      <span className={`saved-kind ${item.kind}`}>{item.kind === "page" ? t("output.kindPage") : item.kind === "img" ? t("output.kindImg") : t("output.kindContent")}</span>
                      <span className="saved-name">{item.name}</span>
                      <span className="saved-size">{formatSize(item.size)}</span>
                      <button
                        className="saved-download"
                        onClick={(e) => {
                          e.stopPropagation();
                          downloadSaved(item);
                        }}
                        title={t("output.downloadTitle")}
                      >
                        {t("output.download")}
                      </button>
                      <span className="saved-caret">{open ? "▾" : "▸"}</span>
                    </div>
                    {open ? (
                      <div className="saved-detail">
                        <div className="saved-meta">{t("output.path", { path: item.path })}</div>
                        <pre>{item.content}</pre>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          ) : null}
        </div>
        <div className={tab === "devtools" && devSub === "console" ? "panel-active" : "panel-hidden"}>
          <BrowserConsole
            messages={consoleMessages}
            connected={consoleConnected}
            onClear={onClearConsole}
            onEvaluate={onEvaluate}
          />
        </div>
        <div className={tab === "devtools" && devSub === "elements" ? "panel-active" : "panel-hidden"}>
          <ElementsPanel onHighlight={onHighlight} />
        </div>
        <div className={tab === "devtools" && devSub === "network" ? "panel-active" : "panel-hidden"}>
          <NetworkPanel />
        </div>
        <div className={tab === "devtools" && devSub === "application" ? "panel-active" : "panel-hidden"}>
          <ApplicationPanel />
        </div>
        <div className={tab === "problems" ? "panel-active" : "panel-hidden"}>
          <div className="problems">
            {problems.length === 0 ? (
              <span className="hint">{t("output.noProblems")}</span>
            ) : (
              <ul>
                {problems.map((p, i) => (
                  <li
                    key={i}
                    className={`problem sev-${p.severity}`}
                    onClick={() => onJumpToProblem(p.startLineNumber, p.startColumn)}
                    title={t("output.jumpProblem")}
                  >
                    <span className="sev">{t(SEVERITY_LABEL[p.severity])}</span>
                    <span className="msg">{p.message}</span>
                    <span className="pos">
                      [{p.startLineNumber}, {p.startColumn}]
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

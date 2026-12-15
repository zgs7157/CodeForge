"""CodeForge 应用编排层（纯 Python，不依赖 HTTP / 浏览器 / Qt）。

旧版 `server.py` 把业务编排包在 `http.server` 处理器里；本模块把与界面无关的调度、
项目、账号、引擎、模型逻辑抽成一个可被 Qt 界面直接调用的 ``AppService``。

- 事件：每个任务的进度事件写入 ``task["history"]``，并转发给 ``self.on_event`` 回调；
  Qt 层在回调里把事件转成信号投递到主线程。
- 审批：``self.approver`` 由界面层注入，阻塞等待用户在弹窗里允许 / 拒绝；
  服务层不直接弹窗。
- 后台：引擎预热与健康巡检在守护线程里跑，不再启动回环 HTTP 服务。
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import forge
import llm
import agent as agent_mod
import catalog as catalog_mod
import accounts as accounts_mod
import cloud_auth
from forge import Forge, LEVELS, LANGS

import paths
from paths import APP_ROOT as ROOT, PROJECTS, ARCHIVE_DIR

CLOUD_KEYS = ("engine_mode", "cloud_provider", "cloud_api_key",
              "cloud_base_url", "cloud_model")

CODE_TOTAL = 9
CODE_STEPS = {"plan": 1, "generate": 2, "project": 3, "static": 4,
              "testgen": 5, "test": 6, "repair": 7, "review": 8, "done": 9}

_SCAN_SKIP = {"__pycache__", "node_modules", ".venv", "venv", ".git", "dist", "build"}


def _valid_name(name: str) -> bool:
    return bool(name) and "/" not in name and "\\" not in name and ".." not in name and 1 <= len(name) <= 40


def _zip_for(pdir: Path) -> Path:
    return pdir.parent / (pdir.name + ".zip")


def _dangerous_hit(text: str) -> str | None:
    low = (text or "").lower()
    for pat in agent_mod.DANGEROUS:
        if re.search(pat, low, re.I):
            return pat
    return None


def _scan_project_sources(pdir: Path) -> str:
    chunks = []
    for ext in ("*.py", "*.js", "*.mjs"):
        for f in pdir.rglob(ext):
            if any(part in _SCAN_SKIP for part in f.relative_to(pdir).parts):
                continue
            try:
                chunks.append(f.read_text(encoding="utf-8", errors="ignore"))
            except Exception:
                continue
    return "\n".join(chunks)


class AppService:
    """单例式应用服务；界面层持有一个实例即可。"""

    def __init__(self) -> None:
        self.tasks: dict[str, dict] = {}
        self.agents: dict[str, object] = {}
        self.approvals: dict[str, dict] = {}
        self.engine = {"state": "idle", "message": "未启动", "model": ""}
        self.switch = {"id": None, "phase": "idle", "pct": 0.0, "msg": ""}
        self.running = {"id": None}
        self.run_lock = threading.Lock()
        self.session: dict | None = self._load_session()  # {"name", "bearer", "user"}

        # 界面层注入的回调
        self.on_event: Callable[[dict], None] = lambda ev: None
        self.approver: Callable[[dict], bool] = lambda req: False

        self._booted = False
        self._monitor_stop = threading.Event()

    # ------------------------------------------------------------------ 基础
    def levels(self) -> dict:
        return LEVELS

    def langs(self) -> dict:
        return LANGS

    def start_background(self) -> None:
        """启动引擎预热与健康巡检守护线程（幂等）。"""
        if self._booted:
            return
        self._booted = True
        PROJECTS.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._engine_boot, daemon=True).start()
        threading.Thread(target=self._engine_monitor, daemon=True).start()

    def snapshot(self) -> dict:
        return {"engine": self.engine, "switch": self.switch,
                "running": self.running["id"], "levels": LEVELS, "langs": LANGS}

    # ------------------------------------------------------------------ 事件
    def _emit(self, task: dict, ev: dict) -> None:
        task["history"].append(ev)
        if len(task["history"]) > 500:
            task["history"] = task["history"][-500:]
        try:
            self.on_event(ev)
        except Exception:
            pass

    def _prune(self) -> None:
        now = time.time()
        stale = [tid for tid, t in self.tasks.items()
                 if t.get("finished") and now - t.get("created", now) > 3600]
        for tid in stale:
            self.tasks.pop(tid, None)
        if len(self.tasks) > 20:
            finished = [tid for tid in sorted(self.tasks, key=lambda x: self.tasks[x].get("created", 0))
                        if self.tasks[x].get("finished")]
            for tid in finished[: max(0, len(self.tasks) - 20)]:
                self.tasks.pop(tid, None)

    def _make_task(self, mode: str, requirement: str) -> str:
        tid = uuid.uuid4().hex[:10]
        self.tasks[tid] = {"id": tid, "q": queue.Queue(), "history": [], "finished": False,
                           "canceled": False, "created": time.time(), "forge": None,
                           "agent": None, "result": None, "requirement": requirement,
                           "mode": mode}
        return tid

    # ------------------------------------------------------------------ 引擎
    def _engine_boot(self, log=print) -> None:
        self.engine["state"] = "loading"
        self.engine["message"] = "正在加载本地模型…"
        try:
            msg = llm.SERVER.ensure(log=log)
            llm.SERVER.warm(log=log)
            self.engine["state"] = "ready"
            self.engine["message"] = msg
            names = llm.model_names()
            self.engine["model"] = names[0] if names else ""
        except Exception as e:
            self.engine["state"] = "error"
            self.engine["message"] = str(e)[:800]

    def _engine_monitor(self) -> None:
        while not self._monitor_stop.is_set():
            time.sleep(8)
            try:
                alive = llm.health() is not None
                if self.engine["state"] == "ready" and not alive:
                    self.engine.update({"state": "idle", "message": "推理引擎未运行", "model": ""})
                elif self.engine["state"] == "idle" and alive:
                    names = llm.model_names()
                    self.engine.update({"state": "ready",
                                        "message": f"推理引擎已在运行（{', '.join(names) or '模型已加载'}）",
                                        "model": names[0] if names else ""})
            except Exception:
                pass

    def model_start(self) -> dict:
        if llm.health() is None:
            self.engine.update({"state": "loading", "message": "正在加载本地模型…"})
            threading.Thread(target=self._engine_boot, daemon=True).start()
        else:
            names = llm.model_names()
            self.engine.update({"state": "ready",
                                "message": f"推理引擎已在运行（{', '.join(names) or '模型已加载'}）",
                                "model": names[0] if names else self.engine.get("model", "")})
        return {"ok": True, "engine": self.engine}

    def model_stop(self) -> dict:
        llm.SERVER.stop()
        self.engine.update({"state": "idle", "message": "已停止", "model": ""})
        return {"ok": True}

    def switch_model(self, mid: str) -> None:
        entry = next((e for e in catalog_mod.CATALOG if e["id"] == mid), None)
        if not entry:
            self.switch.update({"id": mid, "phase": "error", "msg": "没有这个模型"})
            return
        label = f"{entry['name']} {entry['quant']}"
        try:
            if entry["file"] not in catalog_mod.local_files():
                self.switch.update({"id": mid, "phase": "download", "pct": 0.0, "msg": "开始下载…"})

                def prog(done, total):
                    pct = (done / total * 100) if total else 0
                    self.switch.update({"pct": round(pct, 1),
                                        "msg": f"下载中 {done/1e9:.2f}/{total/1e9:.2f} GB"})

                catalog_mod.download(entry, prog)
            else:
                self.switch.update({"id": mid, "phase": "download", "pct": 100.0, "msg": "本地已有，跳过下载"})
            self.switch.update({"phase": "apply", "msg": "写入配置…"})
            catalog_mod.apply_model(entry)
            self.switch.update({"phase": "restart", "msg": "重启推理引擎（约 30 秒）…"})
            llm.SERVER.stop()
            time.sleep(1.5)
            msg = llm.SERVER.ensure()
            llm.SERVER.warm()
            names = llm.model_names() or []
            if names and entry["file"] not in " ".join(names):
                raise RuntimeError(f"引擎加载的不是 {entry['file']}（实际：{', '.join(names)}）")
            self.engine.update({"state": "ready", "message": msg, "model": str(catalog_mod.MODELS / entry["file"])})
            self.switch.update({"phase": "done", "pct": 100.0, "msg": f"已切换到 {label}"})
        except Exception as e:
            self.engine.update({"state": "error", "message": str(e)[:400]})
            self.switch.update({"phase": "error", "msg": str(e)[:200]})

    def model_catalog(self) -> dict:
        data = catalog_mod.recommend()
        data["switch"] = dict(self.switch)
        data["engine"] = dict(self.engine)
        data["cloud"] = self.cloud_public()
        return data

    def gpu_info(self) -> dict:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total",
                                  "--format=csv,noheader,nounits"], capture_output=True, text=True,
                                 timeout=6, encoding="utf-8", errors="ignore")
            if out.returncode == 0 and out.stdout.strip():
                name, used, total = [x.strip() for x in out.stdout.strip().splitlines()[0].split(",")]
                return {"name": name, "used": int(used), "total": int(total)}
        except Exception:
            pass
        return {}

    # ------------------------------------------------------------------ 任务
    def start_code(self, requirement: str, language: str = "auto", level: str = "standard") -> str:
        req = (requirement or "").strip()
        if not req:
            raise ValueError("需求不能为空")
        if not self.run_lock.acquire(blocking=False):
            raise RuntimeError("已有任务在运行，请等它结束再发起新任务")
        if self.engine["state"] != "ready":
            threading.Thread(target=self._engine_boot, daemon=True).start()
        tid = self._make_task("code", req)
        threading.Thread(target=self._run_task,
                         args=(tid, req, language or "auto", level or "standard"), daemon=True).start()
        return tid

    def start_agent(self, goal: str, level: str = "standard", policy: str = "ask") -> str:
        g = (goal or "").strip()
        if not g:
            raise ValueError("目标不能为空")
        if not self.run_lock.acquire(blocking=False):
            raise RuntimeError("已有任务在运行，请等它结束再发起新任务")
        tid = self._make_task("agent", g)
        threading.Thread(target=self._run_agent,
                         args=(tid, g, level or "standard", policy or "ask"), daemon=True).start()
        return tid

    def _run_task(self, task_id: str, requirement: str, language: str, level: str) -> None:
        t = self.tasks[task_id]

        def emit(ev: dict) -> None:
            self._emit(t, ev)
            idx = CODE_STEPS.get(ev.get("phase"))
            if idx:
                pass  # 进度展示由界面层按事件阶段渲染

        try:
            self.running["id"] = task_id
            if llm.health() is None:
                self._emit(t, {"phase": "log", "status": "info", "message": "推理引擎未就绪，先加载模型…"})
                llm.SERVER.ensure(log=lambda m: self._emit(t, {"phase": "log", "status": "info", "message": m}))
            f = Forge(requirement, language=language, level=level, emit=emit)
            t["forge"] = f
            result = f.run()
            t["result"] = result
            self._emit(t, {"phase": "result", "status": "ok", "message": "铸造完成", "result": result})
        except Exception as e:
            tb = traceback.format_exc()
            t["error"] = str(e)
            self._emit(t, {"phase": "error", "status": "fail", "message": str(e), "detail": tb[-2500:]})
        finally:
            self.running["id"] = None
            t["finished"] = True
            self._emit(t, {"phase": "__end__", "status": "ok", "message": ""})
            self.run_lock.release()
            self._prune()

    def _run_agent(self, task_id: str, goal: str, level: str, policy: str) -> None:
        t = self.tasks[task_id]

        def emit(ev: dict) -> None:
            self._emit(t, ev)

        def approver(action: str, args: dict) -> bool:
            rid = uuid.uuid4().hex[:10]
            ev = threading.Event()
            req = {"id": rid, "action": action,
                   "args": {k: (str(v)[:500]) for k, v in (args or {}).items()}}
            self.approvals[rid] = {"event": ev, "decision": None, "task": task_id, "kind": "agent"}
            self._emit(t, {"phase": "approval", "status": "pending", "message": f"请求批准：{action}",
                           "request": req})
            ev.wait(timeout=900)
            info = self.approvals.pop(rid, {})
            return info.get("decision") == "allow"

        try:
            self.running["id"] = task_id
            if llm.health() is None:
                self._emit(t, {"phase": "log", "status": "info", "message": "推理引擎未就绪，先加载模型…"})
                llm.SERVER.ensure(log=lambda m: self._emit(t, {"phase": "log", "status": "info", "message": m}))
            ag = agent_mod.Agent(goal, level=level, emit=emit, approver=approver, policy=policy)
            self.agents[task_id] = ag
            t["agent"] = ag
            res = ag.run()
            t["result"] = res
            self._emit(t, {"phase": "result", "status": "ok", "message": "Agent 结束", "result": res})
        except Exception as e:
            tb = traceback.format_exc()
            t["error"] = str(e)
            self._emit(t, {"phase": "error", "status": "fail", "message": str(e), "detail": tb[-2500:]})
        finally:
            self.running["id"] = None
            t["finished"] = True
            self._emit(t, {"phase": "__end__", "status": "ok", "message": ""})
            self.run_lock.release()
            self._prune()

    def cancel(self, task_id: str) -> dict:
        t = self.tasks.get(task_id)
        if not t:
            raise KeyError("任务不存在")
        t["canceled"] = True
        if t.get("forge") is not None:
            t["forge"].cancelled.set()
        ag = t.get("agent")
        if ag is not None:
            ag.cancelled = True
        return {"ok": True}

    def emergency_stop(self) -> dict:
        stopped = 0
        for _, t in self.tasks.items():
            if not t.get("finished"):
                t["canceled"] = True
                if t.get("forge") is not None:
                    t["forge"].cancelled.set()
                ag = t.get("agent")
                if ag is not None:
                    ag.cancelled = True
                stopped += 1
        try:
            llm.SERVER.stop()
        except Exception:
            pass
        self.engine.update({"state": "idle", "message": "已紧急关停", "model": ""})
        return {"ok": True, "stopped": stopped}

    def approve(self, rid: str, decision: str, allow_all: bool = False) -> dict:
        info = self.approvals.get(rid)
        if not info:
            raise KeyError("该请求已失效")
        info["decision"] = "allow" if decision == "allow" else "deny"
        if info.get("kind", "agent") != "run_file" and allow_all:
            info["allow_all"] = True
            ag = self.agents.get(info.get("task"))
            if ag is not None:
                ag.allow_all = True
        info["event"].set()
        return {"ok": True}

    # ------------------------------------------------------------------ 项目
    def projects(self) -> list[dict]:
        items = []
        if PROJECTS.exists():
            for p in sorted(PROJECTS.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                if p.is_dir() and p.name != "_archive":
                    meta = {}
                    mf = p / "codeforge.json"
                    if mf.exists():
                        try:
                            meta = json.loads(mf.read_text(encoding="utf-8"))
                        except Exception:
                            meta = {}
                    items.append({
                        "name": p.name, "path": str(p),
                        "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime)),
                        "level": meta.get("level_label", ""),
                        "tests": meta.get("tests", {}),
                        "zip": _zip_for(p).exists(),
                    })
        return items

    def archive(self) -> list[dict]:
        items = []
        if ARCHIVE_DIR.exists():
            for p in sorted(ARCHIVE_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                if p.is_dir():
                    items.append({"name": p.name,
                                  "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))})
        return items

    def _project_dir(self, name: str) -> Path | None:
        name = (name or "").strip()
        if not _valid_name(name):
            return None
        p = PROJECTS / name
        return p if p.is_dir() else None

    def project_files(self, name: str) -> list[str]:
        pdir = self._project_dir(name)
        if not pdir:
            raise KeyError("项目不存在")
        exts = {".py", ".js", ".mjs", ".html", ".css", ".json", ".md", ".txt"}
        return sorted(p.relative_to(pdir).as_posix() for p in pdir.rglob("*")
                      if p.is_file() and p.suffix.lower() in exts)

    def read_file(self, name: str, rel: str) -> dict:
        pdir = self._project_dir(name)
        if not pdir:
            raise KeyError("项目不存在")
        target = (pdir / rel).resolve()
        if not str(target).startswith(str(pdir.resolve())) or not target.is_file():
            raise KeyError("文件不存在")
        return {"path": rel, "content": target.read_text(encoding="utf-8", errors="ignore"),
                "size": target.stat().st_size}

    def zip_path(self, name: str) -> Path | None:
        pdir = self._project_dir(name)
        if not pdir:
            return None
        zp = _zip_for(pdir)
        return zp if zp.exists() else None

    def rename_project(self, old: str, new: str) -> dict:
        pdir = self._project_dir(old)
        if not pdir:
            raise KeyError("项目不存在")
        new = (new or "").strip()
        if not _valid_name(new):
            raise ValueError("名称不合法：不能含 /、\\、..，1–40 位")
        target = PROJECTS / new
        if target.exists():
            raise ValueError("已存在同名项目")
        pdir.rename(target)
        zp = _zip_for(pdir)
        if zp.exists():
            zp.rename(_zip_for(target))
        return {"ok": True, "name": new}

    def archive_project(self, name: str) -> dict:
        pdir = self._project_dir(name)
        if not pdir:
            raise KeyError("项目不存在")
        ARCHIVE_DIR.mkdir(exist_ok=True)
        target = ARCHIVE_DIR / pdir.name
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        zp = _zip_for(pdir)
        pdir.rename(target)
        if zp.exists():
            zp.rename(_zip_for(target))
        return {"ok": True}

    def unarchive_project(self, name: str) -> dict:
        name = (name or "").strip()
        if not _valid_name(name):
            raise KeyError("归档项目不存在")
        adir = ARCHIVE_DIR / name
        if not adir.is_dir():
            raise KeyError("归档项目不存在")
        target = PROJECTS / name
        if target.exists():
            raise ValueError("已有同名项目，无法恢复")
        adir.rename(target)
        zp = _zip_for(adir)
        if zp.exists():
            zp.rename(_zip_for(target))
        return {"ok": True, "name": name}

    def delete_project(self, name: str) -> dict:
        if not self.session:
            raise PermissionError("请先登录后再删除项目")
        pdir = self._project_dir(name)
        if not pdir:
            raise KeyError("项目不存在")
        shutil.rmtree(pdir, ignore_errors=True)
        zp = _zip_for(pdir)
        if zp.exists():
            zp.unlink()
        return {"ok": True}

    def clear_projects(self) -> dict:
        if not self.session:
            raise PermissionError("请先登录后再清理历史项目")
        count = 0
        if PROJECTS.exists():
            for p in list(PROJECTS.iterdir()):
                if p.is_dir() and p.name != "_archive":
                    shutil.rmtree(p, ignore_errors=True)
                    count += 1
            for z in list(PROJECTS.glob("*.zip")):
                z.unlink()
        return {"ok": True, "deleted": count}

    def open_project(self, name: str) -> None:
        pdir = self._project_dir(name)
        if not pdir:
            raise KeyError("项目不存在")
        os.startfile(str(pdir))  # noqa: S606

    def run_file(self, name: str, entry: str, task_id: str | None = None) -> dict:
        pdir = self._project_dir(name)
        if not pdir:
            raise KeyError("项目不存在")
        entry = (entry or "main.py").strip()
        if "/" in entry or "\\" in entry or ".." in entry:
            raise ValueError("入口文件路径不合法")
        target = (pdir / entry).resolve()
        if not str(target).startswith(str(pdir.resolve())) or not target.is_file():
            raise KeyError("入口文件不存在")
        if entry.endswith(".py"):
            cmd = [sys.executable, "-X", "utf8", entry]
        elif entry.endswith((".js", ".mjs")):
            cmd = ["node", entry]
        else:
            raise ValueError("该文件不支持直接运行")

        src = _scan_project_sources(pdir)
        hit = _dangerous_hit(src)
        if hit:
            raise PermissionError(f"入口源码命中危险命令黑名单，已拦截：{hit}")

        rid = uuid.uuid4().hex[:10]
        ev = threading.Event()
        self.approvals[rid] = {"event": ev, "decision": None, "kind": "run_file", "task": task_id}
        # 审批请求直推界面回调：试运行可能来自已结束或载入的旧项目，任务队列不一定还在消费。
        self.on_event({"phase": "approval", "status": "pending",
                       "message": f"请求试运行：{entry}",
                       "request": {"id": rid, "action": "run_file",
                                   "args": {"entry": entry}}})
        ev.wait(timeout=120)
        info = self.approvals.pop(rid, {})
        if info.get("decision") != "allow":
            raise PermissionError("试运行已被拒绝或审批超时")
        try:
            r = subprocess.run(cmd, cwd=str(pdir), capture_output=True, text=True,
                               encoding="utf-8", errors="ignore", timeout=25)
            return {"ok": True, "code": r.returncode,
                    "output": ((r.stdout or "") + (r.stderr or ""))[-3000:]}
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "运行超时，可能是交互式程序"}

    # ------------------------------------------------------------------ 账号
    @property
    def current_user(self) -> dict | None:
        return self.session.get("user") if self.session else None

    def is_logged_in(self) -> bool:
        return self.session is not None

    def _set_session(self, res: dict) -> dict:
        token = res.get("token") or ""
        user = res.get("user") or {}
        name = user.get("username") or res.get("name") or ""
        self.session = {"name": name, "bearer": token, "user": user}
        self._save_session()
        return self.session

    def _load_session(self) -> dict | None:
        """启动时恢复上次的登录态；令牌失效由 refresh_me 负责清掉。"""
        try:
            if not paths.SESSION_FILE.exists():
                return None
            data = json.loads(paths.SESSION_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("bearer"):
                return data
        except Exception:  # noqa: BLE001 - 缓存坏了就当没登录
            pass
        return None

    def _save_session(self) -> None:
        try:
            if self.session:
                paths.SESSION_FILE.write_text(
                    json.dumps(self.session, ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass

    def _clear_session(self) -> None:
        self.session = None
        try:
            paths.SESSION_FILE.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass

    def login(self, username: str, password: str) -> dict:
        res = cloud_auth.login(username, password)
        return self._set_session(res)

    def register(self, username: str, password: str) -> dict:
        res = cloud_auth.register(username, password)
        return self._set_session(res)

    def logout(self) -> None:
        self._clear_session()

    def refresh_me(self) -> dict | None:
        if not self.session:
            return None
        try:
            self.session["user"] = cloud_auth.me(self.session["bearer"])
            self._save_session()
        except cloud_auth.CloudAuthError as e:
            # 令牌确实失效才清缓存，网络抖动不影响已登录状态
            if getattr(e, "status", 0) in (401, 403):
                self._clear_session()
                return None
        return self.session.get("user") if self.session else None

    def binding(self) -> dict:
        if not self.session:
            raise PermissionError("请先登录")
        return cloud_auth.binding(self.session["bearer"])

    def verification_status(self) -> dict:
        return cloud_auth.verification_status(self.session["bearer"] if self.session else None)

    def change_password(self, old_password: str, new_password: str) -> dict:
        if not self.session:
            raise PermissionError("请先登录")
        if len(new_password) < 6:
            raise ValueError("新密码至少 6 位")
        cloud_auth.change_password(self.session["bearer"], old_password, new_password)
        return {"ok": True}

    def send_email_code(self, email: str) -> dict:
        if not self.session:
            raise PermissionError("请先登录")
        email = (email or "").strip()
        if not email:
            raise ValueError("请输入邮箱")
        res = cloud_auth.send_email_code(self.session["bearer"], email)
        # 后端在未配置邮件服务时返回 sent=False（此时改走密码二次确认）
        return {"ok": True, "sent": bool(res.get("sent", True)),
                "resendAfter": res.get("resendAfter") or 60}

    def bind_email(self, email: str, code: str, current_password: str) -> dict:
        if not self.session:
            raise PermissionError("请先登录")
        cloud_auth.bind_email(self.session["bearer"], (email or "").strip(),
                              (code or "").strip(), current_password)
        self.session["user"] = cloud_auth.me(self.session["bearer"])
        return {"ok": True, "user": self.session["user"]}

    def recover(self, email: str) -> dict:
        email = (email or "").strip()
        if not email:
            raise ValueError("请输入绑定邮箱")
        cloud_auth.recover(email)
        return {"ok": True}

    # ------------------------------------------------------------------ 云配置
    def _cloud_config(self) -> dict:
        cfg = llm.read_config()
        return {k: cfg.get(k, "") for k in CLOUD_KEYS}

    def cloud_public(self) -> dict:
        cfg = self._cloud_config()
        if cfg.get("cloud_api_key"):
            cfg["cloud_api_key"] = "***"
        return cfg

    def update_cloud_config(self, body: dict) -> dict:
        cfg = llm.read_config()
        for k in CLOUD_KEYS:
            if k in body and body[k] is not None:
                if k == "cloud_api_key" and body[k] == "":
                    continue  # 留空不清掉已存的 Key
                cfg[k] = body[k]
        llm.save_config(cfg)
        return self._cloud_config()

    def cloud_test(self) -> dict:
        try:
            out = llm.SERVER.chat([{"role": "user", "content": "回复一个字：好"}],
                                  max_tokens=8, temperature=0.0, timeout=30)
            return {"ok": True, "output": (out or "")[:80]}
        except Exception as e:
            return {"ok": False, "error": str(e)[:400]}

    # ------------------------------------------------------------------ 档案
    def export_profile(self) -> dict:
        if not self.session:
            raise PermissionError("请先登录再导出档案")
        safe_cfg = {k: v for k, v in self._cloud_config().items() if k != "cloud_api_key"}
        bundle = accounts_mod.export_bundle(self.session["name"], safe_cfg)
        return {"ok": True, "bundle": bundle,
                "warning": "档案包含账号凭据，请勿上传或公开分享"}

    def import_profile(self, bundle: dict) -> dict:
        name = accounts_mod.import_bundle(bundle)
        cfg = bundle.get("config") or {}
        if cfg:
            self.update_cloud_config(cfg)
        self.session = {"name": name, "bearer": "", "user": {"username": name}}
        return {"ok": True, "name": name}


# 模块级单例
SERVICE = AppService()

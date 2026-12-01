"""Inventory and apply user-selected Claude privacy cleanup on Windows and macOS."""

import argparse
import contextlib
import csv
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit


DOMAINS = ("claude.ai", "claude.com", "anthropic.com")
PROTECTED = {
    "projects": "个人项目与项目级配置",
    "documents": "文档、下载文件与导出的对话",
    "media": "图片、视频、素材与 Cowork 工作文件",
    "backups": "手动备份、配置备份与同步副本",
    "history": "Claude Code 和 Cowork 的本地会话及历史",
}
GUIDED = {
    "shared-site-data": "在浏览器设置按网站清除共享 Local Storage 和 Service Worker 数据",
    "extension": "通过扩展自己的设置检查和退出 Claude in Chrome",
    "os-credentials": "在系统界面核对 Claude 专属凭据、保存的密码与环境配置",
    "startup-uninstall": "核对 Claude 后台任务、原生通信和安装来源，再单独选择相应操作",
}
CHROMIUM = {
    "windows": {
        "Chrome": ("AppData/Local/Google/Chrome/User Data", ("chrome",)),
        "Edge": ("AppData/Local/Microsoft/Edge/User Data", ("msedge",)),
        "Chromium": ("AppData/Local/Chromium/User Data", ("chromium",)),
        "Brave": ("AppData/Local/BraveSoftware/Brave-Browser/User Data", ("brave",)),
    },
    "macos": {
        "Chrome": ("Library/Application Support/Google/Chrome", ("google chrome",)),
        "Edge": ("Library/Application Support/Microsoft Edge", ("microsoft edge",)),
        "Chromium": ("Library/Application Support/Chromium", ("chromium",)),
        "Brave": ("Library/Application Support/BraveSoftware/Brave-Browser", ("brave browser",)),
    },
}
DESKTOP_BUSY = ("claude", "claude desktop", "chrome-native-host")
CODE_BUSY = DESKTOP_BUSY + ("claude-code", "claude-cli", "code", "visual studio code", "cursor")
ACCOUNT_FIELDS = ("oauthAccount", "primaryOrgId")
IDENTITY_FIELDS = ("machineID", "userID", "remoteControlMachineId")
CREDENTIAL_FIELDS = ("claudeAiOauth", "oauthAccount", "accessToken", "refreshToken", "apiKey", "authToken")
DESKTOP_FIELDS = ("lastKnownAccountUuid", "bootSideSessions", "sshTransportFlagLastAnswer")
PROFILE_NAME = re.compile(r"(?:Default|Guest Profile|Profile [0-9]+)\Z")
INDEXED_DB = re.compile(r"https?_([A-Za-z0-9.-]+)_[0-9]+\.indexeddb\.(?:leveldb|blob)\Z")
RETRY_FILE = re.compile(r"1p_failed_events[.-][A-Za-z0-9_.-]+\.jsonl?\Z")


class CleanupError(Exception):
    pass


@dataclass(frozen=True)
class Layout:
    home: Path
    platform: str
    config_dir: Path | None = None
    browser_roots: tuple[Path, ...] = ()
    browser_processes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Item:
    kind: str
    path: Path
    label: str
    impact: str
    processes: tuple[str, ...]
    snapshot: tuple
    fields: tuple[str, ...] = ()
    metadata: dict = field(default_factory=dict)

    @property
    def id(self):
        return hashlib.sha256(f"{self.kind}\0{self.path}".encode("utf-8")).hexdigest()[:16]

    def public(self):
        return {"id": self.id, "kind": self.kind, "path": str(self.path),
                "label": self.label,
                "recommendation": "可选，单独选择" if self.kind in {"identity", "identity-file"} else "建议，等待选择",
                "impact": self.impact,
                **self.metadata}


@dataclass
class Inventory:
    items: list[Item] = field(default_factory=list)
    protected: dict = field(default_factory=lambda: PROTECTED.copy())
    backups: list[dict] = field(default_factory=list)
    unverified: list[dict] = field(default_factory=list)

    def public(self):
        return {"items": [item.public() for item in self.items], "protected": self.protected,
                "backup_candidates": self.backups, "guided": GUIDED, "unverified": self.unverified}


@dataclass(frozen=True)
class Plan:
    items: tuple[Item, ...]
    confirmation: str

    def public(self):
        return {"items": [item.public() for item in self.items], "confirmation": self.confirmation}


def is_target_host(host):
    host = (host or "").casefold().lstrip(".")
    return any(host == domain or host.endswith("." + domain) for domain in DOMAINS)


def is_target_partition(site):
    try:
        url = urlsplit(site or "")
        return url.scheme in ("http", "https") and is_target_host(url.hostname)
    except ValueError:
        return False


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def verified_path(home, path):
    if not path.is_absolute() or not path.is_relative_to(home) or path == home or ".." in path.parts:
        raise CleanupError("路径必须位于当前用户目录内")
    for component in (*reversed(path.parents), path):
        if is_link(component.lstat()):
            raise CleanupError("路径存在符号链接或 Windows 重解析点")
    if path.resolve(strict=True) != path:
        raise CleanupError("解析后的路径与所选路径不一致")
    return path


def stat_stamp(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns


def protected_name(name):
    return bool(re.search(r"(?:^|[._ -])(?:backup|backups|archive|snapshot)(?:$|[._ -])", name, re.I)
                or Path(name).suffix.casefold() in {".bak", ".zip", ".7z", ".rar", ".docx", ".pptx", ".xlsx"})


def snapshot(home, path, kind):
    path = verified_path(home, path)
    info = path.lstat()
    if kind in {"origin", "cache"}:
        if not stat.S_ISDIR(info.st_mode):
            raise CleanupError("预期这里是应用专用目录")
        entries = []
        pending = [path]
        while pending:
            for child in pending.pop().iterdir():
                child_info = child.lstat()
                if (is_link(child_info) or child_info.st_dev != info.st_dev or protected_name(child.name)
                        or not (stat.S_ISDIR(child_info.st_mode) or stat.S_ISREG(child_info.st_mode))):
                    raise CleanupError("专用目录内含链接、跨卷、备份或其他需单查的条目")
                entries.append((str(child.relative_to(path)), stat_stamp(child_info)))
                if len(entries) > 20000:
                    raise CleanupError("目录较大，请单独核对")
                if stat.S_ISDIR(child_info.st_mode):
                    pending.append(child)
        return stat_stamp(info), tuple(sorted(entries))
    if not stat.S_ISREG(info.st_mode):
        raise CleanupError("预期这里是普通文件")
    if kind == "cookies":
        if info.st_nlink != 1:
            raise CleanupError("Cookie 数据库存在硬链接副本，请单独核对")
        siblings = []
        for suffix in ("-wal", "-journal", "-shm"):
            journal = path.with_name(path.name + suffix)
            try:
                journal_info = verified_path(home, journal).lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(journal_info.st_mode) or journal_info.st_nlink != 1 or journal_info.st_size:
                raise CleanupError("Cookie 数据库仍有事务日志，请完全退出应用后再核对")
            siblings.append((suffix, stat_stamp(journal_info)))
        return stat_stamp(info), tuple(siblings)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return stat_stamp(info), digest.hexdigest()


def read_json(path):
    if path.stat().st_size > 16 * 1024 * 1024:
        raise CleanupError("配置文件较大，请单独核对")
    try:
        with path.open(encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (ValueError, RecursionError):
        raise CleanupError("配置文件无法解析") from None
    if not isinstance(data, dict):
        raise CleanupError("配置文件的结构未知")
    return data


def cookie_rows(db):
    columns = {row[1] for row in db.execute("PRAGMA table_info(cookies)")}
    if "host_key" not in columns:
        raise CleanupError("无法识别 Cookie 数据库结构")
    partition = "top_frame_site_key" if "top_frame_site_key" in columns else "''"
    return [(rowid, is_target_host(host), is_target_partition(site))
            for rowid, host, site in db.execute(f"SELECT rowid, host_key, {partition} FROM cookies")]


def cookie_metadata(path):
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        rows = cookie_rows(db)
    return {"target_cookies": sum(direct for _, direct, _ in rows),
            "partitioned_cookies": sum(partition and not direct for _, direct, partition in rows)}


def add_candidate(audit, layout, path, kind, label, impact, processes, fields=()):
    try:
        observed = snapshot(layout.home, path, kind)
        metadata = {}
        if kind == "cookies":
            metadata = cookie_metadata(path)
            if not any(metadata.values()):
                return
        if kind in {"json", "identity"}:
            current = read_json(path)
            fields = tuple(name for name in fields if name in current or
                           (kind == "identity" and name in {"machineID", "userID"}))
            if not fields:
                return
            metadata = {"fields": list(fields)}
        if observed != snapshot(layout.home, path, kind):
            raise CleanupError("检查期间内容发生变化，请重新盘点")
        audit.items.append(Item(kind, path, label, impact, processes, observed, fields, metadata))
    except FileNotFoundError:
        return
    except (OSError, sqlite3.Error, CleanupError) as error:
        audit.unverified.append({"path": str(path), "status": "未核实",
                                 "reason": str(error) if isinstance(error, CleanupError) else type(error).__name__})


def children(audit, home, path):
    try:
        return sorted(verified_path(home, path).iterdir())
    except FileNotFoundError:
        return []
    except (OSError, CleanupError) as error:
        audit.unverified.append({"path": str(path), "status": "未核实",
                                 "reason": str(error) if isinstance(error, CleanupError) else type(error).__name__})
        return []


def visit_site_profile(audit, layout, profile, label, processes):
    for candidate in (profile / "Network/Cookies", profile / "Cookies"):
        add_candidate(audit, layout, candidate, "cookies", f"{label} 的 Claude Cookie",
                      "清除目标域及目标站点分区的会话，可能退出登录", processes)
    for path in children(audit, layout.home, profile / "IndexedDB"):
        match = INDEXED_DB.fullmatch(path.name)
        if match and is_target_host(match.group(1)):
            add_candidate(audit, layout, path, "origin", f"{label} 的 Claude IndexedDB",
                          "删除该站点本地数据库，可能移除本地草稿与离线状态", processes)


def add_logs(audit, layout, folder, processes):
    for child in children(audit, layout.home, folder):
        if (re.fullmatch(r"[A-Za-z0-9_. -]+\.(?:log|jsonl)", child.name, re.I)
                and not protected_name(child.name)):
            add_candidate(audit, layout, child, "file", "Claude 诊断日志",
                          "删除本地排查记录", processes)


def inventory(layout):
    if layout.platform not in CHROMIUM:
        raise CleanupError("当前版本支持 Windows 和 macOS")
    audit = Inventory()
    home = layout.home
    config = layout.config_dir or home / ".claude"
    code_configs = [home / ".claude.json"]
    if config != home / ".claude":
        code_configs.append(config / ".claude.json")
    for code_config in code_configs:
        add_candidate(audit, layout, code_config, "json", "Claude Code 账户缓存",
                      "移除指定账户字段，保留其他设置和项目记录", CODE_BUSY, ACCOUNT_FIELDS)
        add_candidate(audit, layout, code_config, "identity", "Claude Code 应用本地标识重置",
                      "为 machineID 和 userID 生成新的 32 字节随机值，已有远程控制标识也会变化", CODE_BUSY, IDENTITY_FIELDS)
    add_candidate(audit, layout, config / ".credentials.json", "json", "Claude Code 本机登录凭据",
                  "移除 Claude 登录字段，重新使用时可能需要登录", CODE_BUSY, CREDENTIAL_FIELDS)
    for child in children(audit, home, config / "telemetry"):
        if RETRY_FILE.fullmatch(child.name) and not protected_name(child.name):
            add_candidate(audit, layout, child, "file", "Claude Code 遥测重试记录",
                          "删除本机尚待重试的诊断记录", CODE_BUSY)

    backup_dirs = [home / ".claude/backups"]
    if config != home / ".claude":
        backup_dirs.append(config / "backups")
    backups = [path for path in children(audit, home, home / ".claude") if path.name.startswith(".claude.json.backup")]
    backups.extend(home.glob(".claude.json.backup*"))
    for folder in backup_dirs:
        backups.extend(path for path in children(audit, home, folder) if path.name.startswith(".claude.json.backup"))
    backups.extend(path for path in children(audit, home, config) if path.name.startswith(".claude.json.backup"))
    for path in sorted(set(backups)):
        try:
            checked = verified_path(home, path)
            data = read_json(checked)
            markers = list(set(data).intersection(ACCOUNT_FIELDS + CREDENTIAL_FIELDS))
            audit.backups.append({"path": str(path), "account_or_credential_fields": sorted(markers)})
        except (OSError, CleanupError):
            audit.backups.append({"path": str(path), "status": "保留，内容未核实"})

    if layout.platform == "windows":
        local = home / "AppData/Local"
        packaged = local / "Packages/Claude_pzs8sxrjxfjjc/LocalCache"
        desktop_roots = (home / "AppData/Roaming/Claude", local / "Claude-Data/claude_pzs8sxrjxfjjc",
                         packaged / "Roaming/Claude")
        add_logs(audit, layout, packaged / "Local/Claude/logs", DESKTOP_BUSY)
        add_logs(audit, layout, local / "Claude/Logs", DESKTOP_BUSY)
        add_candidate(audit, layout, local / "Temp/ClaudeSetup.log", "file", "Claude 安装日志",
                      "删除本地安装排查记录", DESKTOP_BUSY)
    else:
        desktop_roots = (home / "Library/Application Support/Claude",)
        add_logs(audit, layout, home / "Library/Logs/Claude", DESKTOP_BUSY)
        add_candidate(audit, layout, home / "Library/Caches/Claude", "cache", "Claude 专用缓存",
                      "应用可能重新生成缓存", DESKTOP_BUSY)

    for root in desktop_roots:
        add_candidate(audit, layout, root / "config.json", "json", "Claude Desktop 账户缓存",
                      "清除上次账户和登录状态缓存，保留其他桌面设置", DESKTOP_BUSY, DESKTOP_FIELDS)
        for name in ("ant-device-registry.json", "ant-did", "ccd-ids.json", "remote-control-state.json"):
            add_candidate(audit, layout, root / name, "identity-file", "Claude Desktop 应用标识缓存",
                          "移除应用专属标识缓存，应用后续可能重新创建标识", DESKTOP_BUSY)
        for cache in ("Cache", "Code Cache", "GPUCache", "Crashpad", "sentry"):
            add_candidate(audit, layout, root / cache, "cache", f"Claude Desktop {cache}",
                          "删除应用专用缓存或诊断文件", DESKTOP_BUSY)
        visit_site_profile(audit, layout, root, "Claude Desktop", DESKTOP_BUSY)

    for label, (relative, processes) in CHROMIUM[layout.platform].items():
        for profile in children(audit, home, home / relative):
            if PROFILE_NAME.fullmatch(profile.name):
                visit_site_profile(audit, layout, profile, f"{label} {profile.name}", processes)
    for browser_root in layout.browser_roots:
        guards = layout.browser_processes
        for relative, known in CHROMIUM[layout.platform].values():
            if browser_root in (home / relative, *(home / relative / name for name in ("Default", "Guest Profile"))):
                guards = tuple(sorted(set(guards) | set(known)))
        if PROFILE_NAME.fullmatch(browser_root.name):
            visit_site_profile(audit, layout, browser_root, "自定义浏览器配置", guards)
        else:
            for profile in children(audit, home, browser_root):
                if PROFILE_NAME.fullmatch(profile.name):
                    visit_site_profile(audit, layout, profile, f"自定义浏览器 {profile.name}", guards)
    audit.items = sorted({item.id: item for item in audit.items}.values(), key=lambda item: (item.label, str(item.path)))
    return audit


def plan(layout, selection):
    if not selection or len(set(selection)) != len(selection):
        raise CleanupError("请提供至少一个不同的清单编号")
    items = {item.id: item for item in inventory(layout).items}
    if set(selection) - items.keys():
        raise CleanupError("选择含未核实、已变化或仅适用手动确认的条目，请重新盘点")
    chosen = tuple(items[key] for key in sorted(selection))
    source = [(item.id, item.snapshot, item.fields, item.processes, item.metadata) for item in chosen]
    digest = hashlib.sha256(json.dumps(source, sort_keys=True).encode("utf-8")).hexdigest()[:24]
    return Plan(chosen, digest)


def running_applications(platform):
    command = ["tasklist.exe", "/FO", "CSV", "/NH"] if platform == "windows" else ["/bin/ps", "-A", "-o", "comm="]
    try:
        output = subprocess.run(command, capture_output=True, check=True, text=True, errors="replace", timeout=8).stdout
    except (OSError, subprocess.SubprocessError):
        raise CleanupError("无法确认应用进程状态，请使用只读盘点或系统设置") from None
    names = [row[0] for row in csv.reader(output.splitlines()) if len(row) >= 2] if platform == "windows" else output.splitlines()
    if not names:
        raise CleanupError("进程清单不可用")
    return {Path(name.strip()).name.casefold() for name in names}


def is_running(names, guarded):
    return any(name == app or name == app + ".exe" or name.startswith(app + " ")
               for name in names for app in guarded)


def clear_cookies(path):
    uri = path.as_uri() + "?mode=rw"
    with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=2, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            rows = cookie_rows(db)
            selected = [key for key, direct, partition in rows if direct or partition]
            retained = {key for key, direct, partition in rows if not direct and not partition}
            db.executemany("DELETE FROM cookies WHERE rowid = ?", ((key,) for key in selected))
            remaining = cookie_rows(db)
            if set(remaining) != {(key, False, False) for key in retained}:
                raise CleanupError("删除结果未通过事务内校验")
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise
    return {"removed": len(selected), "retained": len(retained), "remaining_targets": 0}


def clear_json(path, fields, home, observed, replacements=None):
    data = read_json(path)
    for key in fields:
        data.pop(key, None)
    data.update(replacements or {})
    mode = stat.S_IMODE(path.lstat().st_mode)
    fd, temporary = tempfile.mkstemp(prefix=".claude-local-cleanup-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        if snapshot(home, path, "json") != observed:
            raise CleanupError("写入前配置发生变化，请重新预览")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    verified = read_json(path)
    if set(fields).intersection(verified) or any(verified.get(key) != value for key, value in (replacements or {}).items()):
        raise CleanupError("复查发现目标字段再次出现")
    return {"removed_fields": list(fields)}


def apply(layout, selection, confirmation):
    approved = plan(layout, selection)
    if not hmac.compare_digest(approved.confirmation, confirmation):
        raise CleanupError("预览确认码不匹配或文件已变化，请重新预览")
    results = []
    processed = set()
    for item in approved.items:
        if item.id in processed:
            continue
        group = tuple(sibling for sibling in approved.items
                      if sibling.path == item.path and sibling.kind in {"json", "identity"}) if item.kind in {"json", "identity"} else (item,)
        processed.update(sibling.id for sibling in group)
        try:
            if not item.processes:
                raise CleanupError("请先用 --browser-process 指定该自定义配置实际使用的浏览器进程")
            names = running_applications(layout.platform)
            if is_running(names, item.processes):
                results.extend({"id": sibling.id, "path": str(sibling.path), "status": "blocked",
                                "reason": "应用仍在运行，请正常退出后重新预览"} for sibling in group)
                continue
            if item.snapshot != snapshot(layout.home, item.path, item.kind):
                raise CleanupError("预览之后内容发生变化，请重新盘点")
            detail = {}
            if item.kind in {"json", "identity"}:
                removed = tuple(key for sibling in group if sibling.kind == "json" for key in sibling.fields)
                replacements = {key: secrets.token_hex(32) for sibling in group
                                if sibling.kind == "identity" for key in sibling.fields}
                detail = clear_json(item.path, removed, layout.home, item.snapshot, replacements)
                detail["reset_fields"] = list(replacements)
            elif item.kind == "cookies":
                detail = clear_cookies(item.path)
            else:
                if item.kind in {"origin", "cache"}:
                    shutil.rmtree(item.path)
                else:
                    item.path.unlink()
                if item.path.exists():
                    raise CleanupError("清理后路径仍在")
            results.extend({"id": sibling.id, "path": str(sibling.path), "status": "cleared", "detail": detail} for sibling in group)
        except (OSError, sqlite3.Error, CleanupError) as error:
            results.extend({"id": sibling.id, "path": str(sibling.path), "status": "not_completed",
                            "reason": str(error) if isinstance(error, CleanupError) else type(error).__name__} for sibling in group)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-dir", type=Path, help="当前用户目录内已确认的 Claude Code 配置目录")
    parser.add_argument("--chromium-root", action="append", type=Path, default=[], help="已确认的浏览器用户数据目录，可重复指定")
    parser.add_argument("--browser-process", action="append", default=[], help="自定义浏览器的实际进程名称，可重复指定")
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("audit", help="只读列出建议项、保留项和未知项")
    for action in ("plan", "apply"):
        command = subs.add_parser(action)
        command.add_argument("--select", action="append", required=True, metavar="ID")
        if action == "apply":
            command.add_argument("--confirm", required=True, metavar="CODE")
    args = parser.parse_args(argv)
    platform = {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)
    home = Path.home().resolve()
    configured = args.config_dir or os.environ.get("CLAUDE_CONFIG_DIR")
    layout = Layout(home, platform, Path(configured).expanduser().absolute() if configured else None,
                    tuple(path.expanduser().absolute() for path in args.chromium_root),
                    tuple(name.casefold() for name in args.browser_process))
    try:
        if args.action == "audit":
            output = inventory(layout).public()
        elif args.action == "plan":
            output = plan(layout, args.select).public()
        else:
            output = apply(layout, args.select, args.confirm)
            print(json.dumps(output, ensure_ascii=False, indent=2))
            return 0 if all(row["status"] == "cleared" for row in output) else 1
    except CleanupError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

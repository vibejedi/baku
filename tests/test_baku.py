import json
from datetime import datetime, timedelta

import pytest

from baku import config
from baku.agent import Agent
from baku.tools import diagnostics, files, finance, load_all, reminders


@pytest.fixture(autouse=True)
def baku_home(tmp_path, monkeypatch):
    monkeypatch.setenv("BAKU_HOME", str(tmp_path / "home"))
    for var in ("BAKU_TIER", "BAKU_MODEL"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def desktop(tmp_path):
    d = tmp_path / "Desktop"
    d.mkdir()
    for name in ("report.pdf", "photo.JPG", "budget.xlsx", "setup.exe", "mystery.xyz",
                 "Chrome.lnk", "desktop.ini"):
        (d / name).write_text(name)
    (d / "Existing").mkdir()
    return d


# --- config -----------------------------------------------------------------

def test_tier_follows_vram():
    assert config.pick_tier(vram_mb=8192).name == "gpu"
    assert config.pick_tier(vram_mb=8192).image_gen
    assert config.pick_tier(vram_mb=0).name == "cpu"
    assert not config.pick_tier(vram_mb=0).image_gen


def test_assistant_is_only_on_the_gpu_tier(monkeypatch):
    assert config.pick_tier(vram_mb=8192).agent
    assert config.pick_tier(vram_mb=8192).model == "qwen3:8b"
    assert not config.pick_tier(vram_mb=0).agent
    monkeypatch.setenv("BAKU_MODEL", "custom:1b")  # an experiment can still switch one on
    assert config.pick_tier(vram_mb=0).agent


def test_tier_and_model_overrides(monkeypatch):
    monkeypatch.setenv("BAKU_TIER", "cpu")
    monkeypatch.setenv("BAKU_MODEL", "custom:1b")
    tier = config.pick_tier(vram_mb=8192)
    assert (tier.name, tier.model) == ("cpu", "custom:1b")


# --- files ------------------------------------------------------------------

def test_scan_ignores_shortcuts_and_system_files(desktop):
    result = files.scan_folder(str(desktop))
    assert result["file_count"] == 5
    assert result["by_category"] == {
        "Documents": 1, "Images": 1, "Spreadsheets": 1, "Installers": 1, "Other": 1,
    }


def test_plan_moves_nothing(desktop):
    before = sorted(p.name for p in desktop.iterdir())
    plan = files.plan_organize(str(desktop))
    assert plan["move_count"] == 5
    assert sorted(p.name for p in desktop.iterdir()) == before


def test_apply_then_undo_roundtrip(desktop):
    before = sorted(p.name for p in desktop.iterdir())
    plan = files.plan_organize(str(desktop))
    assert files.apply_organize_plan(plan["plan_id"])["moved"] == 5
    assert (desktop / "Documents" / "report.pdf").read_text() == "report.pdf"
    assert (desktop / "Images" / "photo.JPG").exists()
    assert (desktop / "Chrome.lnk").exists()  # shortcut left alone
    assert files.undo_last_organize()["restored"] == 5
    assert sorted(p.name for p in desktop.iterdir()) == before


def test_apply_never_overwrites(desktop):
    (desktop / "Documents").mkdir()
    (desktop / "Documents" / "report.pdf").write_text("older file")
    plan = files.plan_organize(str(desktop))
    files.apply_organize_plan(plan["plan_id"])
    assert (desktop / "Documents" / "report.pdf").read_text() == "older file"
    assert (desktop / "Documents" / "report (2).pdf").read_text() == "report.pdf"


def test_unknown_plan_and_bad_folder(tmp_path):
    with pytest.raises(ValueError):
        files.apply_organize_plan("plan-nope")
    with pytest.raises(ValueError):
        files.scan_folder(str(tmp_path / "missing"))


# --- reminders --------------------------------------------------------------

def test_reminder_lifecycle():
    past = (datetime.now() - timedelta(hours=1)).isoformat(timespec="minutes")
    future = (datetime.now() + timedelta(days=1)).isoformat(timespec="minutes")
    a = reminders.add_reminder("Pay rent", past)
    reminders.add_reminder("Dentist", future)
    listed = reminders.list_reminders()
    assert [r["title"] for r in listed] == ["Pay rent", "Dentist"]
    assert [r["overdue"] for r in listed] == [True, False]
    assert [r["title"] for r in reminders.due_now()] == ["Pay rent"]
    assert reminders.complete_reminder(a["id"])["completed"]
    assert not reminders.complete_reminder(a["id"])["completed"]
    assert [r["title"] for r in reminders.list_reminders()] == ["Dentist"]


def test_reminder_rejects_bad_date():
    with pytest.raises(ValueError):
        reminders.add_reminder("x", "next tuesday")


# --- finance ----------------------------------------------------------------

def test_monthly_summary():
    finance.add_transaction("income", 30000, "Salary", day="2026-11-05")
    finance.add_transaction("expense", 1200.50, "Food", day="2026-11-06")
    finance.add_transaction("expense", 300.25, "food", day="2026-11-07")
    finance.add_transaction("expense", 8000, "rent", day="2026-11-01")
    finance.add_transaction("expense", 999, "food", day="2026-10-31")  # other month
    s = finance.monthly_summary("2026-11")
    assert s["income"] == 30000
    assert s["expenses"] == 9500.75
    assert s["net"] == 20499.25
    assert s["expenses_by_category"] == {"rent": 8000, "food": 1500.75}


def test_transaction_validation():
    with pytest.raises(ValueError):
        finance.add_transaction("expense", -5, "food")
    with pytest.raises(ValueError):
        finance.add_transaction("gift", 5, "food")


# --- diagnostics ------------------------------------------------------------

def test_system_health_shape():
    h = diagnostics.system_health()
    assert h["ram_total_gb"] > 0 and h["disks"] and len(h["top_by_ram"]) > 0


def test_find_large_files(tmp_path):
    (tmp_path / "big.bin").write_bytes(b"0" * 3 * 1024 * 1024)
    (tmp_path / "small.txt").write_text("hi")
    found = diagnostics.find_large_files(str(tmp_path), min_mb=1)
    assert [f["path"].endswith("big.bin") for f in found] == [True]


# --- agent ------------------------------------------------------------------

class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def chat(self, messages, tools=None):
        self.seen.append(messages)
        return self.replies.pop(0)


def call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"function": {"name": name, "arguments": args}}]}


def test_agent_runs_tool_and_returns_answer(desktop):
    llm = FakeLLM([call("scan_folder", path=str(desktop)), {"role": "assistant", "content": "5 files!"}])
    agent = Agent(llm, confirm=lambda t, a: False)
    assert agent.ask("what's on my desktop?") == "5 files!"
    tool_msg = llm.seen[1][-1]
    assert tool_msg["role"] == "tool" and json.loads(tool_msg["content"])["file_count"] == 5


def test_agent_blocks_unconfirmed_changes(desktop):
    plan = files.plan_organize(str(desktop))
    llm = FakeLLM([call("apply_organize_plan", plan_id=plan["plan_id"]),
                   {"role": "assistant", "content": "ok, left as is"}])
    agent = Agent(llm, confirm=lambda t, a: False)
    agent.ask("tidy up")
    assert "declined" in llm.seen[1][-1]["content"]
    assert (desktop / "report.pdf").exists()


def test_agent_survives_bad_tool_calls():
    llm = FakeLLM([call("no_such_tool"), call("add_reminder", title="x", due="garbage"),
                   {"role": "assistant", "content": "sorry"}])
    assert Agent(llm, confirm=lambda t, a: True).ask("hi") == "sorry"
    assert "error" in llm.seen[2][-1]["content"]


def test_every_state_changing_tool_requires_confirmation():
    needs = {n for n, t in load_all().items() if t.confirm}
    assert needs == {"apply_organize_plan", "undo_last_organize", "start_defender_quick_scan",
                     "end_process", "clean_temp_files", "set_switch", "set_brightness",
                     "set_power_mode", "set_cpu_power_limit"}


def test_end_process_closes_only_the_named_program():
    import subprocess, sys
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        import psutil
        name = psutil.Process(child.pid).name()
        with pytest.raises(ValueError):
            diagnostics.end_process(child.pid, "something-else.exe")
        assert child.poll() is None
        assert diagnostics.end_process(child.pid, name)["ended"]
        assert child.wait(timeout=5) is not None
        assert not diagnostics.end_process(child.pid, name)["ended"]
    finally:
        child.kill()


def test_end_process_refuses_baku_itself():
    import os, psutil
    with pytest.raises(ValueError):
        diagnostics.end_process(os.getpid(), psutil.Process().name())


def test_clean_folder_only_removes_old_files(tmp_path):
    import os, time
    old, new = tmp_path / "old.tmp", tmp_path / "sub" / "new.tmp"
    new.parent.mkdir()
    old.write_bytes(b"0" * 2 * 1024 * 1024)
    new.write_text("fresh")
    os.utime(old, (time.time() - 10 * 86400,) * 2)
    result = diagnostics.clean_folder(str(tmp_path), older_than_days=7)
    assert (result["deleted_files"], result["freed_mb"]) == (1, 2)
    assert not old.exists() and new.exists()


def test_recommendations_are_read_only_and_point_at_real_tools():
    tools = load_all()
    for rec in diagnostics.health_recommendations():
        assert rec["problem"] and rec["recommendation"]
        assert rec["fix_tool"] is None or tools[rec["fix_tool"]].confirm


def test_new_health_tools():
    assert "has_battery" in diagnostics.battery_status()
    net = diagnostics.network_usage(seconds=0.2)
    assert net["sample_seconds"] == 0.2 and isinstance(net["adapters"], list)
    assert "has_nvidia_gpu" in diagnostics.gpu_status()


def test_parse_gpu_csv_handles_unsupported_readings():
    text = "NVIDIA GeForce RTX 5060 Laptop GPU, 61, 34, 48.20, [N/A], 3120, 8151\n"
    assert diagnostics.parse_gpu_csv(text) == [{
        "name": "NVIDIA GeForce RTX 5060 Laptop GPU", "temperature_c": 61.0, "load_percent": 34.0,
        "power_watts": 48.2, "fan_percent": None, "vram_used_mb": 3120.0, "vram_total_mb": 8151.0,
    }]


# --- app server -------------------------------------------------------------

import time
import urllib.error
import urllib.request

from baku import server


class AppClient:
    def __init__(self, llm):
        self.session = server.Session(llm=llm)
        self.http, self.url, self.token = server.start_server(0, self.session)

    def call(self, path, body=None, token=None, host=None):
        headers = {"X-Baku-Token": self.token if token is None else token}
        if host:
            headers["Host"] = host
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def wait(self, test, seconds=5):
        end = time.time() + seconds
        while time.time() < end:
            state = self.call("api/state?since=0")[1]
            if test(state):
                return state
            time.sleep(0.05)
        raise AssertionError(f"timed out; last state: {state}")


@pytest.fixture
def app():
    clients = []

    def make(replies):
        clients.append(AppClient(FakeLLM(replies)))
        return clients[-1]
    yield make
    for c in clients:
        c.http.shutdown()


def test_app_serves_page_and_rejects_outsiders(app):
    c = app([])
    page = urllib.request.urlopen(c.url, timeout=10).read().decode()
    assert "Baku" in page and c.token in page
    assert c.call("api/status")[0] == 200
    assert c.call("api/status", token="wrong")[0] == 403
    assert c.call("api/chat", {"text": "hi"}, token="wrong")[0] == 403
    assert c.call("api/status", host="evil.example")[0] == 403  # another site pointed at localhost


def test_app_chat_round_trip(app, desktop):
    c = app([call("scan_folder", path=str(desktop)),
             {"role": "assistant", "content": "<think>hmm</think>5 files!"}])
    assert c.call("api/chat", {"text": "what's on my desktop?"})[0] == 200
    state = c.wait(lambda s: not s["busy"] and s["total"] >= 3)
    assert [(m["role"], m["text"]) for m in state["messages"]] == [
        ("user", "what's on my desktop?"), ("tool", "scan_folder"), ("baku", "5 files!")]
    assert c.call("api/chat", {"text": ""})[0] == 400


@pytest.mark.parametrize("allow", [True, False])
def test_app_changes_wait_for_the_owner(app, desktop, allow):
    plan = files.plan_organize(str(desktop))
    c = app([call("apply_organize_plan", plan_id=plan["plan_id"]),
             {"role": "assistant", "content": "done"}])
    c.call("api/chat", {"text": "tidy up"})
    pending = c.wait(lambda s: s["pending"])["pending"]
    assert pending["tool"] == "apply_organize_plan"
    assert "Move 5 files" in pending["summary"] and "report.pdf  ->  Documents" in pending["summary"]
    assert (desktop / "report.pdf").exists()  # nothing moved while waiting
    assert c.call("api/chat", {"text": "second"})[0] == 409  # one turn at a time
    assert c.call("api/confirm", {"id": "wrong", "allow": True})[0] == 409
    assert c.call("api/confirm", {"id": pending["id"], "allow": allow})[0] == 200
    c.wait(lambda s: not s["busy"])
    assert (desktop / "Documents" / "report.pdf").exists() == allow


def test_app_reports_model_failures(app):
    class Broken:
        def chat(self, messages, tools=None):
            raise server.LLMError("Ollama is not running")
    c = AppClient(Broken())
    try:
        c.call("api/chat", {"text": "hi"})
        state = c.wait(lambda s: not s["busy"] and s["total"] == 2)
        assert state["messages"][1]["role"] == "error"
    finally:
        c.http.shutdown()


def test_app_health_snapshot_and_smoke():
    snap = server.health_snapshot()
    assert "error" not in snap["health"] and isinstance(snap["recommendations"], list)
    assert server.smoke_test() == 0


# --- controls ---------------------------------------------------------------

import sys

from baku.tools import controls


@pytest.fixture
def demo_controls(monkeypatch):
    monkeypatch.setattr(controls, "_backend", controls.DemoControls())


def test_controls_apply_validates_and_clamps(demo_controls):
    assert controls.apply("wifi", False)["wifi"] == {"available": True, "on": False}
    assert controls.apply("bluetooth", "true")["bluetooth"]["on"] is True
    assert controls.apply("brightness", 0)["brightness"]["percent"] == 5
    assert controls.apply("cpu_limit", 10)["cpu_limit"]["percent"] == 30
    assert controls.apply("power_mode", "efficiency")["power_mode"]["mode"] == "efficiency"
    with pytest.raises(ValueError):
        controls.apply("power_mode", "turbo")
    with pytest.raises(ValueError):
        controls.apply("fans", 100)


def test_control_tools_report_the_changed_setting(demo_controls):
    assert controls.set_switch("camera", False) == {"available": True, "on": False}
    assert controls.set_cpu_power_limit(80) == {"available": True, "percent": 80}
    assert set(controls.device_controls()) == {
        "wifi", "bluetooth", "camera", "microphone", "brightness", "power_mode", "cpu_limit"}
    with pytest.raises(ValueError):
        controls.set_switch("fans", True)


def test_guid_round_trip():
    for text in controls.POWER_MODES.values():
        assert str(controls._GUID.parse(text)) == text


def test_app_controls_and_live_readings(app, demo_controls):
    c = app([])
    assert c.call("api/controls")[1]["wifi"]["on"] is True
    code, state = c.call("api/control", {"name": "wifi", "value": False})
    assert code == 200 and state["wifi"]["on"] is False
    assert c.call("api/control", {"name": "power_mode", "value": "turbo"})[0] == 400
    assert c.call("api/control", {"name": "wifi", "value": True}, token="wrong")[0] == 403
    c.http.sampler.sample(__import__("psutil").net_io_counters(), 2.0)
    live = c.call("api/live")[1]
    assert 0 <= live["cpu"] <= 100 and live["history"]["ram"] and "down_kbps" in live["net"]


def test_agent_switch_changes_need_permission(demo_controls):
    flip = {"role": "assistant", "content": "",
            "tool_calls": [{"function": {"name": "set_switch", "arguments": {"name": "wifi", "on": False}}}]}
    llm = FakeLLM([flip, {"role": "assistant", "content": "left on"}])
    Agent(llm, confirm=lambda t, a: False).ask("turn off wifi")
    assert controls.get_state()["wifi"]["on"] is True


@pytest.mark.skipif(sys.platform != "win32", reason="real Windows settings")
def test_windows_controls_read_without_crashing():
    state = controls.WindowsControls().state()
    assert set(state) == {"wifi", "bluetooth", "camera", "microphone", "brightness",
                          "power_mode", "cpu_limit"}
    for name, value in state.items():
        assert value["available"] or value["note"], name
    print("windows control state:", state)


@pytest.mark.skipif(sys.platform != "win32", reason="real Windows settings")
def test_windows_camera_privacy_switch_round_trip():
    win = controls.WindowsControls()
    before = win._privacy("camera")["on"]
    try:
        win.set("camera", False)
        assert win._privacy("camera")["on"] is False
        win.set("camera", True)
        assert win._privacy("camera")["on"] is True
    finally:
        win.set("camera", before)


@pytest.mark.skipif(sys.platform != "win32", reason="real Windows settings")
def test_windows_cpu_limit_round_trip():
    win = controls.WindowsControls()
    before = win._cpu_limit()
    if not before["available"]:
        pytest.skip(before["note"])
    try:
        win.set("cpu_limit", 85)
        assert win._cpu_limit()["percent"] == 85
    finally:
        win.set("cpu_limit", before["percent"])


def test_app_serves_the_mascot_loop_with_byte_ranges(app):
    c = app([])
    for name, kind in (("baku.png", "image/png"), ("baku.mp4", "video/mp4"), ("baku.webm", "video/webm")):
        with urllib.request.urlopen(c.url + name, timeout=10) as r:
            assert r.status == 200 and r.headers["Content-Type"] == kind and len(r.read()) > 1000
    req = urllib.request.Request(c.url + "baku.mp4", headers={"Range": "bytes=10-19"})
    with urllib.request.urlopen(req, timeout=10) as r:
        assert r.status == 206 and len(r.read()) == 10
        assert r.headers["Content-Range"].startswith("bytes 10-19/")


# --- node and machine id ----------------------------------------------------

from baku import node


def test_node_starts_unlinked_and_never_guesses():
    st = node.status()
    assert st["linked"] is False and st["machine_id"] is None
    assert st["bonded"] is None and st["rewards"]["available"] is False


def test_node_link_and_unlink():
    st = node.link(" NAGA-0042 ", "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU")
    assert st["linked"] and st["machine_id"] == "NAGA-0042" and st["wallet"].startswith("7xKX")
    assert node.status()["machine_id"] == "NAGA-0042"
    assert node.unlink()["linked"] is False


@pytest.mark.parametrize("secret", [
    "abandon ability able about above absent absorb abstract absurd abuse access accident",
    "0x" + "ab" * 32,
    "f" * 64,
])
def test_node_refuses_secrets(secret):
    with pytest.raises(node.SecretRefused):
        node.link(secret)
    with pytest.raises(node.SecretRefused):
        node.link("NAGA-1", secret)
    assert not node.status()["linked"]


def test_node_rejects_malformed_input():
    with pytest.raises(ValueError):
        node.link("")
    with pytest.raises(ValueError):
        node.link("id with spaces")
    with pytest.raises(ValueError):
        node.link("NAGA-1", "not a wallet!")


def test_app_node_endpoints(app):
    c = app([])
    assert c.call("api/node")[1]["linked"] is False
    code, st = c.call("api/node/link", {"machine_id": "NAGA-7"})
    assert code == 200 and st["machine_id"] == "NAGA-7"
    assert c.call("api/node/link", {"machine_id": "f" * 64})[0] == 400
    assert c.call("api/node/link", {"machine_id": "NAGA-8"}, token="wrong")[0] == 403
    assert c.call("api/node/unlink", {})[1]["linked"] is False


# --- devices without the assistant ------------------------------------------

@pytest.fixture
def lite(monkeypatch):
    monkeypatch.setenv("BAKU_TIER", "cpu")
    client = AppClient(None)
    yield client
    client.http.shutdown()


def test_lite_app_has_no_assistant(lite):
    status = lite.call("api/status")[1]
    assert status["agent"] is False and status["model"] is None
    assert lite.call("api/chat", {"text": "hello"})[0] == 409
    assert lite.call("api/state?since=0")[1]["messages"] == []
    assert "error" not in lite.call("api/health")[1]["health"]


def test_lite_actions_ask_before_changing_anything(lite, desktop):
    code, plan = lite.call("api/action", {"tool": "plan_organize", "args": {"path": str(desktop)}})
    assert code == 200 and plan["result"]["move_count"] == 5  # read-only: runs straight away
    args = {"plan_id": plan["result"]["plan_id"]}
    asked = lite.call("api/action", {"tool": "apply_organize_plan", "args": args})[1]
    assert asked["needs_confirm"] and "report.pdf" in asked["summary"]
    assert (desktop / "report.pdf").exists()  # nothing moved yet
    done = lite.call("api/action", {"tool": "apply_organize_plan", "args": args, "confirmed": True})[1]
    assert done["result"]["moved"] == 5 and (desktop / "Documents" / "report.pdf").exists()
    assert lite.call("api/action", {"tool": "undo_last_organize", "args": {}, "confirmed": True})[1]["result"]["restored"] == 5


def test_lite_actions_reject_bad_requests(lite):
    assert lite.call("api/action", {"tool": "no_such_tool", "args": {}})[0] == 400
    assert lite.call("api/action", {"tool": "plan_organize", "args": {"path": "/no/such/folder"}})[0] == 400
    assert lite.call("api/action", {"tool": "plan_organize", "args": {}}, token="wrong")[0] == 403


def test_lite_reminders_and_money(lite):
    add = {"tool": "add_reminder", "args": {"title": "Pay rent", "due": "2030-01-05T09:00"}}
    assert lite.call("api/action", add)[0] == 200
    assert [r["title"] for r in lite.call("api/action", {"tool": "list_reminders", "args": {}})[1]["result"]] == ["Pay rent"]
    spend = {"tool": "add_transaction", "args": {"kind": "expense", "amount": 120.5, "category": "Food"}}
    assert lite.call("api/action", spend)[0] == 200
    assert lite.call("api/action", {"tool": "monthly_summary", "args": {}})[1]["result"]["expenses"] == 120.5


def test_folder_names_resolve(tmp_path, monkeypatch):
    monkeypatch.setattr(files.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(files.sys, "platform", "linux")  # skip the Windows registry lookup
    (tmp_path / "Downloads").mkdir()
    assert files.scan_folder("downloads")["folder"] == str((tmp_path / "Downloads").resolve())

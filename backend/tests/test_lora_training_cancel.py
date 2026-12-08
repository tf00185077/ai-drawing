import ctypes
import os
import sys
import time
from ctypes import wintypes
from threading import Event
from types import SimpleNamespace

import pytest

from app.db import database
from app.db.models import LoraTrainingJob
from app.services import lora_trainer


@pytest.mark.skipif(os.name != "nt", reason="Windows trainer process tree")
def test_cancelling_windows_trainer_waits_for_its_descendant_to_exit(tmp_path, monkeypatch):
    # Use a handle to the test's exact child, including during cleanup of the failure case.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)

    child_code = "import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)"
    launcher_code = "import subprocess, sys; sys.exit(subprocess.call([sys.executable, '-c', *sys.argv[1:]]))"
    ready_file = tmp_path / "child-pid"
    monkeypatch.setattr(lora_trainer, "_children", [])
    trainer = lora_trainer._run_training_subprocess(
        argv=(sys.executable, "-c", launcher_code, child_code, str(ready_file)),
        sd_scripts_path=tmp_path,
    )
    child_handle = None
    try:
        deadline = time.monotonic() + 5
        child_pid = ""
        while time.monotonic() < deadline and trainer.poll() is None:
            if ready_file.exists():
                child_pid = ready_file.read_text()
                if child_pid:
                    break
            time.sleep(0.02)
        assert child_pid.isdecimal(), "the test trainer did not start its child"
        child_handle = kernel.OpenProcess(0x100001, False, int(child_pid))  # SYNCHRONIZE | PROCESS_TERMINATE
        assert child_handle

        trainer.terminate()
        trainer.wait(timeout=5)

        assert kernel.WaitForSingleObject(child_handle, 0) == 0
    finally:
        if child_handle:
            if kernel.WaitForSingleObject(child_handle, 0) != 0:
                kernel.TerminateProcess(child_handle, 1)
                kernel.WaitForSingleObject(child_handle, 5000)
            kernel.CloseHandle(child_handle)
        if trainer.poll() is None:
            trainer.kill()
            trainer.wait(timeout=5)
        if trainer.stdout:
            trainer.stdout.close()


def test_clear_queue_leaves_active_training_nonterminal_until_worker_finishes(client, monkeypatch):
    cancellation_requested = Event()
    active = SimpleNamespace(job_id="active-training")
    queued = SimpleNamespace(job_id="queued-training")
    running = SimpleNamespace(
        job=active,
        proc=SimpleNamespace(terminate=cancellation_requested.set, wait=lambda *, timeout: None),
    )
    monkeypatch.setattr(lora_trainer, "_running", running)
    monkeypatch.setattr(lora_trainer, "_queue", [queued])
    with database.SessionLocal.begin() as session:
        session.add_all([
            LoraTrainingJob(job_id=active.job_id, folder="active", status="running", stage="training"),
            LoraTrainingJob(job_id=queued.job_id, folder="queued", status="queued", stage="queued"),
        ])

    response = client.post("/api/lora-train/clear")

    assert response.status_code == 200
    assert response.json()["cleared"] == 2
    assert cancellation_requested.is_set()
    active_status = client.get(f"/api/lora-train/jobs/{active.job_id}").json()
    assert (active_status["status"], active_status["stage"]) == ("running", "cancelling")
    queued_status = client.get(f"/api/lora-train/jobs/{queued.job_id}").json()
    assert queued_status["status"] == "cancelled"

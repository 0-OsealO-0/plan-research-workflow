"""No DSH execution. Synthetic runtime failures and preview life cycle."""
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
from unittest.mock import patch
import dsh_local as dsh
import studio


def check():
    spec=dict(files=[],task="合成任务")
    project=Path("synthetic")
    tickets=studio.Confirmations()
    with patch.object(dsh,"probe",return_value=dict(ready=True)), patch.object(dsh.subprocess,"run") as run:
        for result,expected in [
            (TimeoutExpired("node",240),"240 秒"),
            (OSError("private"),"无法启动"),
            (CompletedProcess([],1,b"private",b"private"),"进程返回失败"),
            (CompletedProcess([],0,b"   "),"空白"),
            (CompletedProcess([],0,bytes([255])),"编码"),
            (CompletedProcess([],0,b"a"*64001),"64000"),
        ]:
            run.side_effect=[result]
            try:
                dsh.ask(spec)
            except dsh.DshFailure as exc:
                assert expected in str(exc) and "private" not in str(exc)
            else:
                raise AssertionError(expected)
        assert run.call_count==6
    approved=dict(ticket=tickets.issue(project,spec),confirmed=spec)
    tickets.consume(project,approved)
    expired=dict(ticket=tickets.issue(project,spec),confirmed=spec)
    changed=dict(ticket=tickets.issue(project,spec),confirmed={})
    other=dict(ticket=tickets.issue(Path("other"),spec),confirmed=spec)
    for payload in (approved,changed,other,expired):
        try:
            with patch.object(studio.time,"monotonic",return_value=float("inf") if payload is expired else 0):
                tickets.consume(project,payload)
        except ValueError:
            continue
        raise AssertionError("preview should have been rejected")
    print("boundary OK")


if __name__=="__main__":
    check()

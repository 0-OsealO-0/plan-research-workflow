"""Run only with a temporary Windows profile folder, loopback stub and synthetic text."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import base64
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import studio
import mentor_api
import dsh_local

KEY="sk-SYNTH-ONLY-83cd7c12"


class Mock(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((payload,self.headers.get("Authorization")=="Bearer "+KEY))
        self.send_response(self.server.code)
        if self.server.code==307:
            self.send_header("Location","/redirected")
        self.end_headers()
        answer=KEY if self.server.echo else "模拟回复"
        self.wfile.write(json.dumps({"choices":[{"message":{"content":answer}}]}).encode())


def blocked(call):
    try:
        call()
    except ValueError as e:
        assert KEY not in str(e)
        return
    raise AssertionError("expected rejection")


def local_snapshot(root):
    """The autosaved draft is intentional. Check for new copies, not its absence."""
    files={}
    needles=[KEY.encode(),KEY.encode("utf-16le"),base64.b64encode(KEY.encode()),
             KEY[:8].encode(),KEY[-8:].encode(),b"Bearer sk-SYNTH"]
    for path in root.rglob("*"):
        if path.is_file():
            raw=path.read_bytes()
            assert not any(n in raw for n in needles),path.name
            files[path.relative_to(root)]=hashlib.sha256(raw).digest()
    return files


def run(root,http,stub,shots):
    url=f"http://127.0.0.1:{stub.server_port}/v1/chat/completions"
    path=root/"key.bin"
    profile=dict(op="set",url=url,model="demo",key=KEY)
    for bad in ("http://example.com/chat/completions","https://key@example.com/chat/completions",
                url+"?key=test",url+"#secret","http://127.0.0.1.example.com/chat/completions"):
        blocked(lambda:mentor_api.endpoint(bad))
    settings=mentor_api.Settings(path)
    token=settings.change(profile)["handle"]
    assert not path.exists()
    blocked(lambda:mentor_api.Settings(path).snapshot(token))
    settings.change(dict(profile,persist=True))
    assert set(local_snapshot(root))=={Path("key.bin")}
    blocked(lambda:settings.snapshot(token))
    stored=mentor_api.Settings(path)
    active=stored.snapshot(stored.change(dict(op="load"))["handle"])
    assert active[-1]==KEY
    path.write_bytes(b"not an encrypted record")
    blocked(lambda:settings.change(dict(op="load")))
    stored.change(dict(op="forget"))
    assert not path.exists()
    before=local_snapshot(root)
    with patch.object(mentor_api.http.client.HTTPConnection,"request",side_effect=TimeoutError) as req:
        blocked(lambda:mentor_api.send(active,{}))
        assert req.call_count==1 and local_snapshot(root)==before
    for code in (401,429,500,307,200):
        stub.code=code
        stub.echo=True
        n=len(stub.calls)
        blocked(lambda:mentor_api.send(active,{}))
        assert len(stub.calls)==n+1 and local_snapshot(root)==before
    stub.calls.clear()
    stub.echo=False
    with sync_playwright() as pw,patch.object(dsh_local,"ask",side_effect=AssertionError) as mock:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport=dict(width=1160,height=920))
        page.set_default_timeout(7000)
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>window.copied=t}})")
        page.goto("http://"+http.local)
        page.click("#trial summary")
        if shots:
            page.screenshot(path=str(shots/"start.png"),full_page=True)
        page.click("#tryIdea")
        page.wait_for_selector("#welcome:not([hidden])")
        assert "保持不变" in page.input_value("#draft")
        page.click("#back")
        page.click("#trial summary")
        page.click("#tryData")
        page.wait_for_selector("#run")
        assert page.input_value("#dataset")=="demo"
        page.click("#run")
        page.wait_for_selector("#chart div")
        assert "RMSE" in page.input_value("#metric")
        page.click("#back")
        page.click("#trial summary")
        page.click("#tryDraft")
        page.wait_for_selector("#welcome:not([hidden])")
        page.click("#diagnose")
        page.wait_for_selector("#report:has-text('不一致')")
        page.fill("#draft",page.input_value("#draft").replace("21ms","12ms"))
        page.click("#diagnose")
        page.wait_for_selector("#report")
        assert "不一致" not in page.inner_text("#report")
        page.click("#back")
        page.wait_for_function("() => document.querySelectorAll('#projects .projectOpen').length === 3")
        assert page.locator("#projects .projectOpen").count()==3
        assert page.locator("#projects .projectMore").count()==3
        page.fill("#raw","下周交课程报告")
        page.click("#start")
        page.click("#create")
        page.fill("#draft","草稿不发送")
        page.click("#mentor")
        page.fill("#question","从哪里开始？")
        assert page.input_value("#channel")=="manual"
        page.click("#prepare")
        page.wait_for_selector("#copyTask")
        assert page.evaluate("proposal.type==='manual' && !proposal.ticket")
        page.click("#copyTask")
        copy=page.evaluate("window.copied")
        assert "从哪里开始" in copy and "草稿不发送" not in copy
        if shots:
            page.locator("#mentorPane").screenshot(path=str(shots/"manual.png"))
        page.fill("#pasted","先确定一项可以观察的指标。")
        page.click("#usePaste")
        page.click("#retain")
        page.wait_for_selector("#unresolved:has-text('1 个')")
        page.select_option("#channel","api")
        page.fill("#question","第二个问题")
        page.fill("#endpoint",url)
        page.fill("#modelName","test-model")
        page.fill("#secret",KEY)
        page.click("#applyApi")
        page.wait_for_selector("#configStatus:has-text('临时')")
        assert not page.input_value("#secret")
        baseline=local_snapshot(root)
        assert baseline
        page.click("#testApi")
        page.wait_for_selector("#consent")
        assert json.loads(page.text_content("#spec"))["messages"][0]["content"]=="只回复 OK。"
        page.click("#dismiss")
        assert not stub.calls and local_snapshot(root)==baseline
        for status in (401,429,500,"timeout"):
            stub.code=status if isinstance(status,int) else 200
            page.click("#prepare")
            page.wait_for_selector("#consent")
            before_count=len(stub.calls)
            if status=="timeout":
                with patch.object(mentor_api.http.client.HTTPConnection,"request",side_effect=TimeoutError) as req:
                    page.click("#send")
                    page.wait_for_selector("#retry")
                    assert req.call_count==1 and len(stub.calls)==before_count
            else:
                page.click("#send")
                page.wait_for_selector("#retry")
                assert len(stub.calls)==before_count+1
                assert "草稿不发送" not in str(stub.calls[-1])
            assert local_snapshot(root)==baseline
            assert page.evaluate("window.copied")==copy
            assert KEY not in page.inner_text("body")
        print("Cancel, 401, 429, 500, timeout: unchanged app files and mock clipboard")
        stub.calls.clear()
        stub.code=200
        page.click("#testApi")
        page.click("#send")
        page.wait_for_selector("#configStatus:has-text('有效格式')")
        assert len(stub.calls)==1
        page.click("#prepare")
        page.wait_for_selector("#consent")
        stale=page.evaluate("({...proposal.request,ticket:proposal.ticket})")
        page.fill("#modelName","replacement")
        assert not page.is_visible("#consent")
        page.fill("#secret",KEY)
        page.click("#applyApi")
        page.click("#prepare")
        page.wait_for_selector("#consent")
        page.evaluate("p=>tool('apiSend',p).then(()=>{throw Error('old config')},()=>true)",stale)
        assert len(stub.calls)==1
        body=json.loads(page.text_content("#spec"))
        assert body["model"]=="replacement" and "第二个问题" in str(body)
        assert not any(x in str(body) for x in ("草稿不发送","可以观察",KEY))
        if shots:
            page.locator("#mentorPane").screenshot(path=str(shots/"api.png"))
        saved=page.evaluate("({...proposal.request,ticket:proposal.ticket})")
        page.evaluate("document.querySelector('#send').click();document.querySelector('#send').click()")
        page.wait_for_selector("#reply:has-text('模拟回复')")
        assert len(stub.calls)==2 and stub.calls[-1]==(body,True)
        page.evaluate("p=>tool('apiSend',p).then(()=>{throw Error('replayed')},()=>true)",saved)
        assert len(stub.calls)==2
        page.click("#forgetApi")
        page.wait_for_selector("#configStatus:has-text('已清除')")
        assert not http.settings.active and not mock.called and not errors,errors
        assert KEY not in page.content()
        assert all(KEY.encode() not in p.read_bytes() for p in root.rglob("*") if p.is_file())
        browser.close()


if __name__=="__main__":
    with TemporaryDirectory() as t,studio.server(Path(t)) as http,ThreadingHTTPServer(("127.0.0.1",0),Mock) as stub:
        stub.calls=[]
        for service in (http,stub):
            Thread(target=service.serve_forever,daemon=True).start()
        try:
            run(Path(t),http,stub,Path(sys.argv[1]) if len(sys.argv)>1 else None)
        finally:
            http.shutdown()
            stub.shutdown()
    print("Manual + local API + Windows credential lifecycle OK")

"""One local service, one active endpoint. Never return a credential to the browser."""
import ctypes as ct
from ctypes import wintypes as wt
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import threading
from urllib.parse import urlsplit

from dsh_local import PREFIX


class Blob(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("ptr", ct.c_void_p)]


def protect(raw, decrypt=False):
    buf = ct.create_string_buffer(raw)
    src = Blob(len(raw), ct.addressof(buf))
    dst = Blob()
    crypt = ct.windll.crypt32
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not fn(ct.byref(src), None, None, None, None, 1, ct.byref(dst)):
        raise OSError("Windows protection unavailable")
    try:
        return ct.string_at(dst.ptr, dst.size)
    finally:
        ct.memset(dst.ptr, 0, dst.size)
        ct.windll.kernel32.LocalFree(ct.c_void_p(dst.ptr))


def endpoint(url):
    if not isinstance(url,str) or len(url)>512 or not re.fullmatch(
            r"https?://[A-Za-z0-9.\-\[\]:]+(?:/[a-zA-Z0-9._~/-]*)?",url):
        raise ValueError("请填写完整的服务地址，不含密钥、查询参数或账号。")
    try:
        u=urlsplit(url)
        port=u.port
        if not u.hostname or port==0 or ".." in u.path or "//" in u.path:
            raise ValueError()
        if u.scheme=="http" and u.hostname not in ("127.0.0.1","::1"):
            raise ValueError()
        if not u.path.endswith("/chat/completions"):
            raise ValueError()
    except ValueError:
        raise ValueError("需要完整的 HTTPS 地址，以 /chat/completions 结尾。仅本机回环 IP 可用 HTTP。") from None
    return u


def validate(url,model,key):
    u=endpoint(url)
    if not re.fullmatch(r"[\w.:/-]{1,160}",model):
        raise ValueError("请填写服务商提供的模型名称。")
    if not key and u.hostname in ("127.0.0.1","::1"):
        return
    if not re.fullmatch(r"[!-~]{1,1024}",key):
        raise ValueError("请检查 API Key，只有本机模型可留空。")
    if key in url or key in model:
        raise ValueError("请只在密钥框填写 API Key。")


class Settings:
    def __init__(self,path):
        self.path=Path(path)
        self.lock=threading.Lock()
        self.active=None

    def change(self,p):
        with self.lock:
            op=p["op"]
            if op=="forget":
                self.active=None
                try:
                    self.path.unlink(missing_ok=True)
                except OSError:
                    raise ValueError("已清除内存配置，但未能删除本机文件。") from None
                return {}
            if op=="load":
                try:
                    url,model,key=json.loads(protect(self.path.read_bytes(),True))
                except Exception:
                    raise ValueError("无法读取本机配置。请检查是否保存过，或重新填写。") from None
            elif op=="set":
                url,model,key=(p[k].strip() for k in ("url","model","key"))
            else:
                raise ValueError("未知配置操作")
            validate(url,model,key)
            saved=op=="load" or p.get("persist") is True
            if op=="set" and saved:
                try:
                    encrypted=protect(json.dumps([url,model,key]).encode())
                    self.path.parent.mkdir(parents=True,exist_ok=True)
                    tmp=self.path.with_suffix("."+secrets.token_hex(8)+".tmp")
                    tmp.write_bytes(encrypted)
                    os.replace(tmp,self.path)
                except Exception:
                    raise ValueError("Windows 加密保存失败，未应用新配置。") from None
            handle=secrets.token_hex(24)
            self.active=(handle,url,model,key)
            return dict(handle=handle,url=url,model=model,saved=saved)

    def snapshot(self,handle):
        with self.lock:
            if not self.active or handle!=self.active[0]:
                raise ValueError("配置已失效，请重新应用并预览。")
            return self.active


def packet(config,spec):
    handle,url,model,key=config
    text="只回复 OK。" if spec is None else PREFIX+json.dumps(spec,ensure_ascii=False)
    if len(text)>48000 or (key and key in text):
        raise ValueError("内容过长或含当前密钥，已停止。请检查问题及所选材料。")
    body=dict(model=model,messages=[dict(role="user",content=text)],stream=False)
    return dict(url=url,handle=handle,body=body)


def send(config,body):
    _,url,_,key=config
    u=endpoint(url)
    headers={"Content-Type":"application/json"}
    if key:
        headers["Authorization"]="Bearer "+key
    conn=None
    try:
        cls=http.client.HTTPSConnection if u.scheme=="https" else http.client.HTTPConnection
        conn=cls(u.hostname,u.port,timeout=45)
        conn.request("POST",u.path,json.dumps(body,ensure_ascii=False).encode(),headers)
        response=conn.getresponse()
        status=response.status
        if status==200:
            raw=response.read(512001)
            if len(raw)>512000:
                raise RuntimeError()
            answer=json.loads(raw)["choices"][0]["message"]["content"]
            if not isinstance(answer,str) or not answer.strip() or len(answer)>64000:
                raise RuntimeError()
            if key and any(part in answer for part in (key,key[:8],key[-8:])):
                raise RuntimeError()
            return answer.strip()
    except (socket.timeout,TimeoutError):
        raise ValueError("等待超时，服务可能已计费。请先检查服务端记录。") from None
    except ssl.SSLError:
        raise ValueError("安全连接失败，请检查地址和证书。") from None
    except Exception:
        raise ValueError("无法连接或回复格式异常。请检查服务地址和模型兼容性。") from None
    finally:
        if conn:
            conn.close()
    if 300<=status<400:
        raise ValueError("服务要求跳转，已停止。请核对最终地址。")
    if status in (401,403):
        raise ValueError("认证未通过，请检查密钥与模型权限。")
    if status==429:
        raise ValueError("服务限流或额度不足，未重发。")
    raise ValueError("服务未返回有效回答，请核对模型与服务状态。")

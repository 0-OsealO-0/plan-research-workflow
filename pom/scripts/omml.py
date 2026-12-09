# -*- coding: utf-8 -*-
"""omml.py — 内置 LaTeX 子集 → OMML（Word 公式对象）。

不依赖 pandoc / LibreOffice / Office：把 `$$...$$` 里常见的 LaTeX 子集
转成 m:oMath。覆盖不到的命令**不猜**：原样保留在公式里，并通过
unsupported 集合报给调用方。

用法：
    xml, unsupported = to_omml(r"\frac{a}{b} + \\alpha x^2")
    xml 是 m:oMath 内部 XML（不含外层标签）；unsupported 是未识别命令名集合。
"""
import re
from pathlib import Path
from typing import Optional

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ",
    "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}
OPS = {
    "times": "×", "cdot": "·", "pm": "±", "mp": "∓", "div": "÷",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠",
    "approx": "≈", "equiv": "≡", "propto": "∝", "infty": "∞",
    "partial": "∂", "nabla": "∇", "to": "→", "rightarrow": "→",
    "leftarrow": "←", "in": "∈", "notin": "∉", "subset": "⊂", "cup": "∪",
    "cap": "∩", "forall": "∀", "exists": "∃", "angle": "∠", "circ": "∘",
    "degree": "°", "ldots": "…", "cdots": "⋯", "prime": "′",
}
NARY = {"sum": "∑", "int": "∫", "prod": "∏", "iint": "∬"}
FUNCS = {"sin", "cos", "tan", "cot", "sec", "csc", "log", "ln", "lg",
         "exp", "max", "min", "lim", "sup", "inf", "det", "dim", "arg"}


def _esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _run(text, normal=False):
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if normal else ""
    return f'<m:r>{sty}<m:t xml:space="preserve">{_esc(text)}</m:t></m:r>'


class _P:
    def __init__(self, src):
        self.s = src
        self.i = 0
        self.bad = set()

    def eof(self):
        return self.i >= len(self.s)

    def peek(self):
        return self.s[self.i] if not self.eof() else ""

    def seq(self, stop_at_brace=False):
        out = []
        while not self.eof():
            c = self.peek()
            if stop_at_brace and c == "}":
                break
            if c == "{":
                self.i += 1
                inner = self.seq(True)
                if self.peek() == "}":
                    self.i += 1
                out.append("".join(inner))
                continue
            if c == "\\":
                out.append(self.command())
                continue
            if c in "_^":
                out.append(self.script(out.pop() if out else ""))
                continue
            if c in " \t":
                self.i += 1
                continue
            m = re.match(r"[0-9]+(?:\.[0-9]+)?", self.s[self.i:])
            if m:
                self.i += len(m.group(0))
                out.append(_run(m.group(0), normal=True))
                continue
            if c.isalpha():
                self.i += 1
                out.append(_run(c))
                continue
            self.i += 1
            out.append(_run(c, normal=True))
        return out

    def braced(self):
        """取一个参数：{...} 或单个字符。"""
        if self.peek() == "{":
            self.i += 1
            inner = self.seq(True)
            if self.peek() == "}":
                self.i += 1
            return "".join(inner)
        if self.eof():
            return ""
        c = self.s[self.i]
        if c == "\\":
            return self.command()
        self.i += 1
        return _run(c)

    def script(self, base):
        sub = sup = ""
        while self.peek() and self.peek() in "_^":
            kind = self.s[self.i]
            self.i += 1
            arg = self.braced()
            if kind == "_":
                sub = arg
            else:
                sup = arg
        if sub and sup:
            return (f"<m:sSubSup><m:e>{base}</m:e><m:sub>{sub}</m:sub>"
                    f"<m:sup>{sup}</m:sup></m:sSubSup>")
        if sub:
            return f"<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>"
        return f"<m:sSup><m:e>{base}</m:e><m:sup>{sup}</m:sup></m:sSup>"

    def command(self):
        self.i += 1
        m = re.match(r"[A-Za-z]+", self.s[self.i:])
        if not m:
            self.i += 1
            return _run(self.s[self.i - 1], normal=True)
        name = m.group(0)
        self.i += len(name)
        if name == "frac":
            a, b = self.braced(), self.braced()
            return f"<m:f><m:num>{a}</m:num><m:den>{b}</m:den></m:f>"
        if name == "sqrt":
            deg = ""
            if self.peek() == "[":
                j = self.s.find("]", self.i)
                if j > 0:
                    raw = self.s[self.i + 1:j]
                    self.i = j + 1
                    deg = _P(raw).seq()[0] if raw.strip() else ""
            body = self.braced()
            if deg:
                return (f"<m:rad><m:radPr><m:degHide m:val=\"0\"/></m:radPr>"
                        f"<m:deg>{deg}</m:deg><m:e>{body}</m:e></m:rad>")
            return f"<m:rad><m:radPr><m:degHide m:val=\"1\"/></m:radPr><m:e>{body}</m:e></m:rad>"
        if name == "text" or name == "mathrm" or name == "mathbf":
            body = self.braced()
            body = re.sub(r"<[^>]+>", "", body)
            return _run(body, normal=(name != "mathrm"))
        if name in NARY:
            ch = NARY[name]
            e = self.braced() if self.peek() == "{" else ""
            node = (f"<m:nary><m:naryPr><m:chr m:val=\"{ch}\"/>"
                    f"<m:limLoc m:val=\"undOvr\"/></m:naryPr>"
                    f"<m:sub></m:sub><m:sup></m:sup><m:e>{e}</m:e></m:nary>")
            return node
        if name in GREEK:
            return _run(GREEK[name])
        if name in OPS:
            return _run(OPS[name], normal=True)
        if name in FUNCS:
            return _run(name, normal=True)
        if name in ("left", "right"):
            return ""
        if name in ("quad", "qquad", ",", ";", "!", " "):
            return _run(" ", normal=True)
        # 未支持：保留原文，并记下来（不猜）
        self.bad.add(name)
        return _run("\\" + name, normal=True)


def to_omml(latex):
    """返回 (m:oMath 内部 XML, 未支持命令集合)。"""
    p = _P(latex.strip())
    parts = p.seq()
    return "".join(parts), p.bad




def to_omml_office(latex: str, xsl_path: Optional[Path] = None) -> str:
    """latex2mathml → Office MML2OMML.XSL → OMML 内部片段（不含 m:oMath 外壳）。"""
    from lxml import etree
    import latex2mathml.converter as _conv

    xsl = Path(xsl_path) if xsl_path else DEFAULT_XSL
    if not xsl.exists():
        raise FileNotFoundError(f"未找到 Office 样式表：{xsl}")
    mathml = _conv.convert(latex)
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    doc = etree.fromstring(mathml.encode("utf-8"), parser)
    transform = etree.XSLT(etree.parse(str(xsl)))
    out = transform(doc)
    root = out.getroot()
    M_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
    om = root if root.tag == M_NS + "oMath" else root.find(".//" + M_NS + "oMath")
    if om is None:
        raise ValueError("OMML 转换没有产出 m:oMath")
    return "".join(etree.tostring(ch, encoding="unicode") for ch in om)


DEFAULT_XSL = Path(r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL")

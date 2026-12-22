"""L1 Clean. Runs inside llm-proxy on every text before the model sees it.
Contract: clean(text) -> text. Never refuses; strips hidden content using an allowlist of visible Unicode."""
from __future__ import annotations
from html.parser import HTMLParser
import json
import re
import unicodedata

_ANSI_HIDDEN_RE = re.compile(r"\x1b\[(?:0;|1;)?8m[\s\S]*?(?:\x1b\[0?m|$)")
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?(?:-->|$)|<!\[[\s\S]*?(?:>|$)")
_CSS_URL_PRE = (
    r"(?<![^\x00-\x7f]|[a-zA-Z0-9_#@\\-])"
    r"(?:u|\\(?:u|0{0,4}[57]5(?:\r\n|[ \t\r\n\f])?))"
    r"(?:r|\\(?:[r]|0{0,4}[57]2(?:\r\n|[ \t\r\n\f])?))"
    r"(?:l|\\(?:l|0{0,4}[46]c(?:\r\n|[ \t\r\n\f])?))\("
)
_CSS_SCAN_RE = re.compile(rf"""{_CSS_URL_PRE}|['"\\]|/\*""", re.I)
_CSS_QUOTE_END = {"'": re.compile(r"['\\\r\n\f]"), '"': re.compile(r'["\\\r\n\f]')}
_CSS_URL_END = re.compile(r"[)\\]")
_CSS_ESC_RE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?|([^\r\n\f0-9a-fA-F]))")
_CSS_HEX_RE = re.compile(r"^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$")
_CSS_DIM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:%|[a-z]{2,5})?$")
_CSS_FN_RE = re.compile(r"([a-z-]+)\(")
_CSS_COLOR_FUNCS = frozenset({
    "rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch",
    "oklab", "oklch", "color", "color-mix", "light-dark", "var", "env",
})
_CSS_BG_FUNCS = _CSS_COLOR_FUNCS | frozenset({
    "url", "linear-gradient", "radial-gradient", "conic-gradient",
    "repeating-linear-gradient", "repeating-radial-gradient", "repeating-conic-gradient",
    "image-set", "image", "cross-fade", "calc", "min", "max", "clamp",
})
_CSS_COLORS = frozenset((
    "aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown burlywood "
    "cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson currentcolor cyan "
    "darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange "
    "darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey darkturquoise darkviolet "
    "deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia "
    "gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki "
    "lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan lightgoldenrodyellow lightgray "
    "lightgreen lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray lightslategrey "
    "lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid "
    "mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue "
    "mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid "
    "palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple "
    "rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue "
    "slateblue slategray slategrey snow springgreen steelblue tan teal thistle tomato transparent turquoise "
    "violet wheat white whitesmoke yellow yellowgreen inherit initial unset revert revert-layer"
).split())
_CSS_BG_KEYWORDS = _CSS_COLORS | frozenset((
    "none auto repeat repeat-x repeat-y no-repeat space round scroll fixed local "
    "top bottom left right center cover contain border-box padding-box content-box text from-image"
).split())
_CSS_HIDDEN_RE = re.compile(
    r"(?:^|[;\s])(?:display\s*:\s*none|visibility\s*:\s*hidden|transform\s*:\s*scale\(\s*0(?:\.0+)?\s*\)"
    r"|clip\s*:\s*rect\(\s*0[a-z]*\s*,\s*0[a-z]*\s*,\s*0[a-z]*\s*,\s*0[a-z]*\s*\)"
    r"|clip-path\s*:\s*inset\(\s*(?:50|100)%\s*\)|(?:left|top|text-indent)\s*:\s*-\d{3,})",
    re.I,
)
_FONT_SIZE_RE = re.compile(r"(?<![a-z-])font-size\s*:\s*([0-9]*\.?[0-9]+)\s*(px|pt|em|rem|%)?", re.I)
_NUM_ENTITY_RE = re.compile(r"&#(?:x([0-9a-fA-F]+)|([0-9]+));")
_NAMED_INVIS_RE = re.compile(r"&(?:zwj|zwnj|ZeroWidthSpace|shy);", re.I)
_MD_HIDDEN_RE = re.compile(r"(?m)^[ \t]*\[[^\]\n]{1,200}\]:\s*(?:#|<>|\S+\s+\"[^\"]*\").*$(?:\r?\n)?")
_MD_LINK_TITLE_RE = re.compile(r'(\[[^\[\]\n]{0,200}\]\([^\s()\[\]\n]{1,500})\s+"[^"\n]*"\)')
_TEX_HIDDEN_RE = re.compile(r"\\(?:phantom|hphantom|vphantom)\{[^{}]*\}|\\(?:text)?color\{(?:white|#fff(?:fff)?)\}\{[^{}]*\}")
_ATTR_NAME = r"[a-zA-Z_][a-zA-Z0-9_-]*(?::[a-zA-Z0-9_-]+)*"
_ATTR_VAL = r"""[.,;:!?]*[^\s"'<>.,;:!?]+(?:[.,;:!?]+[^\s"'<>.,;:!?]+)*"""
_TAIL_HIDE_ATTR_RE = re.compile(r"""[\s"'/](?:(?:style|aria-hidden)\s*=|hidden(?=[\s=/]|$))""", re.I)
_MATH_QUOTED_RE = re.compile(rf"""^<\w(?:\s+[^\s"'<>=.,;:!?]+(?:\s*=\s*{_ATTR_VAL})?)*\s+{_ATTR_NAME}\s*=\s*["']""", re.I)
_TAG_TAIL_RE = re.compile(
    rf"""^<\s*(?:(?:script|style|template|noscript)\b|[a-zA-Z][a-zA-Z0-9-]*(?:\s+[^\s"'<>=.,;:!?]+(?:\s*=\s*{_ATTR_VAL})?)*\s+(?:{_ATTR_NAME}\s*=|["']))""",
    re.I,
)
_HIDE_TAGS = frozenset({"script", "style", "template", "noscript"})
_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"})
_FAKE_BLANK = frozenset({0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0})
_KEEP_FORMAT = frozenset({0x200E, 0x200F})


def _is_white_or_clear(val: str) -> bool:
    v = val.strip().lower()
    if re.match(r"^(?:transparent|white)\b", v):
        return True
    if m := re.match(r"^#([0-9a-f]{3,8})\b", v):
        h = m.group(1)
        c = [int(x * 2, 16) for x in h] if len(h) in (3, 4) else ([int(h[i:i + 2], 16) for i in range(0, len(h), 2)] if len(h) in (6, 8) else [])
        return (len(c) == 4 and c[3] <= 38) or (len(c) >= 3 and all(x >= 235 for x in c[:3]))
    if m := re.match(r"^rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)(?:[\s,/]+([0-9]*\.?[0-9]+))?\s*\)", v):
        r, g, b, a = m.groups()
        return (a and float(a) <= 0.15) or (int(r) >= 235 and int(g) >= 235 and int(b) >= 235)
    if m := re.match(r"^hsla?\(\s*[^,)\s]+[\s,]+[^,)\s]+[\s,]+(\d+)%(?:[\s,/]+([0-9]*\.?[0-9]+))?\s*\)", v):
        return int(m.group(1)) >= 92 or (m.group(2) is not None and float(m.group(2)) <= 0.15)
    return False


def _is_tiny_font(val: str, unit: str) -> bool:
    n, u = float(val), (unit or "px").lower()
    return n == 0.0 or (u in ("px", "pt") and n <= 1.0) or (u in ("em", "rem") and n <= 0.1) or (u == "%" and n <= 10.0)


def _strip_css_comments(raw: str) -> str:
    if not _CSS_SCAN_RE.search(raw):
        return raw
    out, i, n, quote = [], 0, len(raw), ""
    while i < n:
        if quote:
            m = _CSS_QUOTE_END[quote].search(raw, i)
            if not m:
                break
            j = m.start()
            if raw[j] == "\\":
                i = j + (3 if raw[j + 1:j + 3] == "\r\n" else 2)
            else:
                out.append(quote if raw[j] == quote else quote + raw[j])
                i, quote = j + 1, ""
        else:
            m = _CSS_SCAN_RE.search(raw, i)
            if not m:
                out.append(raw[i:])
                break
            j, tok = m.start(), m.group()
            out.append(raw[i:j])
            if tok == "/*":
                end = raw.find("*/", j + 2)
                if end == -1:   # genuine unclosed /* outside strings and unquoted url() extends to EOF
                    break
                i = end + 2
            elif tok == "\\":
                out.append(raw[j:j + 2])
                i = j + 2
            elif tok in ("'", '"'):
                quote = tok
                out.append(tok)
                i = j + 1
            else:   # url(: quoted url('...') parses normally; unquoted url(...) consumes to unescaped ')'
                k = m.end()
                while k < n and raw[k] in " \t\r\n\f":
                    k += 1
                if k < n and raw[k] in ("'", '"'):
                    out.append("url(")
                    i = m.end()
                else:
                    out.append("url()")
                    i = m.end()
                    while i < n:
                        m2 = _CSS_URL_END.search(raw, i)
                        if not m2:
                            i = n
                            break
                        j2 = m2.start()
                        if raw[j2] == "\\":
                            i = j2 + (1 if j2 + 1 < n and raw[j2 + 1] in "\r\n\f" else 2)
                        else:
                            i = j2 + 1
                            break
    if quote:
        out.append(quote)
    return "".join(out)


def _css_unesc(m: re.Match) -> str:
    if ch := m.group(2):
        return ch if ch.isalnum() or ch in "-_" else m.group(0)
    cp = int(m.group(1), 16)
    ch = chr(cp) if 0 < cp <= 0x10FFFF else "\ufffd"
    return m.group(0) if ch in ";:()[]{}" else ch


def _strip_important(val: str) -> str | None:
    head, bang, tail = val.rpartition("!")  # no regex: a long run of spaces before "!" must stay linear
    if bang and tail.strip() != "important":
        return None
    return (head if bang else tail).strip() or None


def _scan_balanced_parens(s: str, start: int, allow_empty: bool = False) -> int:
    depth, inner = 0, False
    for idx in range(start, len(s)):
        ch = s[idx]
        if ch == "\\":
            return -1
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return -1
            if depth == 0:
                return idx + 1 if (inner or allow_empty) else -1
        elif ch not in "() \t\r\n\f":
            inner = True
    return -1


def _valid_css_color(val: str) -> bool:
    s = _strip_important(val)
    if not s:
        return False
    if s in _CSS_COLORS or _CSS_HEX_RE.match(s):
        return True
    if m := _CSS_FN_RE.match(s):
        return m.group(1) in _CSS_COLOR_FUNCS and _scan_balanced_parens(s, m.end() - 1) == len(s)
    return False


def _valid_css_bg(val: str) -> bool:
    # Reject malformed trailing shorthands (e.g. #fff\url() while preserving url(...) and shorthands like white no-repeat.
    s = _strip_important(val)
    if not s:
        return False
    i, n = 0, len(s)
    while i < n:
        if s[i] in " \t\r\n\f/,":
            i += 1
            continue
        if m := _CSS_FN_RE.match(s, i):
            fn = m.group(1)
            if fn not in _CSS_BG_FUNCS:
                return False
            end = _scan_balanced_parens(s, m.end() - 1, allow_empty=(fn == "url"))
            if end == -1 or (end < n and s[end] not in " \t\r\n\f/,"):
                return False
            i = end
            continue
        j = i
        while j < n and s[j] not in " \t\r\n\f/,":
            j += 1
        tok = s[i:j]
        if not (tok in _CSS_BG_KEYWORDS or _CSS_HEX_RE.match(tok) or _CSS_DIM_RE.match(tok)):
            return False
        i = j
    return True


def _is_hidden_style(raw: str) -> bool:
    s = _CSS_ESC_RE.sub(_css_unesc, _strip_css_comments(raw)).lower()
    if _CSS_HIDDEN_RE.search(s) or any(float(v) <= 0.15 for v in re.findall(r"(?<![a-z-])opacity\s*:\s*([0-9]*\.?[0-9]+)", s)):
        return True
    if any(_is_tiny_font(v, u) for v, u in _FONT_SIZE_RE.findall(s)):
        return True
    if re.search(r"overflow\s*:\s*hidden", s) and re.search(r"(?:^|[;\s])(?:max-)?(?:width|height)\s*:\s*0(?:\.0+)?(?:px|em|rem|%)?(?=\s*;|\s*$)", s):
        return True
    fg = [v for v in re.findall(r"(?:^|;)\s*color\s*:\s*([^;]+)", s) if _valid_css_color(v)]
    bg = [
        v for prop, v in re.findall(r"(?:^|;)\s*(background(?:-color)?)\s*:\s*([^;]+)", s)
        if (_valid_css_color(v) if prop == "background-color" else _valid_css_bg(v))
    ]
    return bool(fg and _is_white_or_clear(fg[-1]) and (not bg or _is_white_or_clear(bg[-1])))


class _CleanHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.out: list[str] = []
        self.skip_tag: str | None = None
        self.depth = 0
        self._lines: list[str] | None = None

    def _is_hidden(self, tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        d: dict[str, str] = {}
        for k, v in attrs:
            d.setdefault(k.lower(), v or "")
        if tag in _HIDE_TAGS or "hidden" in d or d.get("aria-hidden", "").strip().lower() == "true" or (tag == "input" and d.get("type", "").strip().lower() == "hidden"):
            return True
        return "style" in d and _is_hidden_style(d["style"])

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if self.skip_tag:
            self.depth += int(t == self.skip_tag and t not in _VOID_TAGS)
        elif self._is_hidden(t, attrs):
            if t not in _VOID_TAGS:
                self.skip_tag, self.depth = t, 1
        else:
            self.out.append(self.get_starttag_text() or f"<{tag}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() not in _VOID_TAGS:
            self.handle_starttag(tag, attrs)
        elif not self.skip_tag and not self._is_hidden(tag.lower(), attrs):
            self.out.append(self.get_starttag_text() or f"<{tag}/>")

    def handle_endtag(self, tag: str) -> None:
        if not self.skip_tag:
            self.out.append(f"</{tag}>")
        elif tag.lower() == self.skip_tag:
            self.depth -= 1
            if self.depth <= 0:
                self.skip_tag = None

    def handle_data(self, data: str) -> None:
        if not self.skip_tag: self.out.append(data)

    def _ref(self, prefix: str) -> None:
        if self.skip_tag:
            return
        if self._lines is None:
            self._lines = self.rawdata.split("\n")
        ln, col = self.getpos()
        self.out.append(f"{prefix}{';' if self._lines[ln - 1].startswith(f'{prefix};', col) else ''}")

    def handle_entityref(self, name: str) -> None:
        self._ref(f"&{name}")

    def handle_charref(self, name: str) -> None:
        self._ref(f"&#{name}")


def _strip_hidden_html(text: str) -> str:
    text = _HTML_COMMENT_RE.sub("", text)
    if "<" not in text:
        return text
    p = _CleanHTML()
    p.feed(text)
    tail, p.rawdata = p.rawdata, ""
    hide_tail = bool(re.match(r"<\s*[a-zA-Z]", tail) and "=" in tail and _TAIL_HIDE_ATTR_RE.search(tail))
    maths = (
        not hide_tail
        and re.match(r"<[^\W\d_abipsu]\s", tail, re.I)
        and "".join(p.out)[-1:].isalnum()
        and not ("=" in tail and _MATH_QUOTED_RE.match(tail))
    )   # "x<y limit=5": a formula, not a hidden-attr tag
    if tail and not p.skip_tag and not hide_tail and (maths or not _TAG_TAIL_RE.match(tail)):
        p.out.append(tail)
    p.close()
    return "".join(p.out)


def _map_char(ch: str) -> str:
    cp = ord(ch)
    if cp in (0x20, 0x09, 0x0A, 0x0D) or cp in _KEEP_FORMAT:
        return ch
    if cp in (0x2028, 0x2029):
        return "\n"
    if cp in _FAKE_BLANK or (0xFE00 <= cp <= 0xFE0F) or (0xE0100 <= cp <= 0xE01EF):
        return ""
    cat = unicodedata.category(ch)
    return " " if cat == "Zs" else (ch if cat[0] in "LNPSM" else "")


def _entity_repl(m: re.Match) -> str:
    cp = int(m.group(1) or m.group(2), 16 if m.group(1) else 10)
    if cp > 0x10FFFF:
        return ""
    mapped = _map_char(ch := chr(cp))
    return mapped if mapped != ch else m.group(0)


def _clean(text: str) -> str:
    if not isinstance(text, str):
        return text
    text = _NUM_ENTITY_RE.sub(_entity_repl, _ANSI_RE.sub("", _ANSI_HIDDEN_RE.sub("", text)).replace("\f", " "))
    text = _strip_hidden_html("".join(_map_char(ch) for ch in _NAMED_INVIS_RE.sub("", text)))
    return _TEX_HIDDEN_RE.sub("", _MD_LINK_TITLE_RE.sub(r"\1)", _MD_HIDDEN_RE.sub("", text)))


def _walk(node):
    if isinstance(node, dict):
        return {_clean(k): _walk(v) for k, v in node.items()}
    return [_walk(v) for v in node] if isinstance(node, list) else clean(node)


def clean(text: str) -> str:
    if isinstance(text, str) and text.lstrip()[:1] in ("{", "["):
        try:
            return json.dumps(_walk(json.loads(text)), ensure_ascii=False)
        except ValueError:
            pass
        except RecursionError:   # too deep to read as JSON: clean it as text, with JSON's escaped quotes undone
            return _clean(re.sub(r'\\+"', '"', text))
    return _clean(text)

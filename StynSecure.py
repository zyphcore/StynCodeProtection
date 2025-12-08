#!/usr/bin/env python3
# StynSecure.py (fixed)
# Single-file CLI tool providing: (1) a simple code obfuscator for JS/Python/Lua, and (2) a custom encoder/decoder.
# Requirements: Python 3.7+, prompt_toolkit, colorama. Optional: slimit, astor.
# Version: 1.0.1

from __future__ import annotations
import sys, os, re, io, gzip, base64, random, string, textwrap, ast, traceback, json, time, shutil
from typing import List, Tuple, Optional, Dict

# Third-party imports (may need installation)
try:
    from prompt_toolkit.shortcuts import (
        radiolist_dialog,
        checkboxlist_dialog,
        input_dialog,
        message_dialog,
        yes_no_dialog,
        button_dialog,
    )
    from prompt_toolkit import prompt
except Exception:
    print("prompt_toolkit not found. Please install with: pip install prompt_toolkit")
    sys.exit(1)

try:
    from colorama import Fore, Style, init as colorama_init
    colorama_init(autoreset=True)
except Exception:
    print("colorama not found. Please install with: pip install colorama")
    sys.exit(1)

# Optional libraries
try:
    import slimit
    from slimit import minify as slimit_minify
    SLIMIT_AVAILABLE = True
except Exception:
    SLIMIT_AVAILABLE = False

try:
    import astor
    ASTOR_AVAILABLE = True
except Exception:
    ASTOR_AVAILABLE = False

# --- Metadata & ASCII header ---
VERSION = "1.0.1"
ASCII_HEADER = r"""
   ▄████████     ███     ▄██   ▄   ███▄▄▄▄      ▄████████    ▄████████  ▄████████ ███    █▄     ▄████████    ▄████████ 
  ███    ███ ▀█████████▄ ███   ██▄ ███▀▀▀██▄   ███    ███   ███    ███ ███    ███ ███    ███   ███    ███   ███    ███ 
  ███    █▀     ▀███▀▀██ ███▄▄▄███ ███   ███   ███    █▀    ███    █▀  ███    █▀  ███    ███   ███    ███   ███    █▀  
  ███            ███   ▀ ▀▀▀▀▀▀███ ███   ███   ███         ▄███▄▄▄     ███        ███    ███  ▄███▄▄▄▄██▀  ▄███▄▄▄     
▀███████████     ███     ▄██   ███ ███   ███ ▀███████████ ▀▀███▀▀▀     ███        ███    ███ ▀▀███▀▀▀▀▀   ▀▀███▀▀▀     
         ███     ███     ███   ███ ███   ███          ███   ███    █▄  ███    █▄  ███    ███ ▀███████████   ███    █▄  
   ▄█    ███     ███     ███   ███ ███   ███    ▄█    ███   ███    ███ ███    ███ ███    ███   ███    ███   ███    ███ 
 ▄████████▀     ▄████▀    ▀█████▀   ▀█   █▀   ▄████████▀    ██████████ ████████▀  ████████▀    ███    ███   ██████████ 
                                                                                               ███    ███                          StynSecure — v{version}                        
""".format(version=VERSION)

# --- Utilities ---
def eprint(*args, **kwargs):
    print(Fore.RED + "[!]", *args, Style.RESET_ALL, **kwargs)

def iprint(*args, **kwargs):
    print(Fore.GREEN + "[*]", *args, Style.RESET_ALL, **kwargs)

def safe_read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def safe_write_text(path: str, data: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(data)

# --- Obfuscator helpers ---
IDENT_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")
PY_KEYWORDS = set([
    'False','None','True','and','as','assert','async','await','break','class','continue',
    'def','del','elif','else','except','finally','for','from','global','if','import','in',
    'is','lambda','nonlocal','not','or','pass','raise','return','try','while','with','yield'
])
JS_KEYWORDS = set([
    'break','case','catch','class','const','continue','debugger','default','delete','do','else',
    'export','extends','finally','for','function','if','import','in','instanceof','let','new',
    'return','super','switch','this','throw','try','typeof','var','void','while','with','yield'
])
LUA_KEYWORDS = set([
    'and','break','do','else','elseif','end','false','for','function','if','in','local','nil','not','or','repeat','return','then','true','until','while'
])

def random_ident(length=8):
    choices = string.ascii_letters + string.digits
    return "_" + "".join(random.choice(choices) for _ in range(length))

def build_rename_map(tokens: List[str]) -> Dict[str,str]:
    d = {}
    for t in tokens:
        if t not in d:
            d[t] = random_ident(8)
    return d

def mangle_identifiers_regex(code: str, language: str, whitelist=set()) -> Tuple[str, Dict[str,str]]:
    # Finds candidate identifiers and renames them, avoiding keywords and whitelisted names.
    if language == "python":
        kw = PY_KEYWORDS
    elif language == "javascript":
        kw = JS_KEYWORDS
    else:
        kw = LUA_KEYWORDS
    candidates = set(m.group(1) for m in IDENT_RE.finditer(code) if m.group(1) not in kw and not m.group(1).startswith("__"))
    candidates -= set(whitelist)
    rename_map = build_rename_map(sorted(candidates))

    # remove string literals temporarily to avoid renaming inside strings
    strings = []
    # pattern matches triple-double, triple-single, double, single quoted strings (non-greedy)
    string_pattern = re.compile(r'(""".*?"""|\'\'\'.*?\'\'\'|".*?"|\'.*?\')', flags=re.DOTALL)

    def _string_replacer(m):
        strings.append(m.group(0))
        return f"@@STR{len(strings)-1}@@"

    code_wo_strings = string_pattern.sub(_string_replacer, code)

    def replacer(match):
        # Check if the match is preceded by a dot.
        # This is a simple heuristic to avoid renaming properties of objects.
        if match.start() > 0 and code_wo_strings[match.start() - 1] == '.':
            return match.group(0)

        name = match.group(1)
        return rename_map.get(name, name)

    obf = re.sub(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", replacer, code_wo_strings)

    # restore strings
    for i, s in enumerate(strings):
        obf = obf.replace(f"@@STR{i}@@", s)
    return obf, rename_map

def minify_code(code: str, language: str) -> str:
    # Remove comments and unnecessary whitespace (best-effort)
    if language == "javascript":
        # if slimit available, use it
        if SLIMIT_AVAILABLE:
            try:
                return slimit_minify(code, mangle=False, mangle_toplevel=False)
            except Exception:
                pass
        # fallback regex
        code = re.sub(r'//.*?\n', '\n', code)
        code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
    elif language == "python":
        # remove comments (but keep # inside strings)
        code = re.sub(r'(?m)^\s*#.*?\n', '\n', code)
        code = re.sub(r'(?m)\s+#.*$', '', code)
    elif language == "lua":
        code = re.sub(r'--.*?\n', '\n', code)
        code = re.sub(r'--\[\[.*?\]\]', '', code, flags=re.DOTALL)
    # collapse multiple blank lines
    code = re.sub(r'\n\s*\n+', '\n', code)
    # trim trailing spaces
    code = '\n'.join(line.rstrip() for line in code.splitlines())
    return code.strip() + "\n"

def extract_and_encode_strings(code: str, language: str) -> Tuple[str, Dict[int,str]]:
    """
    Extract plain string literals (NOT f-strings or strings containing '{') and
    replace them with runtime decoder calls like `_styn_decode(0)`.
    Returns (new_code_with_helper_prepended, mapping_of_index_to_original_string).
    """
    strings: List[str] = []

    # Capture optional prefix (r, b, f, u, combinations), the quote token and the body.
    # This pattern is intentionally conservative to avoid grabbing f-strings with expressions.
    string_pattern = re.compile(
        r'(?P<prefix>[rRbBuUfF]{,2}?)(?P<quote>"""|\'\'\'|"|\')(?P<body>.*?)(?P=quote)',
        flags=re.DOTALL
    )

    def repl(m):
        prefix = (m.group('prefix') or '')
        quote = m.group('quote')
        body = m.group('body')

        full_match = m.group(0)

        # Skip f-strings or strings that likely contain expressions/braces
        if 'f' in prefix.lower() or '{' in body:
            return full_match

        # Skip bytes literals to avoid changing semantics
        if 'b' in prefix.lower():
            return full_match

        # store the raw body (no surrounding quotes)
        idx = len(strings)
        strings.append(body)

        # replace the literal with a decoder call (no quotes)
        call = f"{STRING_CALL_NAME(language)}({idx})"
        return call

    code_wo = string_pattern.sub(repl, code)

    # Encode extracted strings to base64 for runtime helper
    encoded_list = [base64.b64encode(s.encode('utf-8')).decode('ascii') for s in strings]

    helper = build_string_decoder_helper(encoded_list, language)
    full = helper + ("\n" + code_wo if helper else code_wo)
    mapping = {i: s for i, s in enumerate(strings)}
    return full, mapping


def STRING_CALL_NAME(language: str) -> str:
    return "_styn_decode"

def build_string_decoder_helper(encoded_list: List[str], language: str) -> str:
    """
    Build the runtime helper that exposes:
      - an array/list of base64-encoded strings (literal)
      - a function _styn_decode(i) that returns the decoded string
    This implementation avoids using Python f-strings for the whole template
    (which caused problems with literal `{}` in Lua code).
    """
    if not encoded_list:
        return ""

    # produce safe single-quoted literals for insertion into templates
    def _sq(s: str) -> str:
        # escape backslashes first, then single quotes
        return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"

    if language == "javascript":
        arr_literal = "[" + ",".join(_sq(e) for e in encoded_list) + "]"
        helper = textwrap.dedent(
            "var _styn_strings = " + arr_literal + ";\n"
            + "function _styn_decode(i){\n"
            + "    try {\n"
            + "        var s = atob(_styn_strings[i]);\n"
            + "        // normalize CRLF/CR -> LF\n"
            + "        s = s.replace(/\\r\\n/g, '\\n').replace(/\\r/g, '\\n');\n"
            + "        // common escapes\n"
            + "        s = s.replace(/\\\\n/g, '\\n').replace(/\\\\t/g, '\\t').replace(/\\\\'/g, \"'\");\n"
            + "        return s;\n"
            + "    } catch(e) {\n"
            + "        return _styn_strings[i];\n"
            + "    }\n"
            + "}\n"
        )
        return helper

    if language == "python":
        arr_literal = "[" + ",".join(_sq(e) for e in encoded_list) + "]"
        helper = textwrap.dedent(
            "import base64\n"
            + "_styn_strings = " + arr_literal + "\n"
            + "def _styn_decode(i):\n"
            + "    try:\n"
            + "        decoded = base64.b64decode(_styn_strings[i]).decode('utf-8')\n"
            + "        try:\n"
            + "            # interpret escaped sequences like \\n, \\t, etc.\n"
            + "            return decoded.encode('utf-8').decode('unicode_escape')\n"
            + "        except Exception:\n"
            + "            return decoded\n"
            + "    except Exception:\n"
            + "        return _styn_strings[i]\n"
        )
        return helper

    # Lua
    # Build arr_literal with Lua table syntax (single-quoted entries)
    arr_literal = "{" + ",".join(_sq(e) for e in encoded_list) + "}"
    # Use a plain triple-quoted Python string concatenation (no f-string) so braces are literal in Lua code.
    helper = textwrap.dedent(
        "local _styn_strings = " + arr_literal + "\n"
        + "local b='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'\n"
        + "local function b64decode(data)\n"
        + "    if not data then return '' end\n"
        + "    data = string.gsub(data, '[^'..b..'=]', '')\n"
        + "    local bytes = {}\n"
        + "    local len = #data\n"
        + "    local i = 1\n"
        + "    while i <= len do\n"
        + "        local a = (string.find(b, string.sub(data, i, i)) or 0)\n"
        + "        i = i + 1\n"
        + "        local c = (string.find(b, string.sub(data, i, i)) or 0)\n"
        + "        i = i + 1\n"
        + "        local d = (string.find(b, string.sub(data, i, i)) or 0)\n"
        + "        i = i + 1\n"
        + "        local e = (string.find(b, string.sub(data, i, i)) or 0)\n"
        + "        i = i + 1\n"
        + "        local n = (a-1) * 262144 + (c-1) * 4096 + (d-1) * 64 + (e-1)\n"
        + "        local x1 = math.floor(n / 65536) % 256\n"
        + "        local x2 = math.floor(n / 256) % 256\n"
        + "        local x3 = n % 256\n"
        + "        if a > 0 and c > 0 then table.insert(bytes, string.char(x1)) end\n"
        + "        if d > 0 and d ~= 65 then table.insert(bytes, string.char(x2)) end\n"
        + "        if e > 0 and e ~= 65 then table.insert(bytes, string.char(x3)) end\n"
        + "    end\n"
        + "    return table.concat(bytes)\n"
        + "end\n"
        + "function _styn_decode(i)\n"
        + "    local ok, s = pcall(function()\n"
        + "        local raw = _styn_strings[i+1]\n"
        + "        local dec = b64decode(raw)\n"
        + "        -- replace escaped sequences like \\n and \\t with actual chars\n"
        + "        dec = dec:gsub('\\\\r\\\\n', '\\n'):gsub('\\\\r', '\\n'):gsub('\\\\n', '\\n'):gsub('\\\\t', '\\t')\n"
        + "        return dec\n"
        + "    end)\n"
        + "    if ok then return s else return _styn_strings[i+1] end\n"
        + "end\n"
    )
    return helper

def obfuscate_javascript(code: str, options: dict) -> str:
    # Optional minify early (keeps code small); string extraction should happen before variable mangle
    if options.get("minify"):
        try:
            if SLIMIT_AVAILABLE:
                code = slimit_minify(code, mangle=False, mangle_toplevel=False)
            else:
                code = minify_code(code, "javascript")
        except Exception:
            pass

    if options.get("string_extraction"):
        code, _ = extract_and_encode_strings(code, "javascript")

    # Identifier mangling - prefer slimit mangle if available; ensure decoder symbols are not mangled
    if options.get("mangle"):
        # protect common regex flags and our helper names from being renamed
        js_whitelist = {STRING_CALL_NAME("javascript"), "_styn_strings", "base64Decode", "atob", "btoa",
                        "g", "i", "m", "s", "u", "y", "require", "process", "input", "output", "console"}
        if SLIMIT_AVAILABLE:
            try:
                # slimit's mangle is preferred; fallback to our regex mangle if it fails
                code = slimit_minify(code, mangle=True, mangle_toplevel=True)
            except Exception:
                code, _ = mangle_identifiers_regex(code, "javascript", whitelist=js_whitelist)
        else:
            code, _ = mangle_identifiers_regex(code, "javascript", whitelist=js_whitelist)

    if options.get("dead_code"):
        code += "\nfunction _styn_dead(){ var a=0; a+=1; return a; }\n"

    if options.get("control_flow"):
        encoded = base64.b64encode(code.encode("utf-8")).decode("ascii")
        dispatcher = textwrap.dedent(f"""
        (function(){{
            try {{
                var _styn_code = atob('{encoded}');
                (new Function(_styn_code))();
            }} catch(e) {{ console.error('StynSecure runtime error:', e); }}
        }})();
        """)
        code = dispatcher

    return code

def obfuscate_python(code: str, options: dict) -> str:
    # Parse AST and rename identifiers if requested
    try:
        tree = ast.parse(code)
    except Exception:
        # fallback: operate on text
        if options.get("mangle"):
            code, _ = mangle_identifiers_regex(code, "python")
        if options.get("string_extraction"):
            code, _ = extract_and_encode_strings(code, "python")
        if options.get("dead_code"):
            code += "\n\ndef _styn_dead():\n    a = 0\n    a += 1\n    return a\n"
        if options.get("control_flow"):
            # control-flow wrapper: encode entire block and exec once to preserve indentation
            b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
            wrapper = textwrap.dedent(f"""\
                import base64
                _styn_code = base64.b64decode('{b64}').decode('utf-8')
                exec(_styn_code, globals())
                """)
            code = wrapper
        if options.get("minify"):
            code = minify_code(code, "python")
        return code

    class Renamer(ast.NodeTransformer):
        def __init__(self):
            self.map = {}
            super().__init__()
        def _new(self, name):
            if name in PY_KEYWORDS or name.startswith("__"):
                return name
            if name not in self.map:
                self.map[name] = random_ident(8)
            return self.map[name]
        def visit_FunctionDef(self, node):
            node.name = self._new(node.name)
            self.generic_visit(node)
            return node
        def visit_ClassDef(self, node):
            node.name = self._new(node.name)
            self.generic_visit(node)
            return node
        def visit_Name(self, node):
            if isinstance(node.ctx, ast.Store) or isinstance(node.ctx, ast.Load):
                node.id = self.map.get(node.id, node.id)
            return node

    if options.get("mangle"):
        try:
            ren = Renamer()
            tree = ren.visit(tree)
            ast.fix_missing_locations(tree)
            if ASTOR_AVAILABLE:
                code = astor.to_source(tree)
            else:
                if hasattr(ast, 'unparse'):
                    code = ast.unparse(tree)
                else:
                    code, _ = mangle_identifiers_regex(code, "python")
        except Exception:
            code, _ = mangle_identifiers_regex(code, "python")
    if options.get("string_extraction"):
        code, _ = extract_and_encode_strings(code, "python")
    if options.get("dead_code"):
        code += "\n\ndef _styn_dead():\n    a = 0\n    a += 1\n    return a\n"
    if options.get("control_flow"):
        # Always emit a single base64-encoded exec wrapper so structure/indentation is preserved at runtime.
        if code.strip():
            b64 = base64.b64encode(code.encode('utf-8')).decode('ascii')
            wrapper = textwrap.dedent(f"""\
            import base64
            _styn_code = base64.b64decode('{b64}').decode('utf-8')
            exec(_styn_code, globals())
            """)
            code = wrapper
    if options.get("minify"):
        code = minify_code(code, "python")
    return code


def obfuscate_lua(code: str, options: dict) -> str:
    
    lua_keywords = set([
    "and","break","do","else","elseif","end","false","for","function","goto","if","in","local",
    "nil","not","or","repeat","return","then","true","until","while"
    ])

    def _lua_tokenize(code):
        tokens = []
        i = 0
        n = len(code)
        while i < n:
            c = code[i]
            if c in ' \t\r\n':
                j = i
                while j < n and code[j] in ' \t\r\n':
                    j += 1
                tokens.append(code[i:j])
                i = j
                continue
            if c == '-' and i+1 < n and code[i+1] == '-':
                j = i+2
                if j < n and code[j] == '[':
                    m = re.match(r'\[=*\[', code[j:])
                    if m:
                        eqs = m.group(0)
                        j += len(eqs)
                        endpat = r'\]' + ('=' * (len(eqs)-2)) + r'\]'
                        k = code.find(endpat, j)
                        if k == -1:
                            k = n
                        else:
                            k += len(endpat)
                        tokens.append(code[i:k])
                        i = k
                        continue
                k = code.find('\n', j)
                if k == -1:
                    k = n
                else:
                    k += 1
                tokens.append(code[i:k])
                i = k
                continue
            if c in ('"', "'"):
                q = c
                j = i+1
                esc = False
                while j < n:
                    if esc:
                        esc = False
                        j += 1
                        continue
                    ch = code[j]
                    if ch == '\\':
                        esc = True
                        j += 1
                        continue
                    if ch == q:
                        j += 1
                        break
                    j += 1
                tokens.append(code[i:j])
                i = j
                continue
            if c == '[':
                m = re.match(r'\[=*\[', code[i:])
                if m:
                    eqs = m.group(0)
                    j = i + len(eqs)
                    endpat = r'\]' + ('=' * (len(eqs)-2)) + r'\]'
                    k = code.find(endpat, j)
                    if k == -1:
                        k = n
                    else:
                        k += len(endpat)
                    tokens.append(code[i:k])
                    i = k
                    continue
            idm = re.match(r'[A-Za-z_][A-Za-z0-9_]*', code[i:])
            if idm:
                tokens.append(idm.group(0))
                i += len(idm.group(0))
                continue
            num = re.match(r'\d+(\.\d+)?', code[i:])
            if num:
                tokens.append(num.group(0))
                i += len(num.group(0))
                continue
            tokens.append(c)
            i += 1
        return tokens

    def _lua_rejoin_tokens(tokens):
        out = []
        prev = ""
        for t in tokens:
            if prev and re.match(r'[A-Za-z_0-9]', prev[-1:]) and re.match(r'[A-Za-z_0-9]', t[:1]):
                out.append(" ")
            out.append(t)
            prev = t
        return "".join(out)

    def _lua_strip_comments_and_whitespace(tokens, aggressive=False):
        out = []
        i = 0
        n = len(tokens)
        while i < n:
            t = tokens[i]
            if t.startswith('--'):
                i += 1
                continue
            if not aggressive:
                out.append(t)
                i += 1
                continue
            if t.strip() == "":
                i += 1
                continue
            out.append(t)
            i += 1
        return out

    def _lua_find_string_content(tok):
        if len(tok) >= 2 and tok[0] in ("'", '"') and tok[-1] == tok[0]:
            body = tok[1:-1]
            quote = tok[0]
            return body, quote
        if tok.startswith('['):
            return tok, None
        return None, None

    def _lua_encode_string_base64(s):
        b = s.encode("utf-8")
        return base64.b64encode(b).decode("ascii")

    def _lua_obfuscate_strings(tokens, use_base64=True):
        out = []
        idx = 0
        for t in tokens:
            body, quote = _lua_find_string_content(t)
            if body is None:
                out.append(t)
                continue
            if quote is None:
                out.append(t)
                continue
            
            enc = _lua_encode_string_base64(body) if use_base64 else body
            var = "__s" + str(idx)
            idx += 1
            if use_base64:
                out.append('(_styn_decode("' + enc + '"))')
            else:
                out.append('"' + enc + '"')
        return out

    def _lua_generate_decoder_chunk():
        return textwrap.dedent("""
            local b='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
            local function _styn_decode(data)
                data = string.gsub(data, '[^'..b..'=]', '')
                local bytes = {}
                local len = #data
                local i = 1
                while i <= len do
                    local a = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                    local b2 = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                    local c = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                    local d = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                    local n = (a-1)*262144 + (b2-1)*4096 + (c-1)*64 + (d-1)
                    local x1 = math.floor(n / 65536) % 256
                    local x2 = math.floor(n / 256) % 256
                    local x3 = n % 256
                    if a > 0 and b2 > 0 then table.insert(bytes, string.char(x1)) end
                    if c > 0 and c ~= 65 then table.insert(bytes, string.char(x2)) end
                    if d > 0 and d ~= 65 then table.insert(bytes, string.char(x3)) end
                end
                return table.concat(bytes)
            end
        """)

    def _lua_generate_random_name(minlen=6, maxlen=12):
        l = random.randint(minlen, maxlen)
        return "_" + "".join(random.choice(string.ascii_letters) for _ in range(l))

    def _lua_obfuscate_identifiers(tokens, preserve_globals=None):
        if preserve_globals is None:
            preserve_globals = set()
        never_rename = {
            "print", "io", "write", "read",
            "table", "insert", "remove",
            "ipairs", "pairs",
            "_styn_decode"
        }
        mapping = {}
        out = []
        prev = None
        for t in tokens:
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', t):
                if t in lua_keywords or t in preserve_globals or t in never_rename:
                    out.append(t)
                    prev = t
                    continue
                if prev == ".":
                    out.append(t)
                    prev = t
                    continue
                if t not in mapping:
                    mapping[t] = _lua_generate_random_name()
                out.append(mapping[t])
            else:
                out.append(t)
            prev = t
        return out, mapping

    def _lua_insert_unused_functions(code, count=3, depth=3):
        parts = []
        name_chars = string.ascii_letters
        for i in range(count):
            fname = "_f" + "".join(random.choice(name_chars) for _ in range(8))
            body = "local function " + fname + "()\n"
            for d in range(depth):
                var = "_v" + str(d)
                body += "local " + var + " = " + str(random.randint(0,9999)) + "\n"
            body += "end\n"
            parts.append(body)
        return "\n".join(parts) + "\n" + code

    def _lua_minify(code):
        code = re.sub(r'--\[(=*)\[(.*?)\]\1\]', '', code, flags=re.S)
        code = re.sub(r'--.*', '', code)
        code = re.sub(r'\s+', ' ', code)
        code = re.sub(r'\s*([{}()\[\]=<>~\+\-\*\/\^%:,;])\s*', r'\1', code)
        return code

    def _lua_collect_globals(code):
        names = set()
        for m in re.finditer(r'([A-Za-z_][A-Za-z0-9_]*)', code):
            names.add(m.group(1))
        keep = set([
            'require','pairs','ipairs','math','string','table','os','coroutine','io','type','tostring','tonumber',
            'print','next','setmetatable','getmetatable','rawget','rawset','pcall','xpcall'
        ])
        return keep

    def _lua_smart_preserve_names(code):
        preserve = _lua_collect_globals(code)
        preserve |= lua_keywords
        return preserve
    
    tokens = _lua_tokenize(code)
    
    if options.get("minify"):
        tokens = _lua_strip_comments_and_whitespace(tokens, aggressive=True)

    if options.get("string_extraction"):
        tokens = _lua_obfuscate_strings(tokens)

    if options.get("mangle"):
        preserve = _lua_smart_preserve_names(code)
        tokens, mapping = _lua_obfuscate_identifiers(tokens, preserve_globals=preserve)

    output = _lua_rejoin_tokens(tokens)

    if options.get("dead_code"):
        output = _lua_insert_unused_functions(output)

    if options.get("minify"):
        output = _lua_minify(output)

    if options.get("string_extraction"):
        decoder = _lua_generate_decoder_chunk()
        output = decoder + output

    if options.get("control_flow"):
        b64 = base64.b64encode(output.encode("utf-8")).decode("ascii")
        wrapper = textwrap.dedent(f"""
        local b='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
        local function b64decode(data)
            data = string.gsub(data, '[^'..b..'=]', '')
            local bytes = {{}}
            local len = #data
            local i = 1
            while i <= len do
                local a = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                local b2 = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                local c = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                local d = string.find(b, string.sub(data, i, i)) or 0; i = i + 1
                local n = (a-1)*262144 + (b2-1)*4096 + (c-1)*64 + (d-1)
                local x1 = math.floor(n / 65536) % 256
                local x2 = math.floor(n / 256) % 256
                local x3 = n % 256
                if a > 0 and b2 > 0 then table.insert(bytes, string.char(x1)) end
                if c > 0 and c ~= 65 then table.insert(bytes, string.char(x2)) end
                if d > 0 and d ~= 65 then table.insert(bytes, string.char(x3)) end
            end
            return table.concat(bytes)
        end
        local _styn_code = b64decode('{b64}')
        local ok, f = pcall(loadstring, _styn_code)
        if ok and f then pcall(f) else print('StynSecure runtime error: could not load code') end
        """)
        output = wrapper

    return output

# --- Tool 2: Custom Encoder/Decoder ---
def generate_alphabet(size=64):
    # Build a randomized alphabet mixing ascii letters, digits, punctuation and some unicode blocks (small set)
    base = list(string.ascii_letters + string.digits + ' _-.,:;|/<>?@#%&*+=()[]{}')
    # add a few block unicode characters
    blocks = ['▁','▂','▃','▄','▅','▆','▇','█','░','▒','▓']
    base.extend(blocks)
    # deduplicate and ensure enough length
    base = [c for i,c in enumerate(base) if c not in base[:i]]
    random.shuffle(base)
    if len(base) < size:
        base.extend(list((string.ascii_letters+string.digits) * 5))
    alphabet = ''.join(base[:size])
    return alphabet

B64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="

def encode_custom(data: bytes, compress: bool=False) -> str:
    # Optionally compress
    if compress:
        data = gzip.compress(data)
    b64 = base64.b64encode(data).decode('ascii')
    # create random alphabet mapping for base64 charset
    alphabet = generate_alphabet(65)  # include '=' padding
    mapping = {b64_char: alphabet[i] for i,b64_char in enumerate(B64_CHARS)}
    # map b64 to custom alphabet
    encoded = ''.join(mapping.get(ch, ch) for ch in b64)
    # embed alphabet and compression flag as header JSON, separated by ':::'
    header = json.dumps({"alpha": alphabet, "comp": bool(compress)})
    payload = header + ":::" + encoded
    return payload

def decode_custom(payload: str) -> Tuple[bytes, bool]:
    # split header and encoded string
    try:
        header, encoded = payload.split(":::", 1)
    except Exception:
        raise ValueError("Invalid payload format: missing header separator ':::'")
    try:
        meta = json.loads(header)
        alphabet = meta.get("alpha")
        comp = meta.get("comp", False)
    except Exception:
        raise ValueError("Invalid header in payload")
    # build reverse mapping
    rev = {alphabet[i]: B64_CHARS[i] for i in range(len(B64_CHARS)) if i < len(alphabet)}
    b64 = ''.join(rev.get(ch, ch) for ch in encoded)
    data = base64.b64decode(b64)
    if comp:
        data = gzip.decompress(data)
    return data, comp

# --- CLI Implementation ---
def show_header():
    print(Fore.CYAN + ASCII_HEADER + Style.RESET_ALL)
    print(Fore.YELLOW + f"Version: {VERSION}    Python: {sys.version.split()[0]}" + Style.RESET_ALL)
    print('')

def boot_sequence():
    """Displays a fake boot sequence with loading bar and ASCII art."""
    # Clear terminal
    os.system('cls' if os.name == 'nt' else 'clear')

    # Center ASCII art in terminal
    columns = shutil.get_terminal_size((80, 20)).columns
    ascii_lines = ASCII_HEADER.strip('\n').split('\n')
    for line in ascii_lines:
        print(line.center(columns))
    print()
    print(Fore.CYAN + "Initializing StynSecure secure environment..." + Style.RESET_ALL)
    print()

    # Boot messages
    messages = [
        "Loading cryptographic modules...",
        "Starting runtime obfuscation engine...",
        "Verifying environment integrity...",
        "Loading UI components...",
        "Calibrating entropy sources...",
        "Finalizing boot sequence..."
    ]
    random.shuffle(messages)

    total_time = random.uniform(2.0, 10.0)  # 2–10 seconds random boot time
    steps = len(messages)
    sleep_per_msg = total_time / (steps + 15)

    bar_length = 40
    progress = 0

    for msg in messages:
        # fake progress increments
        increment = random.randint(5, 15)
        for _ in range(increment):
            progress = min(progress + 1, 100)
            filled = int(bar_length * progress / 100)
            bar = "[" + "#" * filled + "-" * (bar_length - filled) + "]"
            sys.stdout.write(f"\r{Fore.GREEN}{bar}{Style.RESET_ALL} {progress:3d}%")
            sys.stdout.flush()
            time.sleep(sleep_per_msg / increment)
        print(f"  {Fore.YELLOW}{msg}{Style.RESET_ALL}")
        time.sleep(sleep_per_msg)

    # Finish bar if not at 100%
    if progress < 100:
        for i in range(progress, 101):
            filled = int(bar_length * i / 100)
            bar = "[" + "#" * filled + "-" * (bar_length - filled) + "]"
            sys.stdout.write(f"\r{Fore.GREEN}{bar}{Style.RESET_ALL} {i:3d}%")
            sys.stdout.flush()
            time.sleep(0.02)
    print()
    print(Fore.GREEN + "\nSystem initialized successfully. Launching interface..." + Style.RESET_ALL)
    time.sleep(1.2)
    os.system('cls' if os.name == 'nt' else 'clear')

def main_menu():
    show_header()
    res = radiolist_dialog(
        title="StynSecure - Main Menu",
        text="Select a tool:",
        values=[('obf','Tool 1 — Code Obfuscator'),('enc','Tool 2 — Custom Encoder/Decoder'),('exit','Exit')]
    ).run()
    return res

def prompt_file_path(prompt_text='Input file path (leave blank to paste text):'):
    path = input_dialog(title='File input', text=prompt_text).run()
    if not path:
        return None
    return path.strip()

def run_obfuscator():
    lang = radiolist_dialog(title='Language', text='Choose source language', values=[('javascript','JavaScript'),('python','Python'),('lua','Lua')]).run()
    if not lang:
        return
    # options checkboxes
    choices = [
        ('mangle','Identifier mangling (rename variables/functions)'),
        ('string_extraction','String extraction & runtime decoding'),
        ('control_flow','Control-flow flattening (light)'),
        ('dead_code','Dead code insertion'),
        ('minify','Minification (remove comments/whitespace)'),
    ]
    chosen = checkboxlist_dialog(title='Obfuscation options', text='Select obfuscation features (space to toggle):', values=choices).run()
    if chosen is None:
        chosen = []
    options = {k: (k in chosen) for k,_ in choices}
    # get input: file or paste
    use_file = yes_no_dialog(title='Input type', text='Read from file? (No = paste text)').run()
    src = ""
    src_path = None
    if use_file:
        p = input_dialog(title='File path', text='Enter path to source file:').run()
        if not p:
            message_dialog(title='Cancelled', text='No file given. Returning to main menu.').run()
            return
        try:
            src = safe_read_text(p)
            src_path = p
        except Exception as e:
            message_dialog(title='Error', text=f'Failed to read file: {e}').run()
            return
    else:
        data = input_dialog(title='Paste source', text='Paste source code (single-line entry may be limited):').run()
        if data is None:
            return
        src = data

    # perform obfuscation
    try:
        if lang == 'javascript':
            out = obfuscate_javascript(src, options)
        elif lang == 'python':
            out = obfuscate_python(src, options)
        else:
            out = obfuscate_lua(src, options)
    except Exception as e:
        eprint('Obfuscation failed:', str(e))
        traceback.print_exc()
        return

    # output choice
    save = yes_no_dialog(title='Output', text='Save to file? (No = print to console)').run()
    if save:
        outpath = input_dialog(title='Output path', text='Enter output file path:').run()
        if not outpath:
            message_dialog(title='Cancelled', text='No output path provided.').run()
            return
        try:
            safe_write_text(outpath, out)
            message_dialog(title='Saved', text=f'Obfuscated code saved to: {outpath}').run()
        except Exception as e:
            message_dialog(title='Error', text=f'Failed to save file: {e}').run()
    else:
        if len(out) < 10000:
            message_dialog(title='Obfuscated output (preview)', text=out[:10000]).run()
        else:
            tmp = os.path.join(os.getcwd(), 'styn_obfuscated_output.txt')
            safe_write_text(tmp, out)
            message_dialog(title='Output saved', text=f'Output too large to preview. Saved to {tmp}').run()

def run_encoder():
    mode = radiolist_dialog(title='Encoder/Decoder', text='Choose mode', values=[('encode','Encode'),('decode','Decode')]).run()
    if not mode:
        return
    use_file = yes_no_dialog(title='Input type', text='Input from file?').run()
    data = None
    payload_str = None
    if mode == 'encode':
        compress = yes_no_dialog(title='Compression', text='Enable gzip compression before encoding?').run()
        if use_file:
            p = input_dialog(title='File path', text='Enter path to file to encode:').run()
            if not p:
                return
            try:
                with open(p, 'rb') as f:
                    data = f.read()
            except Exception as e:
                message_dialog(title='Error', text=f'Failed to read file: {e}').run()
                return
        else:
            txt = input_dialog(title='Message', text='Enter text to encode:').run() or ''
            data = txt.encode('utf-8')
        try:
            payload_str = encode_custom(data, compress=compress)
        except Exception as e:
            message_dialog(title='Error', text=f'Encoding failed: {e}').run()
            return
        save = yes_no_dialog(title='Output', text='Save encoded payload to file?').run()
        if save:
            outp = input_dialog(title='Output path', text='Enter output path:').run()
            if not outp:
                return
            safe_write_text(outp, payload_str)
            message_dialog(title='Saved', text=f'Encoded payload saved to: {outp}').run()
        else:
            message_dialog(title='Encoded payload', text=payload_str[:10000]).run()
    else:
        if use_file:
            p = input_dialog(title='File path', text='Enter path to encoded file:').run()
            if not p:
                return
            try:
                payload_str = safe_read_text(p)
            except Exception as e:
                message_dialog(title='Error', text=f'Failed to read file: {e}').run()
                return
        else:
            payload_str = input_dialog(title='Encoded payload', text='Paste encoded payload:').run() or ''
        try:
            data, comp = decode_custom(payload_str)
        except Exception as e:
            message_dialog(title='Error', text=f'Decode failed: {e}').run()
            return
        try:
            text_preview = data.decode('utf-8')
            is_text = True
        except Exception:
            is_text = False
            text_preview = f'<binary data: {len(data)} bytes>'
        save = yes_no_dialog(title='Output', text='Save decoded output to file?').run()
        if save:
            outp = input_dialog(title='Output path', text='Enter output path:').run()
            if not outp:
                return
            mode_w = 'w' if is_text else 'wb'
            with open(outp, mode_w) as f:
                if is_text:
                    f.write(text_preview)
                else:
                    f.write(data)
            message_dialog(title='Saved', text=f'Decoded output saved to: {outp}').run()
        else:
            message_dialog(title='Decoded output', text=text_preview[:10000]).run()

def main():
    boot_sequence()
    while True:
        choice = main_menu()
        if choice == 'obf':
            run_obfuscator()
        elif choice == 'enc':
            run_encoder()
        else:
            break
    print('Goodbye!')

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nInterrupted. Exiting.')
    except Exception as e:
        eprint('Fatal error:', e)
        traceback.print_exc()
        try:
            sys.exit(1)
        except SystemExit:
            raise

# -------------------------
# Optional small self-check
# -------------------------
def _self_check():
    """
    A tiny runtime self-check you can call to verify required deps are present
    and that basic functions run without raising exceptions.
    """
    try:
        # check prompt_toolkit & colorama availability (already validated on import)
        _ = radiolist_dialog, message_dialog  # noqa: F841

        # quick encode/decode roundtrip
        sample = b"stynsecure-test"
        enc = encode_custom(sample, compress=False)
        dec, comp = decode_custom(enc)
        assert dec == sample and comp is False

        # basic obfuscation sanity (python)
        src = "def hello():\n    print('hello world')\n"
        ob = obfuscate_python(src, {"mangle": True, "string_extraction": True, "minify": True, "dead_code": False, "control_flow": False})
        if not isinstance(ob, str) or len(ob) == 0:
            raise RuntimeError("Obfuscation returned empty output")

        # If we reach here, basic checks passed:
        print(Fore.GREEN + "[+] Self-check passed: core features appear functional." + Style.RESET_ALL)
        return True
    except AssertionError as ae:
        print(Fore.RED + "[!] Self-check failed (assertion): " + str(ae) + Style.RESET_ALL)
        return False
    except Exception as e:
        print(Fore.RED + "[!] Self-check failed: " + str(e) + Style.RESET_ALL)
        return False

# small helper to print usage when invoked with --self-check
if __name__ == '__main__' and len(sys.argv) > 1:
    if '--self-check' in sys.argv or '--check' in sys.argv:
        ok = _self_check()
        sys.exit(0 if ok else 2)

# End of StynSecure.py (patched)
# License: MIT-style (please adapt if you need a different license)
"""Minimal KiCad S-expression reader/writer and symbol-library helpers."""
import copy, os, re

KICAD = os.environ.get('KICAD_SHARE', '/Applications/KiCad/KiCad.app/Contents/SharedSupport')


class Sym(str):
    """An unquoted atom (keyword, number)."""


def parse(text):
    tokens = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+', text)
    stack, cur = [], []
    for t in tokens:
        if t == '(':
            stack.append(cur); cur = []
        elif t == ')':
            done = cur; cur = stack.pop(); cur.append(done)
        elif t.startswith('"'):
            cur.append(bytes(t[1:-1], 'utf-8').decode('unicode_escape') if '\\' in t else t[1:-1])
        else:
            cur.append(Sym(t))
    return cur[0]


def dump(node, indent=0):
    if not isinstance(node, list):
        if isinstance(node, Sym):
            return str(node)
        if isinstance(node, bool):
            return 'yes' if node else 'no'
        if isinstance(node, (int, float)):
            return f'{node:.4f}'.rstrip('0').rstrip('.') if isinstance(node, float) else str(node)
        return '"' + str(node).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    simple = all(not isinstance(x, list) for x in node)
    if simple:
        return '(' + ' '.join(dump(x) for x in node) + ')'
    pad = '\t' * (indent + 1)
    parts = [dump(node[0])] + [dump(x) for x in node[1:] if not isinstance(x, list)]
    out = '(' + ' '.join(parts)
    for x in node[1:]:
        if isinstance(x, list):
            out += '\n' + pad + dump(x, indent + 1)
    return out + '\n' + '\t' * indent + ')'


def find(node, key):
    return next((x for x in node if isinstance(x, list) and x and x[0] == key), None)


def find_all(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


_libs = {}
def library(lib):
    if lib not in _libs:
        _libs[lib] = parse(open(os.path.join(KICAD, 'symbols', lib + '.kicad_sym')).read())
    return _libs[lib]


def symbol(lib_id):
    """Return a flattened copy of a library symbol, named 'lib:name'."""
    lib, name = lib_id.split(':')
    syms = {s[1]: s for s in find_all(library(lib), 'symbol')}
    s = copy.deepcopy(syms[name])
    ext = find(s, 'extends')
    if ext:
        parent = copy.deepcopy(syms[ext[1]])
        props = {p[1]: p for p in find_all(s, 'property')}
        out = [Sym('symbol'), name]
        for item in parent[2:]:
            if isinstance(item, list) and item[0] == 'property' and item[1] in props:
                out.append(props.pop(item[1]))
            elif isinstance(item, list) and item[0] == 'symbol':
                item[1] = item[1].replace(ext[1], name, 1)
                out.append(item)
            else:
                out.append(item)
        out[2:2] = list(props.values())
        s = out
    s[1] = lib_id
    return s


def pins(sym):
    """{number: (name, x, y, angle, length, unit)} in symbol coordinates (y up)."""
    out = {}
    for unit in find_all(sym, 'symbol'):
        m = re.search(r'_(\d+)_\d+$', unit[1])
        u = int(m.group(1)) if m else 1
        for p in find_all(unit, 'pin'):
            at = find(p, 'at'); ln = find(p, 'length')
            name = find(p, 'name')[1]; num = find(p, 'number')[1]
            out.setdefault(num, (name, float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                                 float(ln[1]), u))
    return out


def prop(sym, key):
    p = next((p for p in find_all(sym, 'property') if p[1] == key), None)
    return p[2] if p else None

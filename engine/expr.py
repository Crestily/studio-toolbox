"""Safe vectorised expressions. A parameter written "=expr" is evaluated over the selected elements: names are
columns (cx cy cz lu lv lw r0 r1 and every numeric property), functions are numpy plus field("name")."""
import ast
import numpy as np

_FUNCS = dict(interp=lambda x, xs, ys: np.interp(x, xs, ys), sin=np.sin, cos=np.cos, tan=np.tan, sqrt=lambda a: np.sqrt(np.maximum(a, 0)), exp=np.exp, log=lambda a: np.log(np.maximum(a, 1e-12)),
              abs=np.abs, minimum=np.minimum, maximum=np.maximum, clip=np.clip, where=np.where, floor=np.floor, ceil=np.ceil,
              pow=np.power, pi=np.pi, min=np.minimum, max=np.maximum, round=np.round,
              pick=lambda i, *v: np.array(v, float)[np.clip(np.asarray(i).astype(int), 0, len(v) - 1)],
              smooth=lambda a, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((a - lo) / np.maximum(hi - lo, 1e-12), 0, 1)))
_OK = (ast.List, ast.Tuple, ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare, ast.BoolOp, ast.IfExp, ast.Call, ast.Name, ast.Load, ast.Constant,
       ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or, ast.Lt, ast.Gt, ast.LtE,
       ast.GtE, ast.Eq, ast.NotEq, ast.BitAnd, ast.BitOr, ast.FloorDiv, ast.Tuple)
_CACHE = {}


def compile_expr(src):
    if src not in _CACHE:
        tree = ast.parse(src.strip(), mode='eval')
        for n in ast.walk(tree):
            if not isinstance(n, _OK):
                raise ValueError('expression node not allowed: %s in %r' % (type(n).__name__, src))
            if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and (n.func.id in _FUNCS or n.func.id in ('field', 'rnd'))):
                raise ValueError('function not allowed in %r' % src)
        _CACHE[src] = compile(tree, '<expr>', 'eval')
    return _CACHE[src]


def evaluate(src, env, n=None):
    """src: number, array or '=expr' string. Returns array broadcast to n when given."""
    if isinstance(src, str):
        if not src.startswith('='):
            return src
        v = eval(compile_expr(src[1:]), {'__builtins__': {}}, dict(_FUNCS, **env))
    else:
        v = src
    v = np.asarray(v, float) if not isinstance(v, str) else v
    if n is not None and not isinstance(v, str) and v.ndim == 0:
        v = np.full(n, float(v))
    return v


def is_expr(v):
    return isinstance(v, str) and v.startswith('=')

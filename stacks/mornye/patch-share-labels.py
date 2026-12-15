"""Give the two configured music sources stable labels without changing paths."""
import ast
import hashlib
from pathlib import Path

target = Path('/app/mornye/core/network_paths.py')
original = target.read_bytes()
assert hashlib.sha256(original).hexdigest() == (
    '3cad9fe7def4814f41a38af589706fdf5691547078b88e0957347f0efc7816e5'
), 'Upstream network_paths.py changed: review the label patch before rebuilding'
text = original.decode()
function = next(
    node for node in ast.parse(text).body
    if isinstance(node, ast.FunctionDef) and node.name == 'describe_shares'
)
lines = text.splitlines(keepends=True)
body = ''.join(lines[function.lineno - 1:function.end_lineno])
anchor = '    table = current_mounts() if mounts is None else mounts\n'
label = '"label": f"{m.share} on {m.host}",'
assert body.count(anchor) == 1 and body.count(label) == 1
body = body.replace(anchor, '''    labels = {
        "/home/mornye/music-downloads/usenet-music": "usenet",
        "/home/mornye/music-downloads/main-library": "main library",
    }
''' + anchor)
body = body.replace(label, '"label": f"{labels.get(m.mount_point, m.share)} on {m.host}",')
target.write_text(''.join(lines[:function.lineno - 1]) + body + ''.join(lines[function.end_lineno:]))

"""Install cooperative scheduling without changing publication authority."""
from pathlib import Path
import ast
import sys
from source_patches import function_span, replace_once


def main(directory):
    root=Path(directory)
    target=root/'native_writers.py'
    source=target.read_text()
    owning=Path(__file__).with_name('native_writers.py').read_text()
    for name in ('operation','publication_api_call'):
        source=replace_once(source,function_span(source,name),function_span(owning,name))
    if 'from . import writer_turn\n' not in source:
        source='from . import writer_turn\n'+source
    if 'COOPERATIVE_TURN = 1\n' not in source:
        source='COOPERATIVE_TURN = 1\n'+source
    ast.parse(source)
    target.write_text(source)
    (root/'writer_turn.py').write_text(Path(__file__).with_name('writer_turn.py').read_text())
    path=root/'workflow.py';source=path.read_text()
    if "result['worker_turn']=1" not in source:
        tree=ast.parse(source)
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='state_health')
        assignment=next(n for n in ast.walk(fn)if isinstance(n,ast.Assign)
                        and any(isinstance(t,ast.Name)and t.id=='result'for t in n.targets))
        lines=source.splitlines(keepends=True)
        lines.insert(assignment.end_lineno,"        from mylar import native_writers\n        if getattr(native_writers,'COOPERATIVE_TURN',0)==1 and native_writers.publication_mode():\n            result['worker_turn']=1\n")
        source=''.join(lines)
    ast.parse(source);path.write_text(source)


if __name__=='__main__':main(sys.argv[1])

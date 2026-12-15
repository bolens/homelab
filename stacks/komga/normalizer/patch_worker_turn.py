"""Add scheduling checks without replacing installed reader implementations."""
import ast
import hashlib
from pathlib import Path
import sys


def once(source, before, after):
    if source.count(before)!=1:
        raise ValueError('Worker source changed; review scheduling adapter')
    return source.replace(before,after,1)


def patched(source):
    tree=ast.parse(source)
    readers={n.name:ast.get_source_segment(source,n)for n in tree.body
             if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name in ('Reader','complete_reader_books')}
    if 'import writer_turn\n' not in source:
        source=once(source,'import zipfile\n','import zipfile\nimport writer_turn\n')
    header='def request(base, route, data=None, key=None, form=None, text=False, limit=None):\n'
    guarded=header+'    turn=writer_turn.current()\n    if turn:turn.check()\n'
    if guarded not in source:
        source=once(source,header,guarded)
    header='    def __init__(self, config, reader=None):\n        self.config = config\n'
    guarded=header+'''        if type(config.get('deterministic_discovery',False)) is not bool:
            raise ValueError('deterministic_discovery must be boolean')
        if config.get('deterministic_discovery',False) and not (
                isinstance(config.get('writer_state'),str) and config['writer_state']):
            raise ValueError('Deterministic discovery requires existing writer coordination')
'''
    if guarded not in source:
        source=once(source,header,guarded)
    result=ast.parse(source)
    after={n.name:ast.get_source_segment(source,n)for n in result.body
           if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name in readers}
    if readers!=after:
        raise ValueError('Installed reader implementation changed')
    return source


CLEANED_METHODS = {
    'refresh_cleaned': '2ac7d59d461645ec1b7ce6034d65a81191a2d464e76967221ba3a806a93a25c1',
    'cycle': 'a33e7e8dbfc519d38bce3a6eedf39f8d71fba68499adedfa0dcb6746c4fd4109',
}


def cleaned_capability(directory):
    path=Path(directory)/'pack_recovery.py';source=path.read_text()
    cls=next(n for n in ast.parse(source).body if isinstance(n,ast.ClassDef)and n.name=='Packs')
    actual={n.name:hashlib.sha256(ast.get_source_segment(source,n).encode()).hexdigest()
            for n in cls.body if isinstance(n,ast.FunctionDef)and n.name in CLEANED_METHODS}
    if actual!=CLEANED_METHODS:
        raise ValueError('Cleaned pack implementation changed; review read-only capability')
    declarations=[n for n in cls.body if isinstance(n,ast.Assign)
                  and any(isinstance(t,ast.Name)and t.id=='CLEANED_REPORT_ONLY'for t in n.targets)]
    if declarations:
        value=ast.literal_eval(declarations[0].value) if len(declarations)==1 else None
        if type(value) is not int or value!=1:
            raise ValueError('Unknown cleaned pack capability')
        return
    lines=source.splitlines(keepends=True)
    lines.insert(cls.lineno,'    CLEANED_REPORT_ONLY = 1\n')
    result=''.join(lines);ast.parse(result);path.write_text(result)


def main(directory):
    cleaned_capability(directory)
    path=Path(directory)/'normalize.py';source=path.read_text();result=patched(source)
    if result!=source:path.write_text(result)


if __name__=='__main__':main(sys.argv[1])

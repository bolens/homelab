"""Admit native background work before its workflow Store access."""
import ast
from pathlib import Path
import sys
import textwrap
from source_patches import replace_once, function_span

MARKER = '# homelab-background-queue-admission-v1'


def search(source):
    if MARKER in source:
        if source.count('queue_admission.search(item, queue, _search_queue_item)') != 1:
            raise ValueError('Search queue admission changed')
        return source
    start = source.index('            if workflow.safe_queue_item(item, queue):\n')
    end = source.index('        else:\n            time.sleep(5)', start)
    body = textwrap.dedent(source[start:end])
    body = replace_once(body, '    continue\n', '    return\n')
    body = body.replace('        time.sleep(5)\n', '', 1)
    source = source[:start] + '            queue_admission.search(item, queue, _search_queue_item)\n' + source[end:]
    source += '\n\ndef _search_queue_item(item, queue):\n' + textwrap.indent(body, '    ')
    source = 'from mylar import queue_admission\n' + MARKER + '\n' + source
    ast.parse(source)
    return source


def ddl(source):
    if MARKER in source:
        if source.count('queue_admission.ddl_take(queue, queue_schedule, queue_control.begin)') != 1:
            raise ValueError('DDL queue admission changed')
        return source
    source = replace_once(source, '            item = queue_schedule.take(queue)',
                          '            item = queue_admission.ddl_take(queue, queue_schedule, queue_control.begin)')
    source = replace_once(source, '            if not workflow.ddl_begin(queue_control.begin, item, queue):\n                continue\n', '')
    source = replace_once(source, '            queue_schedule.started(item)\n', '')
    source = replace_once(source, '            workflow.ddl_finished(item, ddzstat)',
                          '            queue_admission.ddl_finished(item, ddzstat)')
    source = 'from mylar import queue_admission\n' + MARKER + '\n' + source
    ast.parse(source)
    return source


def main(directory):
    root = Path(directory)
    workflow = (root/'workflow.py').read_text()
    # Normalize only the known earlier adapter header. The canonical workflow
    # now owns queue admission and rolling observations directly.
    header = 'from mylar import queue_admission\n' + MARKER + '\n'
    if workflow.startswith(header):
        workflow = workflow[len(header):]
    elif MARKER in workflow:
        raise ValueError('Workflow admission header changed')
    current = Path(__file__).with_name('workflow.py').read_text()
    for name in ('queue_item','dispatch','observe_search','observe_provider'):
        workflow = replace_once(workflow,function_span(workflow,name),function_span(current,name))
    old = "        rows=library_status.confirmed(db.DBConnection())\n        seen=store().get('meta','library_seen')\n        current={str(r['IssueID']) for r in rows}\n"
    observed = "        rows,current,seen=queue_admission.library_observations(db.DBConnection(),store())\n"
    if old in workflow:
        workflow = replace_once(workflow, old, observed)
    elif workflow.count(observed) != 1:
        raise ValueError('Workflow library observation boundary changed')
    changes = {root/'queues/search.py': search((root/'queues/search.py').read_text()),
               root/'queues/ddl.py': ddl((root/'queues/ddl.py').read_text())}
    changes[root/'workflow.py'] = workflow
    # Keep the owning health module byte-exact for the installed ABI gate.
    changes[root/'worker_health.py'] = Path(__file__).with_name('worker_health.py').read_text()
    searches = (root/'search.py').read_text()
    if MARKER not in searches:
        searches = replace_once(searches,
            'def searchforissue(issueid=None, new=False, rsschecker=None, manual=False):',
            '@queue_admission.wanted_search\ndef searchforissue(issueid=None, new=False, rsschecker=None, manual=False):')
        searches = 'from mylar import queue_admission\n'+MARKER+'\n'+searches
    changes[root/'search.py'] = searches
    updater = (root/'updater.py').read_text()
    if MARKER not in updater:
        updater = replace_once(updater,'def foundsearch(', '@queue_admission.admitted\ndef foundsearch(')
        updater = 'from mylar import queue_admission\n'+MARKER+'\n'+updater
    changes[root/'updater.py'] = updater
    for path, source in changes.items():
        path.write_text(source)
    (root/'queue_admission.py').write_text(Path(__file__).with_name('queue_admission.py').read_text())
    (root/'library_status.py').write_text(Path(__file__).with_name('library_status.py').read_text())
    (root/'workflow_nzb.py').write_text(Path(__file__).with_name('workflow_nzb.py').read_text())


if __name__ == '__main__':
    main(sys.argv[1])

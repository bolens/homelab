"""Native admission at background queue boundaries, before workflow locks."""
from contextlib import nullcontext
from functools import wraps
import time

_LIBRARY_CURSOR = 0
LIBRARY_BATCH = 16


def library_observations(database, journal):
    """Rolling status observations, never import acknowledgements or authority."""
    global _LIBRARY_CURSOR
    from mylar import library_status
    candidates = sorted(library_status.catalog_rows(database), key=lambda row: str(row['IssueID']))
    seen = journal.get('meta', 'library_seen')
    known = {str(row['IssueID']) for row in candidates}
    current = set(seen or ()) & known
    batch = [candidates[(_LIBRARY_CURSOR + offset) % len(candidates)]
             for offset in range(min(LIBRARY_BATCH, len(candidates)))]
    _LIBRARY_CURSOR = (_LIBRARY_CURSOR + len(batch)) % len(candidates) if candidates else 0
    rows = []
    for row in batch:
        current.discard(str(row['IssueID']))
        if library_status.present(row['ComicLocation'], row['Location'], row['Status']):
            rows.append(row)
            current.add(str(row['IssueID']))
    return rows, current, seen


def operation():
    from mylar import native_writers
    return native_writers.operation() if native_writers.publication_mode() else nullcontext()


def admitted(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with operation():
            return function(*args, **kwargs)
    return wrapped


def state_call(function, *args, **kwargs):
    """Wait only for admission; never replay a state mutation or its exit."""
    from mylar import native_writers, media_writer
    if native_writers.active():
        return function(*args, **kwargs)
    while True:
        entered = False
        try:
            with operation():
                entered = True
                return function(*args, **kwargs)
        except media_writer.Busy:
            if entered:
                raise
        time.sleep(5)


def optional_state_call(function, *args, **kwargs):
    """Sample transfer telemetry only if Writer is immediately available."""
    from mylar import native_writers, media_writer, writer_turn
    if native_writers.active() or not native_writers.publication_mode():
        return function(*args, **kwargs)
    writer = native_writers.owner()
    if writer_turn.pending(writer):
        return False
    from contextlib import ExitStack
    with ExitStack() as held:
        try:
            held.enter_context(writer.hold(timeout=0, allow_pending=True,
                                          allow_tagger_pending=True, allow_release_pending=True))
        except media_writer.Busy:
            return False
        if writer_turn.pending(writer):
            return False
        # Full native checks still own authority; raw exclusion grants none.
        with operation():
            return function(*args, **kwargs)


def wanted_search(function):
    @wraps(function)
    def wrapped(issueid=None, new=False, rsschecker=None, manual=False):
        if issueid or rsschecker:
            return function(issueid=issueid, new=new, rsschecker=rsschecker, manual=manual)
        # The scheduled Wanted scan must survive a concurrent individual search.
        # Waiting outside Writer preserves the active search and its pacing.
        from mylar import media_writer
        while True:
            entered = False
            try:
                with operation():
                    entered = True
                    import mylar
                    if not mylar.SEARCHLOCK:
                        return function(issueid=issueid, new=new, rsschecker=rsschecker, manual=manual)
            except media_writer.Busy:
                if entered:
                    raise
            time.sleep(5)
    return wrapped


def nzb_take(queue, take):
    absent = object()
    while True:
        selected = absent
        try:
            with operation():
                selected = take(queue)
            return selected
        except Exception as error:
            # The owning take restores the item when durable ownership fails.
            # A final admission refusal happens after take returned instead.
            if selected is not absent:
                queue.put(selected)
            from mylar import logger
            logger.warn('NZB monitoring admission deferred (%s)', type(error).__name__)
            time.sleep(5)


def search(item, queue, process):
    try:
        return process(item, queue)
    except Exception as error:
        # Reservations remain authoritative if a prior send had an uncertain reply.
        queue.put(item)
        from mylar import logger
        logger.warn('Search queue item retained after native admission or processing failure (%s)', type(error).__name__)
    finally:
        # Preserve native pacing without monopolizing the cross-process Writer.
        time.sleep(5)


def ddl_take(queue, schedule, begin):
    item = None
    try:
        with operation():
            item = schedule.take(queue)
            if item is None or item == 'exit':
                return item
            from mylar import workflow
            if not workflow.ddl_begin(begin, item, queue):
                return None
            schedule.started(item)
            return item
    except Exception as error:
        if item is not None and item != 'exit':
            queue.put(item)
        from mylar import logger
        logger.warn('DDL selection retained after native admission failure (%s)', type(error).__name__)
        time.sleep(5)
        return None


def ddl_finished(item, result):
    from mylar import workflow
    return state_call(workflow.ddl_finished, item, result)

"""Explicit engineering commands; generated code stays in the sandbox."""
import json
from sovereign.engineering.lifecycle import CapabilityLifecycle
from sovereign.engineering.extensions import ExtensionRegistry


def route_engineering(text):
    if not isinstance(text, str) or not text.strip().lower().startswith('engineering:'):
        return None
    return text.strip()[12:].strip()


def run_engineering(turn, text, command, allow, *, lifecycle_factory=CapabilityLifecycle, registry_factory=ExtensionRegistry):
    def authorize(actions):
        return not turn.stop_reason() and allow(turn, text, actions) is True and not turn.stop_reason()
    def finish(status, **fields):
        return dict(status=turn.stop_reason() or status, security_verified=False, **fields)
    if turn.stop_reason():
        return finish('cancelled')
    try:
        op, _, raw = command.partition(' ')
        op = op.lower()
        if len(raw)>12000:
            raise ValueError('Request too large')
        args = json.loads(raw) if raw else {}
        if not isinstance(args, dict):
            raise ValueError('Expected object')
        schemas = {'build': {'name','requirements','cases'}, 'list': set(), 'run': {'name','function','arguments'}, 'activate': {'name','version'}, 'rollback': {'name','version'}, 'deactivate': {'name'}}
        if op not in schemas or set(args)!=schemas[op]:
            return finish('unsupported')
        turn.state('thinking')
        if op == 'build':
            name = ExtensionRegistry.name(args['name'])
            candidate = lifecycle_factory().prepare(args['requirements'], args['cases'], authorize=authorize, should_stop=turn.stop_reason)
            if turn.stop_reason() or candidate['status']!='candidate_ready_for_review':
                return finish(candidate['status'])
            registry = registry_factory()
            version = registry.register(name, candidate, args['cases'], authorize=authorize)
            if version is None:
                return finish('denied')
            if turn.stop_reason():
                return finish('cancelled', name=name, version=version, activated=False)
            active = registry.activate(name, version, authorize=authorize)
            return finish('completed' if active else 'registered_inactive', name=name, version=version, activated=active)
        registry = registry_factory()
        if op == 'list':
            with registry.connect() as db:
                rows = db.execute('SELECT v.name,v.version,CASE WHEN a.version=v.version THEN 1 ELSE 0 END FROM versions v LEFT JOIN active a ON a.name=v.name ORDER BY v.name,v.version LIMIT 101').fetchall()
            return finish('completed', extensions=[dict(name=n,version=v,active=bool(a)) for n,v,a in rows[:100]], truncated=len(rows)>100)
        if op in ('activate','rollback'):
            active = registry.activate(**args, authorize=authorize)
            return finish('completed' if active else 'denied', activated=active)
        if op == 'deactivate':
            name = ExtensionRegistry.name(args['name'])
            if not authorize(['Deactivate extension',name]):
                return finish('denied')
            registry.deactivate(name)
            return finish('completed')
        execution = registry.execute(**args, authorize=authorize)
        return finish(execution['status'], execution=execution, functional_outcome_verified=False)
    except Exception as error:
        return finish('failed', error_type=type(error).__name__)

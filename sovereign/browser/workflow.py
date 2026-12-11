"""Bounded, explicitly approved public-page workflows."""
from copy import deepcopy
from time import monotonic
from uuid import uuid4
from sovereign.browser.advanced_interaction import AdvancedBrowserInteraction

class BrowserWorkflow:
    def __init__(self, engine):
        self.interaction = AdvancedBrowserInteraction(engine)
        self.engine = engine
        self.running = False

    def run(self, steps, *, authorize, should_stop=lambda: False):
        if self.running: raise RuntimeError("Workflow already running.")
        self.running = True
        try:
            return self._run(steps, authorize, should_stop)
        finally:
            self.interaction.snapshot = None
            self.running = False

    def _run(self, steps, authorize, should_stop):
        if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
            raise ValueError("Expected one to eight steps.")
        steps = deepcopy(steps)
        for step in steps:
            if not isinstance(step, dict) or set(step) != {"operation", "label", "value"}:
                raise ValueError("Invalid step.")
            op, label, value = step["operation"], step["label"], step["value"]
            if op not in ("fill", "check", "select", "scroll") or not isinstance(label, str):
                raise ValueError("Unsupported operation.")
            if op == "scroll":
                if label or type(value) is not int or not 1 <= abs(value) <= 1000: raise ValueError("Invalid scroll.")
            elif not label.strip() or len(label)>200: raise ValueError("Invalid label.")
            elif op == "check":
                if type(value) is not bool: raise ValueError("Boolean required.")
            elif not isinstance(value,str) or len(value)>200 or any(ord(c)<32 or ord(c)==127 for c in value):
                raise ValueError("Invalid public value.")
        page = self.interaction.page()
        url, generation = page.url, self.engine._generation
        deadline = monotonic()+60
        report = {"task_id":uuid4().hex,"status":"pending","steps":[]}
        def stopped(): return should_stop() or monotonic() >= deadline
        def current():
            return self.interaction.page() is page and page.url == url and self.engine._generation == generation
        def finish(status):
            report["status"] = status
            return report
        if stopped(): return finish("cancelled")
        if authorize(url, deepcopy(steps)) is not True: return finish("denied")
        for index, step in enumerate(steps,1):
            if stopped(): return finish("cancelled")
            try:
                if not current(): return finish("scope_changed")
                op, label, value = step["operation"],step["label"],step["value"]
                eid = None
                if op != "scroll":
                    snapshot = self.interaction.observe()
                    matches = [e for e in snapshot["elements"] if e["operation"]==op and e["label"]==label]
                    if len(matches)!=1: return finish("target_missing_or_ambiguous")
                    eid = matches[0]["id"]
                def grant(source, operation, element_id, requested):
                    return not stopped() and current() and source==url and operation==op and element_id==eid and type(requested) is type(value) and requested==value
                if op == "scroll": result = self.interaction.scroll(value,authorize=grant,should_stop=stopped)
                else: result = self.interaction.execute(snapshot["snapshot_id"],eid,value,authorize=grant,should_stop=stopped)
                verified = result.get("status")=="completed" and result.get("action_verified") is True
                report["steps"].append({"step":index,"operation":op,"status":result.get("status"),"action_verified":verified})
                if not verified: return finish("incomplete")
                if not current(): return finish("scope_changed")
            except Exception as error:
                report["error_type"] = type(error).__name__
                return finish("incomplete")
        return finish("completed")

"""Authorized browser integration for the central runtime."""
import json
from uuid import uuid4


def route_browser(text):
    if not isinstance(text, str):
        return None
    text = text.strip()
    if not text.lower().startswith("browser:"):
        return None
    command = text[8:].strip()
    if command.lower() == "close":
        return ("close", "")
    if command.lower() in ("auth-handover", "auth-close", "auth-status", "auth-read", "auth-pause", "modern-close", "modern-manual", "modern-status"):
        return (command.lower(), "")
    if command.lower() == "read":
        return ("read", "")
    for operation in ("modern-follow", "modern-journey", "modern-open", "auth-open", "auth-login", "auth-follow", "auth-scoped", "open", "act", "find", "follow", "journey", "scoped"):
        prefix = operation + " "
        if command.lower().startswith(prefix):
            return operation, command[len(prefix):].strip()
    return ("unsupported", "")


class BrowserRuntime:
    def __init__(self):
        self.engine = None
        self.auth_engine = None
        self.modern_engine = None

    def close(self):
        try:
            self.close_modern()
        finally:
            self.close_existing()

    def close_modern(self):
        engine, self.modern_engine = self.modern_engine, None
        if engine is not None: engine.close()

    def close_existing(self):
        try:
            self.close_auth()
        finally:
            self.close_public()

    def close_auth(self):
        engine, self.auth_engine = self.auth_engine, None
        if engine is not None:
            engine.close()

    def close_public(self):
        if self.engine is not None:
            self.engine.close()
            self.engine = None

    def run(self, turn, text, command, allow):
        operation, payload = command
        stop = turn.stop_reason
        result = {
            "task_id": uuid4().hex,
            "status": "unsupported",
            "steps": []
        }

        def finish(status):
            result["status"] = stop() or status
            return result

        def record(tool, verified):
            result["steps"].append({
                "step": len(result["steps"]) + 1,
                "tool": tool,
                "status": "completed" if verified else "unverified",
                "evidence": {"verified": verified}
            })

        if stop():
            return finish(stop())

        try:
            if operation == "close":
                self.close()
                return finish("completed")

            if operation.startswith("modern-"):
                from sovereign.browser.modern_engine import ModernEngine
                from sovereign.browser.policy import BrowserPolicy
                if operation == "modern-close":
                    self.close_modern()
                    return finish("completed")
                if operation == "modern-open":
                    parts = payload.split()
                    url = parts[0]
                    hosts = tuple(dict.fromkeys([BrowserPolicy.validate(url).hostname]+parts[1:]))
                    candidate = ModernEngine(url, hosts, approved=True)
                    if allow(turn,text,["Experimental manual browser; persistent local cookies", "Allow HTTPS connectivity to: "+", ".join(hosts), "Not an OS-level sandbox; websites may perform state changes"]) is not True or stop():
                        return finish("denied")
                    self.close_modern()
                    self.modern_engine = candidate
                    turn.state("executing")
                    try:
                        verified = candidate.start()
                        if not verified or stop(): self.close_modern()
                    except BaseException:
                        self.close_modern()
                        raise
                    record("browser_modern_open",verified and not stop())
                    return finish("completed" if verified else "unverified")
                engine = self.modern_engine
                if engine is None: return finish("browser_not_open")
                if operation == "modern-status":
                    result["active"] = engine.broker.active()
                    return finish("completed")
                if operation == "modern-follow":
                    from sovereign.browser.modern_intelligence import follow
                    try:
                        raw = follow(engine, payload, lambda actions: allow(turn,text,actions), stop)
                        for step in raw["steps"]: record("modern_navigation",step["verified"])
                        return finish(raw["status"])
                    finally:
                        self.close_modern()
                if operation == "modern-journey":
                    from sovereign.browser.modern_journey import journey
                    try:
                        raw = journey(engine, payload, lambda actions: allow(turn,text,actions), stop)
                        for step in raw["steps"]: record("modern_navigation",step["verified"])
                        return finish(raw["status"])
                    finally:
                        self.close_modern()
                if operation == "modern-manual":
                    if allow(turn,text,["Allow 90 seconds of manual browser interaction on approved hosts"]) is not True or stop(): return finish("denied")
                    turn.state("executing")
                    return finish("completed" if engine.manual(stop) else "incomplete")
                return finish("unsupported")

            if operation.startswith("auth-"):
                from sovereign.browser.authenticated_engine import AuthenticatedEngine
                from sovereign.browser.manual_authentication import ManualAuthentication
                from sovereign.browser.policy import BrowserPolicy
                from sovereign.browser.authenticated_intelligence import run as run_auth

                def consent(actions):
                    return not stop() and allow(turn, text, actions) is True and not stop()

                if operation == "auth-close":
                    self.close_auth()
                    return finish("completed")
                if operation == "auth-open":
                    BrowserPolicy.validate(payload)
                    if "?" in payload or "#" in payload:
                        return finish("unsupported")
                    if not consent(["Open isolated manual sign-in browser: " + payload]):
                        return finish("denied")
                    self.close_auth()
                    self.close_public()
                    self.auth_engine = AuthenticatedEngine(payload, approved=True)
                    turn.state("executing")
                    try:
                        self.auth_engine.start()
                        raw = self.auth_engine.navigate(payload, approved=True, should_stop=stop)
                        verified = raw["navigation_verified"] is True
                        record("authenticated_open", verified)
                        if not verified:
                            self.close_auth()
                        return finish(raw["status"])
                    except BaseException:
                        self.close_auth()
                        raise
                engine = self.auth_engine
                if engine is None:
                    return finish("browser_not_open")
                if operation == "auth-status":
                    result["session"] = engine.status()
                    return finish("completed")
                page = engine.require_page()
                source = page.url
                generation = engine.scope._generation
                def unchanged():
                    return engine.require_page() is page and page.url == source and engine.scope._generation == generation
                if operation == "auth-login":
                    engine.scope.validate(payload)
                    if not consent(["Allow one manual login submission to: " + payload, "Enter credentials yourself in the browser"]):
                        return finish("denied")
                    if not unchanged():
                        return finish("scope_changed")
                    turn.state("executing")
                    raw = ManualAuthentication(engine).run(payload, approved=True, should_stop=stop)
                    record("manual_submission", raw["submission_verified"] is True)
                    result["authentication_verified"] = False
                    return finish(raw["status"])
                if operation == "auth-handover":
                    if not consent(["Confirm you are signed in and authorize read-only navigation on: " + engine.scope.status()["host"], "HTTP success alone does not prove login"]):
                        return finish("denied")
                    if not unchanged():
                        return finish("scope_changed")
                    engine.handover(approved=True)
                    record("authenticated_handover", True)
                    return finish("completed")
                if operation == "auth-pause":
                    engine.pause()
                    return finish("completed")
                if operation == "auth-read":
                    if engine.scope.state != "authorized" or engine.verified_url != source or engine.pending is not None:
                        return finish("unverified")
                    if not consent(["Read visible page text locally; return up to 6000 characters"]):
                        return finish("denied")
                    if not unchanged():
                        return finish("scope_changed")
                    body = page.locator("body").inner_text(timeout=5000)[:6000]
                    if not unchanged() or stop() or engine.verified_url != source:
                        return finish("unverified")
                    result["page"] = {"text": body, "content_available": bool(body.strip())}
                    record("authenticated_read", bool(body.strip()))
                    return finish("completed" if body.strip() else "unverified")
                if operation == "auth-scoped":
                    from sovereign.browser.authenticated_journey import AuthenticatedJourney
                    destinations = [item.strip() for item in payload.split(" then ")]
                    journey = AuthenticatedJourney(engine)
                    raw = journey.run(destinations, authorize=lambda s, ds: consent(["Starting page: " + s, "Authorize ordered GET navigation; GET may change server state"] + list(ds)), should_stop=stop)
                    for step in raw["steps"]:
                        record("authenticated_navigation", step["verified"] is True)
                    return finish(raw["status"])
                if operation == "auth-follow":
                    if not consent(["Allow local planning using visible link labels and destinations from this signed-in site", "Each discovered destination requires separate approval"]):
                        return finish("denied")
                    if not unchanged():
                        return finish("scope_changed")
                    raw = run_auth(engine, payload, authorize=lambda s,d,l: consent(["Source: " + s, "Navigate to: " + d, "Observed link: " + l]), should_stop=stop, progress=turn.state)
                    for step in raw["steps"]:
                        record("authenticated_navigation", step["verified"] is True)
                    return finish(raw["status"])
                return finish("unsupported")

            if operation == "open":
                if self.auth_engine is not None:
                    return finish("close_authenticated_session_first")
                from sovereign.browser.policy import BrowserPolicy
                from sovereign.browser.engine import BrowserEngine
                from sovereign.browser.execution_modes import BrowserExecution

                host = BrowserPolicy.validate(payload).hostname

                if allow(turn, text, [
                    "Open visible browser: " + payload
                ]) is not True or stop():
                    return finish("denied")

                if self.engine is None:
                    self.engine = BrowserEngine()

                turn.state("executing")

                raw = BrowserExecution(self.engine).run(
                    payload,
                    mode="interactive",
                    authorize=lambda h, m: (
                        h == host and m == "interactive" and not stop()
                    ),
                    should_stop=stop
                )

                evidence = raw.get("evidence", {})
                verified = (
                    raw.get("status") == "completed"
                    and evidence.get("navigation_verified") is True
                    and evidence.get("content_available") is True
                )

                record("browser_navigate", verified)
                return finish(
                    "completed" if verified else "unverified"
                )

            if operation in ("read", "find", "follow", "journey", "scoped"):
                if self.engine is None or not self.engine.session_alive():
                    return finish("browser_not_open")

                from sovereign.browser.journey import BrowserJourney

                def authorize(source, destination, label):
                    return not stop() and allow(turn, text, [
                        "Source: " + source,
                        "Navigate to: " + destination,
                        "Observed link: " + label
                    ]) is True

                grant = None

                if operation == "scoped":
                    from sovereign.browser.journey_scope import (
                        JourneyGrant, validate_destinations
                    )
                    from sovereign.browser.interaction import BrowserInteraction

                    page = BrowserInteraction(self.engine).page()
                    source = page.url
                    generation = self.engine._generation

                    destinations = validate_destinations(source, payload)

                    actions = [
                        "Starting page: " + source,
                        "Authorize ordered public navigation only",
                        "Maximum duration: 120 seconds"
                    ]

                    actions.extend(
                        str(index) + ". " + destination
                        for index, destination in enumerate(destinations, 1)
                    )

                    approved = allow(turn, text, actions)

                    if approved is not True or stop():
                        return finish("denied")

                    if (
                        BrowserInteraction(self.engine).page() is not page
                        or page.url != source
                        or self.engine._generation != generation
                    ):
                        return finish("scope_changed")

                    grant = JourneyGrant(
                        source, destinations,
                        approved=True, should_stop=stop
                    )

                try:
                    raw = BrowserJourney(self.engine).run(
                        operation, payload,
                        authorize=authorize,
                        should_stop=stop,
                        progress=turn.state,
                        grant=grant
                    )
                finally:
                    if grant is not None:
                        grant.revoke()

                for step in raw["steps"]:
                    record(
                        "browser_" + step["operation"],
                        step["verified"] is True
                    )
                    if "destination" in step:
                        result["steps"][-1]["evidence"]["destination"] = step["destination"]

                for key in ("page", "match", "error_type", "planning_route"):
                    if key in raw:
                        result[key] = raw[key]

                return finish(raw["status"])

            if operation == "act":
                if self.engine is None or not self.engine.session_alive():
                    return finish("browser_not_open")

                from sovereign.browser.local_planner import LocalBrowserPlanner

                turn.state("thinking")
                approved = []

                def authorize(source, plan):
                    if approved or stop():
                        return False
                    actions = ["Browser page: " + source]
                    actions.extend(
                        json.dumps(step, ensure_ascii=True)
                        for step in plan
                    )
                    if allow(turn, text, actions) is not True or stop():
                        return False
                    approved.extend(plan)
                    turn.state("executing")
                    return True

                raw = LocalBrowserPlanner(self.engine).run(
                    payload,
                    authorize=authorize,
                    should_stop=stop
                )

                for step in raw.get("steps", []):
                    record(
                        "browser_" + step["operation"],
                        step.get("action_verified") is True
                    )

                result["planning_route"] = raw.get("planning_route")
                status = raw.get("status", "incomplete")

                if status == "completed":
                    expected = [
                        "browser_" + s["operation"] for s in approved
                    ]
                    observed = [
                        s["tool"] for s in result["steps"]
                    ]
                    if (
                        not approved
                        or expected != observed
                        or any(
                            s["status"] != "completed"
                            for s in result["steps"]
                        )
                    ):
                        status = "unverified"

                return finish(status)

            return finish("unsupported")

        except Exception as error:
            result["error_type"] = type(error).__name__
            return finish("incomplete")

        finally:
            if result["steps"]:
                turn.state("verifying")
                for step in result["steps"]:
                    turn.emit("task.step", **step)

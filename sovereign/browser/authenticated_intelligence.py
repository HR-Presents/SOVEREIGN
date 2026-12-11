"""Read-only authenticated navigation with explicit observed-hop consent."""
from sovereign.browser.authenticated_journey import AuthenticatedJourney
from sovereign.browser.intelligent_navigation import choose_link
from sovereign.browser.authenticated_observation import eligible_links


def snapshot(engine):
    page = engine.require_page()
    if engine.scope.state != "authorized" or engine.verified_url != page.url or engine.pending is not None:
        raise PermissionError("Verified handover required.")
    source = page.url
    elements = []
    generation = engine.scope._generation
    for item in eligible_links(engine, page):
        if item["label"]:
            elements.append(dict(id=item["id"], tag="a", href=item["href"], label=item["label"],
                                 navigation_candidate=True, sensitive=False, disabled=False))
    if engine.scope.state != "authorized" or engine.scope._generation != generation or engine.verified_url != source:
        raise PermissionError("Authority changed.")
    if engine.require_page() is not page or page.url != source:
        raise PermissionError("Page changed.")
    return {"url": source, "title": "", "elements": elements}


def select(snapshot_data, objective, *, should_stop, chooser=choose_link):
    if should_stop():
        raise InterruptedError()
    matches = [e for e in snapshot_data["elements"] if e["label"].casefold() == objective.strip().casefold()]
    if len({e["href"] for e in matches}) == 1:
        return matches[0]
    selected = chooser(snapshot_data, objective, should_stop=should_stop)
    if selected not in snapshot_data["elements"]:
        raise PermissionError("Unobserved proposal.")
    return selected


def run(engine, objective, *, authorize, should_stop, progress):
    labels = [s.strip() for s in objective.split(" then ")]
    if not 1 <= len(labels) <= 4 or any(not 1 <= len(s) <= 200 for s in labels):
        raise ValueError("Invalid objective.")
    result = {"status": "incomplete", "steps": []}
    visited = {engine.require_page().url}
    for label in labels:
        if should_stop():
            result["status"] = "cancelled"
            return result
        progress("thinking")
        data = snapshot(engine)
        selected = select(data, label, should_stop=should_stop)
        destination = selected["href"]
        if destination in visited:
            return result
        def permit(source, destinations):
            if source != data["url"] or destinations != (destination,) or should_stop():
                return False
            allowed = authorize(source, destination, selected["label"])
            if allowed is True and not should_stop():
                progress("executing")
                return True
            return False
        raw = AuthenticatedJourney(engine).run([destination], authorize=permit, should_stop=should_stop)
        result["steps"].extend(raw["steps"])
        if raw["status"] != "completed":
            result["status"] = raw["status"]
            return result
        visited.add(destination)
    result["status"] = "completed"
    return result

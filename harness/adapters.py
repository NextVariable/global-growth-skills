"""Host integration boundary and deterministic synthetic implementation."""

from typing import Protocol

from .planning import body_only
from .provenance import format_money


class Adapter(Protocol):
    """Host integrations must enforce the request's tool policy out of process.

    Return structured drafts only. Calls can be repeated after recovery.
    """

    execution: str

    def execute(self, request: dict) -> dict: ...


class FixtureAdapter:
    execution = "fixture"

    def execute(self, request):
        context = request["context"]
        if request["stage"] == "strategy":
            return {
                "recommendation": f"Focus on {context['audience']} for {context['goal']}."
            }
        kind = request["artifact_kind"]
        if request.get("draft_focus") == "follow-up-email":
            markdown = f"Would a short walkthrough for {context['audience']} be useful?"
            if not body_only(request.get("draft_brief", context["goal"])):
                markdown = f"Subject: Following up on {context['product']}\n\n{markdown}"
        elif kind == "positioning":
            positioning = request.get("decision", {}).get(
                "recommendation", f"For {context['audience']}: {context['goal']}."
            )
            markdown = f"# {context['product']}\n\n{positioning}"
        elif kind == "pricing":
            price = context["price"]
            display = format_money(price["amount_minor"], price["currency"])
            markdown = f"Price: {display} per {price['unit']}. (Input: {price['amount_minor']} minor units)"
        elif kind == "capabilities":
            markdown = "Supported: " + (
                ", ".join(context["capabilities"]) or "None declared."
            )
        else:
            recipes = {
                "launch-plan": "Test one channel with a small, consent-based pilot and track qualified replies.",
                "sales-plan": "Draft discovery questions for the intended audience and define a follow-up decision.",
                "experiment-plan": "Define eligible users, a primary outcome, a guardrail, and a stopping rule before testing.",
            }
            markdown = f"# {kind} for {context['product']}\n\n" + recipes[kind]
            if request.get("handoffs"):
                markdown += "\n\nInputs: " + ", ".join(
                    h["kind"] for h in request["handoffs"]
                )
        return {"kind": kind, "markdown": markdown}


class HandoffAdapter:
    """Import operator-supplied results without claiming a verified model call."""

    execution = "handoff"

    def __init__(self, entries):
        from .contracts import HarnessError, validate

        validate("handoff-results", entries)
        self.results = {item["input_digest"]: item["result"] for item in entries}
        if len(self.results) != len(entries):
            raise HarnessError("duplicate handoff input digest")

    def execute(self, request):
        from .contracts import HarnessError, digest

        value = self.results.get(digest(request))
        if value is None:
            raise HarnessError("handoff does not match the current request snapshot")
        return value

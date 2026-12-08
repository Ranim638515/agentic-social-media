"""Orchestrateur Central LangGraph (Agent 0) : graphe, boucle qualite et validation humaine (HITL)."""
import uuid
from typing import Callable

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.agents.analytics import analytics
from app.agents.business_understanding import business_understanding
from app.agents.content_generation import content_generation
from app.agents.learning import learning
from app.agents.publishing import publishing
from app.agents.quality_control import quality_control
from app.agents.research import research
from app.agents.seo_optimization import seo_optimization
from app.agents.strategy import strategy
from app.agents.visual_generation import visual_generation
from app.checkpointer import SQLAlchemyCheckpointer
from app.database import SessionLocal
from app.models import AgentRun
from app.state import PostState


def _safe_uuid(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def _run_with_audit(agent_name: str, fn: Callable[[PostState], dict], session_factory=SessionLocal):
    """Enveloppe un agent pour journaliser son execution dans agent_runs et gerer les erreurs."""

    def node(state: PostState) -> dict:
        tenant_uuid = _safe_uuid(state.get("tenant_id"))
        campaign_uuid = _safe_uuid(state.get("campaign_id"))
        run_id = None

        if tenant_uuid is not None:
            try:
                with session_factory() as db:
                    run = AgentRun(
                        tenant_id=tenant_uuid,
                        campaign_id=campaign_uuid,
                        agent_name=agent_name,
                        status="running",
                        input={"keys": sorted(state.keys())},
                    )
                    db.add(run)
                    db.commit()
                    db.refresh(run)
                    run_id = run.id
            except Exception:
                run_id = None

        try:
            result = fn(state)
        except Exception as exc:
            if run_id is not None:
                try:
                    with session_factory() as db:
                        run = db.get(AgentRun, run_id)
                        if run:
                            run.status = "error"
                            run.error = str(exc)[:1000]
                            db.commit()
                except Exception:
                    pass
            raise

        if run_id is not None:
            try:
                with session_factory() as db:
                    run = db.get(AgentRun, run_id)
                    if run:
                        run.status = "success"
                        run.output = {"updated_keys": sorted(result.keys())}
                        db.commit()
            except Exception:
                pass

        return result

    return node


def human_approval(state: PostState) -> dict:
    """Noeud HITL : interrompt le workflow et attend Approve / Edit / Request revision / Reject."""
    decision_payload = interrupt(
        {
            "post_draft": state.get("post_draft") or {},
            "visual_asset": state.get("visual_asset") or {},
            "quality_report": state.get("quality_report") or {},
            "current_item": state.get("current_item") or {},
        }
    )

    action = (decision_payload.get("decision") or "reject").strip().lower()
    comment = decision_payload.get("comment") or ""
    approved_version = decision_payload.get("approved_version") or 1

    if action == "approve":
        return {
            "approval_status": "approved",
            "approved_version": int(approved_version),
            "human_feedback": comment,
        }

    if action == "edit":
        edited_draft = dict(state.get("post_draft") or {})
        edited_fields = decision_payload.get("edited_draft") or {}
        edited_draft.update({k: v for k, v in edited_fields.items() if v is not None})
        return {
            "post_draft": edited_draft,
            "approval_status": "edited",
            "approved_version": int(approved_version),
            "human_feedback": comment,
        }

    if action == "revision":
        target = decision_payload.get("target") or "content"
        q_report = dict(state.get("quality_report") or {})
        q_report["revision_instructions"] = comment or "Revision demandee par l'utilisateur"
        q_report["revision_target"] = target
        return {
            "approval_status": "revision",
            "decision": "revise",
            "revision_target": target,
            "quality_report": q_report,
            "human_feedback": comment,
        }

    return {
        "approval_status": "rejected",
        "human_feedback": comment,
    }


def _route_after_quality(state: PostState) -> str:
    if state.get("decision") == "revise":
        if state.get("revision_target") == "visual":
            return "visual_generation"
        return "content_generation"
    return "human_approval"


def _route_after_human(state: PostState) -> str:
    status = (state.get("approval_status") or "").strip().lower()
    if status in {"approved", "edited"}:
        return "publishing"
    if status == "revision":
        if state.get("revision_target") == "visual":
            return "visual_generation"
        return "content_generation"
    return END


def _route_entry(state: PostState) -> str:
    """Permet de demarrer directement a content_generation ou strategy si le contexte est deja fourni."""
    if state.get("brand_profile") and state.get("research_report") and state.get("content_plan") and state.get("current_item"):
        return "content_generation"
    if state.get("brand_profile") and state.get("research_report"):
        return "strategy"
    if state.get("brand_profile"):
        return "research"
    return "business_understanding"


def build_workflow_graph(checkpointer=None, session_factory=SessionLocal):
    """Construit et compile le StateGraph complet (10 agents + HITL)."""
    builder = StateGraph(PostState)

    builder.add_node("business_understanding", _run_with_audit("business_understanding", business_understanding, session_factory))
    builder.add_node("research", _run_with_audit("research", research, session_factory))
    builder.add_node("strategy", _run_with_audit("strategy", strategy, session_factory))
    builder.add_node("content_generation", _run_with_audit("content_generation", content_generation, session_factory))
    builder.add_node("visual_generation", _run_with_audit("visual_generation", visual_generation, session_factory))
    builder.add_node("seo_optimization", _run_with_audit("seo_optimization", seo_optimization, session_factory))
    builder.add_node("quality_control", _run_with_audit("quality_control", quality_control, session_factory))
    builder.add_node("human_approval", human_approval)
    builder.add_node("publishing", _run_with_audit("publishing", publishing, session_factory))
    builder.add_node("analytics", _run_with_audit("analytics", analytics, session_factory))
    builder.add_node("learning", _run_with_audit("learning", learning, session_factory))

    builder.add_conditional_edges(
        START,
        _route_entry,
        {
            "business_understanding": "business_understanding",
            "research": "research",
            "strategy": "strategy",
            "content_generation": "content_generation",
        },
    )
    builder.add_edge("business_understanding", "research")
    builder.add_edge("research", "strategy")
    builder.add_edge("strategy", "content_generation")
    builder.add_edge("content_generation", "visual_generation")
    builder.add_edge("visual_generation", "seo_optimization")
    builder.add_edge("seo_optimization", "quality_control")

    builder.add_conditional_edges(
        "quality_control",
        _route_after_quality,
        {
            "content_generation": "content_generation",
            "visual_generation": "visual_generation",
            "human_approval": "human_approval",
        },
    )

    builder.add_conditional_edges(
        "human_approval",
        _route_after_human,
        {
            "publishing": "publishing",
            "content_generation": "content_generation",
            "visual_generation": "visual_generation",
            END: END,
        },
    )

    builder.add_edge("publishing", "analytics")
    builder.add_edge("analytics", "learning")
    builder.add_edge("learning", END)

    saver = checkpointer or SQLAlchemyCheckpointer(session_factory=session_factory)
    return builder.compile(checkpointer=saver)


def start_workflow(thread_id: str, initial_state: PostState, checkpointer=None, session_factory=SessionLocal) -> dict:
    """Lance le workflow jusqu'au point d'interruption HITL (ou fin)."""
    graph = build_workflow_graph(checkpointer=checkpointer, session_factory=session_factory)
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(initial_state, config=config)
    snapshot = graph.get_state(config)
    return {
        "thread_id": thread_id,
        "state": result,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or ()),
    }


def resume_workflow(thread_id: str, resume_payload: dict, checkpointer=None, session_factory=SessionLocal) -> dict:
    """Reprend un workflow interrompu apres une decision humaine (Approve/Edit/Revision/Reject)."""
    graph = build_workflow_graph(checkpointer=checkpointer, session_factory=session_factory)
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(Command(resume=resume_payload), config=config)
    snapshot = graph.get_state(config)
    return {
        "thread_id": thread_id,
        "state": result,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or ()),
    }

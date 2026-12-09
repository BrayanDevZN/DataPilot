"""Authenticated HTTP routes for the DataPilot AI agents."""

import json
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from script.backend.exceptions import CacheOperationError
from script.backend.dependencies import AgentsDep, AsideDep, CacheDep, CurrentUser
from script.backend.ingestion.module import FileReader
from script.backend.handles.owned import owned_data_source
from script.backend.logs import logger
from script.backend.repository.cache.manage import CacheManager
from script.backend.schema.module import (
    AgentTextResponse,
    ChatAgentRequest,
    ChatIntentAgentRequest,
    DashboardAgentResponse,
    DashboardAnalysisRequest,
    DashboardAnalysisResponse,
    DashboardGeneralAgentRequest,
    DashboardMultiGeneralAgentRequest,
    DashboardMultiSpecificAgentRequest,
    DashboardPlannerAgentRequest,
    DashboardSpecificAgentRequest,
    DataAgentRequest,
    MultiAnalysisAgentRequest,
)

router = APIRouter(prefix="/agents", tags=["agents"])

CONTEXT_TTL = 30 * 60


def _history(messages) -> list[dict[str, Any]]:
    return [message.model_dump() for message in messages]


def _context_key(analysis_id: UUID | str) -> str:
    return f"dashboard_analysis:{analysis_id}"


async def _save_context(cache: CacheManager, context: dict[str, Any]) -> UUID:
    """Keeps what the dashboard agent built, so the user can talk about it for CONTEXT_TTL seconds."""
    analysis_id = uuid4()
    try:
        await cache.operations.set_key(
            _context_key(analysis_id), json.dumps(context, ensure_ascii=False, default=str), ex=CONTEXT_TTL
        )
    except CacheOperationError as error:
        logger.error("The dashboard context could not be saved")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="The dashboard context could not be saved"
        ) from error
    return analysis_id


async def _load_context(cache: CacheManager, analysis_id: UUID, user_id: int) -> dict[str, Any] | None:
    """The saved context, or None when it expired, is corrupted or belongs to another user."""
    try:
        raw = await cache.operations.get_key(_context_key(analysis_id))
    except CacheOperationError as error:
        logger.error("The dashboard context could not be read")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="The dashboard context could not be read"
        ) from error

    if raw is None:
        logger.info("Dashboard context not found or expired")
        return None
    try:
        context = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        logger.error("Dashboard context is corrupted")
        return None
    if not isinstance(context, dict) or context.get("user_id") != user_id:
        logger.warning("Dashboard context belongs to another user")
        return None
    return context


@router.post("/chat", response_model=AgentTextResponse)
async def run_chat_agent(data: ChatAgentRequest, _current_user: CurrentUser, agents: AgentsDep):
    return {"output": await agents.chat(data.question, _history(data.history), data.images)}


@router.post("/chat-intent", response_model=AgentTextResponse)
async def run_chat_intent_agent(data: ChatIntentAgentRequest, _current_user: CurrentUser, agents: AgentsDep):
    return {"output": await agents.intent(data.question, _history(data.history))}


@router.post("/analysis", response_model=DashboardAnalysisResponse)
async def run_analysis_agent(
    data: DashboardAnalysisRequest, current_user: CurrentUser, agents: AgentsDep, cache: CacheDep
):
    context = await _load_context(cache, data.analysis_id, current_user["user_id"])
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard analysis context not found or expired"
        )

    output = await agents.analysis(context, data.question, _history(data.history))
    return {"analysis_id": data.analysis_id, "output": output}


@router.post("/multi-analysis", response_model=AgentTextResponse)
async def run_multi_analysis_agent(data: MultiAnalysisAgentRequest, _current_user: CurrentUser, agents: AgentsDep):
    output = await agents.multi_analysis(data.question, data.charts, data.interpretation, _history(data.history))
    return {"output": output}


async def _source_rows(aside: AsideDep, data_source_id: int, user_id: int) -> list[dict[str, Any]]:
    source = await owned_data_source(aside, data_source_id, user_id)
    rows = source.get("file_data")
    if not isinstance(rows, list) or not rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Data source does not contain analyzable data"
        )
    return rows


@router.post("/data", response_model=AgentTextResponse)
async def run_data_agent(data: DataAgentRequest, current_user: CurrentUser, agents: AgentsDep, aside: AsideDep):
    rows = await _source_rows(aside, data.data_source_id, current_user["user_id"])
    return {"output": await agents.data(rows, data.question, _history(data.history))}


@router.post("/dashboard", response_model=DashboardAgentResponse)
async def run_dashboard_agent(
    current_user: CurrentUser,
    agents: AgentsDep,
    aside: AsideDep,
    cache: CacheDep,
    prompt: Annotated[str | None, Form(max_length=20_000)] = None,
    data_source_id: Annotated[int | None, Form(gt=0)] = None,
    file: Annotated[UploadFile | None, File()] = None,
):
    if (file is None) == (data_source_id is None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Provide exactly one of file or data_source_id"
        )
    if file is not None:
        try:
            content = await file.read()
        finally:
            await file.close()
        rows = (await FileReader().read(file.filename or "dataset", content)).rows
    else:
        rows = await _source_rows(aside, data_source_id, current_user["user_id"])
    result = await agents.dashboard(rows, prompt)
    analysis_id = await _save_context(cache, {"user_id": current_user["user_id"], **result})

    return {
        "analysis_id": analysis_id,
        "user_order": result["user_order"],
        "charts": result["charts"],
        "engine": result["engine"],
        "analysis_expires_in": CONTEXT_TTL,
    }


@router.post("/dashboard-planner", response_model=AgentTextResponse)
async def run_dashboard_planner_agent(
    data: DashboardPlannerAgentRequest, _current_user: CurrentUser, agents: AgentsDep
):
    return {"output": await agents.planner_agent.run(data.user_prompt, data.dataset_schema)}


@router.post("/dashboard-general", response_model=AgentTextResponse)
async def run_dashboard_general_agent(
    data: DashboardGeneralAgentRequest, _current_user: CurrentUser, agents: AgentsDep
):
    output = await agents.general_agent.run(plan=data.plan, schema=data.dataset_schema, metrics=data.metrics)
    return {"output": output}


@router.post("/dashboard-specific", response_model=AgentTextResponse)
async def run_dashboard_specific_agent(
    data: DashboardSpecificAgentRequest, _current_user: CurrentUser, agents: AgentsDep
):
    output = await agents.specific_agent.run(
        user_prompt=data.user_prompt, plan=data.plan, schema=data.dataset_schema, metrics=data.metrics
    )
    return {"output": output}


@router.post("/dashboard-multi-general", response_model=AgentTextResponse)
async def run_dashboard_multi_general_agent(
    data: DashboardMultiGeneralAgentRequest, _current_user: CurrentUser, agents: AgentsDep
):
    output = await agents.multi_general_agent.run(plan=data.plan, schema=data.dataset_schema, charts=data.charts)
    return {"output": output}


@router.post("/dashboard-multi-specific", response_model=AgentTextResponse)
async def run_dashboard_multi_specific_agent(
    data: DashboardMultiSpecificAgentRequest, _current_user: CurrentUser, agents: AgentsDep
):
    output = await agents.multi_specific_agent.run(
        user_prompt=data.user_prompt, plan=data.plan, schema=data.dataset_schema, charts=data.charts
    )
    return {"output": output}

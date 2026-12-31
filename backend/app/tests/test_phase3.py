"""Phase 3 tests: planner schemas, LLM provider, repair loop, versioning, and approval gate."""

import json
from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.routes.plans import get_llm_provider_factory
from app.core.config import Settings
from app.core.enums import EventType, SessionStatus
from app.core.errors import ConflictError, ServiceUnavailableError, ValidationAppError
from app.db.base import Base
from app.db.models import ResearchPlan, ResearchSession
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.prompts.planner import PLANNER_PROMPT_VERSION
from app.providers.llm import GeminiLLMProvider, LLMProvider, LLMResponse
from app.schemas.plan import GeneratedPlanSchema
from app.services.event_publisher import list_session_events
from app.services.planner import generate_plan_draft
from app.services.state_machine import claim_workflow_run


class _StubLLMProvider(LLMProvider):
    """Deterministic test double returning queued JSON responses."""

    def __init__(self, responses: list[str], model: str = "gemini-test-model") -> None:
        self._responses = list(responses)
        self._model = model
        self.calls: list[dict[str, Any]] = []

    @property
    def model_name(self) -> str:
        return self._model

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "json_schema": json_schema,
                "temperature": temperature,
            }
        )
        return LLMResponse(text=self._responses.pop(0), model_name=self._model)


def _valid_plan_dict(count: int = 3) -> dict[str, Any]:
    return {
        "research_question": (
            "When is RAG preferable to fine-tuning for enterprise question answering?"
        ),
        "scope_assumptions": ["Prioritize empirical benchmarks from 2021 onward."],
        "ambiguities": ["Enterprise QA latency SLAs vary across deployments."],
        "comparison_dimensions": ["Knowledge freshness", "Cost", "Accuracy"],
        "sub_questions": [
            {
                "question": f"How does approach factor {i} affect enterprise QA accuracy?",
                "search_queries": [f"RAG vs fine-tuning enterprise QA factor {i}"],
                "source_types": ["academic", "web"],
                "inclusion_criteria": ["Empirical evaluation"],
                "exclusion_criteria": ["Pure marketing posts"],
            }
            for i in range(1, count + 1)
        ],
    }


async def _make_sqlite_app(llm_provider: LLMProvider | None = None):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    app = create_app(
        Settings(_env_file=None, app_env="test", gemini_api_key=None),
        manager=DatabaseManager(),
    )

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as db_session:
            yield db_session

    app.dependency_overrides[get_db_session] = _override_db
    if llm_provider is not None:
        app.dependency_overrides[get_llm_provider_factory] = lambda: (lambda: llm_provider)
    return app, factory, engine


# --- Schema Bounds ---


def test_plan_schema_enforces_3_to_8_sub_questions_and_no_duplicates() -> None:
    with pytest.raises(ValidationError):
        GeneratedPlanSchema.model_validate(_valid_plan_dict(count=2))
    with pytest.raises(ValidationError):
        GeneratedPlanSchema.model_validate(_valid_plan_dict(count=9))

    dup = _valid_plan_dict(count=3)
    dup["sub_questions"][1]["question"] = dup["sub_questions"][0]["question"]
    with pytest.raises(ValidationError, match="duplicated"):
        GeneratedPlanSchema.model_validate(dup)

    valid_8 = GeneratedPlanSchema.model_validate(_valid_plan_dict(count=8))
    assert len(valid_8.sub_questions) == 8


# --- Bounded Repair Attempt ---


async def test_generate_plan_draft_repairs_once_on_malformed_output() -> None:
    stub = _StubLLMProvider(
        responses=[
            "{not valid json",
            f"```json\n{json.dumps(_valid_plan_dict(count=3))}\n```",
        ]
    )
    draft, model_name = await generate_plan_draft(
        research_question="When is RAG preferable to fine-tuning?",
        scope_config={"source_types": ["academic"]},
        llm_provider=stub,
    )
    assert len(draft.sub_questions) == 3
    assert model_name == "gemini-test-model"
    assert len(stub.calls) == 2
    assert "<research_question>" in stub.calls[0]["user_prompt"]
    assert "<validation_error>" in stub.calls[1]["user_prompt"]


async def test_generate_plan_draft_stops_after_one_repair_attempt() -> None:
    stub = _StubLLMProvider(
        responses=[
            json.dumps(_valid_plan_dict(count=2)),
            json.dumps(_valid_plan_dict(count=1)),
        ]
    )
    with pytest.raises(ValidationAppError) as exc:
        await generate_plan_draft(
            research_question="When is RAG preferable to fine-tuning?",
            scope_config={},
            llm_provider=stub,
        )
    assert exc.value.code == "invalid_generated_plan"
    assert len(stub.calls) == 2


# --- Gemini Provider Adapter ---


async def test_gemini_provider_uses_header_auth_schema_and_hides_key_on_error() -> None:
    captured: dict[str, Any] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key_header"] = request.headers.get("x-goog-api-key")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(_valid_plan_dict(3))}]}}
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        provider = GeminiLLMProvider(
            api_key="sk-secret-do-not-leak",
            model="gemini-2.5-flash",
            client=client,
        )
        res = await provider.generate_json(
            system_prompt="plan",
            user_prompt="question",
            json_schema=GeneratedPlanSchema.model_json_schema(),
        )

    assert "sk-secret-do-not-leak" not in captured["url"]
    assert captured["api_key_header"] == "sk-secret-do-not-leak"
    gen_cfg = captured["body"]["generationConfig"]
    assert gen_cfg["responseMimeType"] == "application/json"
    assert "responseJsonSchema" in gen_cfg
    assert "title" not in gen_cfg["responseJsonSchema"]
    assert res.model_name == "gemini-2.5-flash"

    # Error path must not leak API key.
    def _error_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="internal failure sk-secret-do-not-leak")

    async with httpx.AsyncClient(transport=httpx.MockTransport(_error_handler)) as client:
        provider = GeminiLLMProvider(
            api_key="sk-secret-do-not-leak",
            model="gemini-2.5-flash",
            client=client,
        )
        with pytest.raises(ServiceUnavailableError) as exc:
            await provider.generate_json(system_prompt="s", user_prompt="u")
        assert "sk-secret-do-not-leak" not in exc.value.message


# --- End-to-End Plan API: Generate -> Edit/Version -> Approve Gate ---


async def test_plan_api_lifecycle_versioning_and_approval_gate() -> None:
    stub = _StubLLMProvider(responses=[json.dumps(_valid_plan_dict(count=3))])
    app, factory, engine = await _make_sqlite_app(llm_provider=stub)
    try:
        with TestClient(app) as client:
            sess_resp = client.post(
                "/api/v1/sessions",
                json={
                    "research_question": (
                        "When is RAG preferable to fine-tuning for enterprise question answering?"
                    )
                },
            )
            assert sess_resp.status_code == 201
            session_id = sess_resp.json()["id"]

            # Approve before plan exists -> 409
            premature = client.post(f"/api/v1/sessions/{session_id}/approve-plan")
            assert premature.status_code == 409

            # First GET generates & persists plan v1
            plan_resp = client.get(f"/api/v1/sessions/{session_id}/plan")
            assert plan_resp.status_code == 200
            plan_v1 = plan_resp.json()
            assert plan_v1["version"] == 1
            assert plan_v1["model_name"] == "gemini-test-model"
            assert plan_v1["prompt_version"] == PLANNER_PROMPT_VERSION
            assert plan_v1["approved_at"] is None
            assert len(plan_v1["sub_questions"]) == 3

            # Second GET returns persisted v1 without calling LLM again
            plan_resp_again = client.get(f"/api/v1/sessions/{session_id}/plan")
            assert plan_resp_again.status_code == 200
            assert plan_resp_again.json()["id"] == plan_v1["id"]
            assert len(stub.calls) == 1

            # Session moved to awaiting_approval
            sess_after_plan = client.get(f"/api/v1/sessions/{session_id}").json()
            assert sess_after_plan["status"] == "awaiting_approval"

            # Reject invalid edit (fewer than 3 sub-questions)
            invalid_edit = client.put(
                f"/api/v1/sessions/{session_id}/plan",
                json={
                    "sub_questions": [
                        {
                            "question": "Only one valid sub-question provided here?",
                            "search_queries": ["rag enterprise"],
                        }
                    ]
                },
            )
            assert invalid_edit.status_code == 422

            # Valid edit creates version 2 while preserving version 1 in DB
            edited_payload = _valid_plan_dict(count=4)
            edit_resp = client.put(
                f"/api/v1/sessions/{session_id}/plan",
                json={
                    "scope_assumptions": edited_payload["scope_assumptions"],
                    "ambiguities": edited_payload["ambiguities"],
                    "comparison_dimensions": edited_payload["comparison_dimensions"],
                    "sub_questions": edited_payload["sub_questions"],
                },
            )
            assert edit_resp.status_code == 200
            plan_v2 = edit_resp.json()
            assert plan_v2["version"] == 2
            assert len(plan_v2["sub_questions"]) == 4

            # Stale expected_version -> 409
            stale = client.post(
                f"/api/v1/sessions/{session_id}/approve-plan",
                json={"expected_version": 1},
            )
            assert stale.status_code == 409
            assert stale.json()["error"]["code"] == "plan_version_conflict"

            # Approve latest version -> 200, sets approved_at, transitions to searching
            approved_resp = client.post(
                f"/api/v1/sessions/{session_id}/approve-plan",
                json={"expected_version": 2},
            )
            assert approved_resp.status_code == 200
            approved = approved_resp.json()
            assert approved["plan"]["version"] == 2
            assert approved["plan"]["approved_at"] is not None
            assert approved["session"]["status"] == "searching"
            assert approved["run_id"]

            # Duplicate approval -> 409
            dup_approve = client.post(f"/api/v1/sessions/{session_id}/approve-plan")
            assert dup_approve.status_code == 409
            assert dup_approve.json()["error"]["code"] == "workflow_already_started"

            # Edits blocked after approval -> 409
            edit_after = client.put(
                f"/api/v1/sessions/{session_id}/plan",
                json={"sub_questions": edited_payload["sub_questions"]},
            )
            assert edit_after.status_code == 409
            assert edit_after.json()["error"]["code"] == "plan_not_editable"

            # Unknown session -> 404
            assert client.get(f"/api/v1/sessions/{uuid4()}/plan").status_code == 404

        # Verify both plan versions and ordered events persist in DB
        async with factory() as db:
            plans = (
                await db.execute(
                    select(ResearchPlan)
                    .where(ResearchPlan.session_id == UUID(session_id))
                    .order_by(ResearchPlan.version.asc())
                )
            ).scalars().all()
            assert [p.version for p in plans] == [1, 2]
            assert plans[0].approved_at is None
            assert plans[1].approved_at is not None

            events = await list_session_events(db, session_id=UUID(session_id))
            assert [e.event_type for e in events] == [
                EventType.SESSION_CREATED,
                EventType.PLAN_GENERATED,
                EventType.PLAN_APPROVED,
            ]
    finally:
        await engine.dispose()


async def test_missing_api_key_leaves_session_in_draft_and_rejects_unapproved_search() -> None:
    app, _factory, engine = await _make_sqlite_app(llm_provider=None)
    try:
        with TestClient(app) as client:
            sess_resp = client.post(
                "/api/v1/sessions",
                json={"research_question": "What trade-offs distinguish RAG from fine-tuning?"},
            )
            session_id = sess_resp.json()["id"]

            plan_resp = client.get(f"/api/v1/sessions/{session_id}/plan")
            assert plan_resp.status_code == 503
            assert plan_resp.json()["error"]["code"] == "llm_not_configured"

            sess_now = client.get(f"/api/v1/sessions/{session_id}").json()
            assert sess_now["status"] == "draft"
    finally:
        await engine.dispose()

    # Search cannot start directly on draft session.
    draft_session = ResearchSession(
        research_question="Draft question?",
        status=SessionStatus.DRAFT,
        scope_config={},
    )
    with pytest.raises(ConflictError) as exc:
        claim_workflow_run(draft_session)
    assert exc.value.code == "plan_not_approved"

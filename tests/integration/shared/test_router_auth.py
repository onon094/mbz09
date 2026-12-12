from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI

from api.dependencies import get_current_identity, get_current_user
from api.main import create_app
from api.routes.business import BUSINESS_ROUTERS
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.security.identity import issue_visitor_token
from shared.infrastructure.security.tokens import TokenService

KEY = "testing-0123456789-ABCDEFGHIJKLMN"


def test_all_empty_routers_registered_once_and_module_app():
    from shared.infrastructure.web.dependencies import get_current_identity as shared_identity

    assert get_current_identity is shared_identity
    app = create_app(Settings(_env_file=None))
    assert set(BUSINESS_ROUTERS) == {"practice", "sales", "teaching", "analytics", "admin"}
    assert [r.prefix for r in BUSINESS_ROUTERS.values()] == [
        "/practice",
        "/sales",
        "/teaching",
        "/analytics",
        "/admin",
    ]
    operations = [
        (route.path, method)
        for route in app.routes
        if hasattr(route, "methods")
        for method in route.methods
    ]
    assert len(operations) == len(set(operations))
    assert app.openapi()
    for name, router in BUSINESS_ROUTERS.items():
        test = FastAPI()
        test.include_router(router, prefix="/api/v1")
        assert test.openapi()
        assert create_app(Settings(_env_file=None), module=name).openapi()


async def test_identity_denies_missing_invalid_disabled_and_foreign_user():
    settings = Settings(
        _env_file=None, database_url="sqlite+aiosqlite:///:memory:", jwt_secret_key=KEY
    )
    app = create_app(settings)

    @app.get("/identity")
    async def identity(principal: Annotated[object, Depends(get_current_identity)]):
        return {"user_id": principal.user_id, "visitor_id": principal.visitor_id}

    @app.get("/user-only")
    async def user_only(principal: Annotated[object, Depends(get_current_user)]):
        return {"user_id": principal.user_id}

    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as c:
            await c.run_sync(Base.metadata.create_all)
        async with app.state.session_factory() as s, transaction(s):
            user = SysUser(username="user")
            disabled = SysUser(username="disabled", status="disabled")
            s.add_all([user, disabled])
            await s.flush()
        tokens = TokenService(settings)
        visitor_id, visitor_token = issue_visitor_token(settings)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            assert (await client.get("/identity")).status_code == 401
            for token in (
                "bad",
                tokens.issue(str(uuid4())),
                tokens.issue(disabled.user_id),
                tokens.issue("not-local-uuid"),
                tokens.issue(str(uuid4()), claims={"identity_type": "unknown"}),
            ):
                assert (
                    await client.get("/identity", headers={"Authorization": "Bearer " + token})
                ).status_code == 401
            assert (
                await client.get(
                    "/identity", headers={"Authorization": "Bearer " + tokens.issue(user.user_id)}
                )
            ).json()["user_id"] == user.user_id
            assert (
                await client.get("/identity", headers={"Authorization": "Bearer " + visitor_token})
            ).json()["visitor_id"] == visitor_id
            assert (
                await client.get("/user-only", headers={"Authorization": "Bearer " + visitor_token})
            ).status_code == 401
            assert (
                await client.get(
                    "/user-only", headers={"Authorization": "Bearer " + tokens.issue(user.user_id)}
                )
            ).status_code == 200


async def test_explicit_registration_exposes_only_selected_module():
    # 仅测试时挂探针，不向生产 Router 增加虚构业务端点。
    original = {name: list(router.routes) for name, router in BUSINESS_ROUTERS.items()}
    try:

        async def probe():
            return {"status": "ok"}

        for name, router in BUSINESS_ROUTERS.items():
            router.add_api_route(
                "/probe", probe, name=f"{name}_probe", operation_id=f"{name}_probe"
            )
        for selected in (None, *BUSINESS_ROUTERS):
            app = create_app(Settings(_env_file=None), module=selected)
            paths = app.openapi()["paths"]
            business = {
                f"/api/v1/{name}/probe"
                for name in BUSINESS_ROUTERS
                if selected is None or name == selected
            }
            assert business <= paths.keys()
            assert not any("/api/v1/api/v1" in path for path in paths)
            operations = [
                v["operationId"]
                for p in paths.values()
                for v in p.values()
                if isinstance(v, dict) and "operationId" in v
            ]
            assert len(operations) == len(set(operations))
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url="http://test"
            ) as client:
                for name in BUSINESS_ROUTERS:
                    response = await client.get(f"/api/v1/{name}/probe")
                    assert response.status_code == (
                        200 if selected is None or name == selected else 404
                    )
    finally:
        for name, router in BUSINESS_ROUTERS.items():
            router.routes[:] = original[name]

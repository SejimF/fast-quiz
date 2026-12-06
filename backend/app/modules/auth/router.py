from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.core.rate_limit import require_rate_limit_storage
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import AuthResponse, IssuedSession, LoginRequest, RegisterRequest
from app.modules.auth.service import AuthService, get_auth_service
from app.modules.realtime.schemas import RealtimeToken
from app.modules.realtime.service import Realtime

REFRESH_COOKIE = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"

router = APIRouter(prefix="/auth", tags=["auth"])

Service = Annotated[AuthService, Depends(get_auth_service)]
FailClosed = Depends(require_rate_limit_storage)
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _set_refresh_cookie(response: Response, service: AuthService, token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=int(service.refresh_ttl.total_seconds()),
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=True,
        samesite="lax",
    )


def _respond(response: Response, service: AuthService, issued: IssuedSession) -> AuthResponse:
    _set_refresh_cookie(response, service, issued.refresh_token)
    return issued.response


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[FailClosed])
async def register(body: RegisterRequest, response: Response, service: Service) -> AuthResponse:
    return _respond(response, service, await service.register(body))


@router.post("/login", dependencies=[FailClosed])
async def login(body: LoginRequest, response: Response, service: Service) -> AuthResponse:
    return _respond(response, service, await service.login(body))


@router.post("/refresh")
async def refresh(
    response: Response, service: Service, token: RefreshCookie = None
) -> AuthResponse:
    return _respond(response, service, await service.refresh(token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(service: Service, token: RefreshCookie = None) -> Response:
    await service.logout(token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, httponly=True, secure=True, samesite="lax"
    )
    return response


@router.get("/centrifugo-token")
async def centrifugo_token(user: CurrentUser, realtime: Realtime) -> RealtimeToken:
    """Centrifugo connection JWT (sub = user id, 10 min); the client refreshes it via getToken."""
    return RealtimeToken(token=realtime.connection_token(user.id))

"""Public routes that email a verification code: create account, change password and two-factor login."""

from fastapi import APIRouter, HTTPException, Request, Response, status

from script.backend.codes import CODE_TTL, VerificationCodes
from script.backend.dependencies import AsideDep, CodesDep, CurrentUser, SenderDep, SessionsDep
from script.backend.exceptions import SenderError
from script.backend.schema.module import ChangePasswordEmailRequest, CreateAccountEmailRequest, SenderResponse

router = APIRouter(prefix="/sender", tags=["sender"])


async def _issue_and_send(codes: VerificationCodes, kind: str, email: str, send) -> dict[str, object]:
    code = await codes.issue(kind, email)
    try:
        await send(email, code)
    except SenderError:
        await codes.delete(kind, email)  # a code nobody received must not stay valid
        raise
    return {"sent": True, "type": kind, "email": email, "expires_in": CODE_TTL}


@router.post("/create-account", response_model=SenderResponse, status_code=status.HTTP_202_ACCEPTED)
async def send_create_account_email(data: CreateAccountEmailRequest, aside: AsideDep, codes: CodesDep, sender: SenderDep):
    email = str(data.email).strip().lower()
    if await aside.get_user_by_email(email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered. If you signed up with Google, use Continue with Google to log in.",
        )
    return await _issue_and_send(codes, "create_account", email, sender.create_account)


@router.post("/change-password", response_model=SenderResponse, status_code=status.HTTP_202_ACCEPTED)
async def send_change_password_email(data: ChangePasswordEmailRequest, aside: AsideDep, codes: CodesDep, sender: SenderDep):
    email = str(data.email).strip().lower()
    if await aside.get_user_by_email(email) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return await _issue_and_send(codes, "change_password", email, sender.change_password)


@router.post("/auth2", response_model=SenderResponse, status_code=status.HTTP_202_ACCEPTED)
async def send_auth2_email(request: Request, response: Response, codes: CodesDep, sender: SenderDep, sessions: SessionsDep):
    try:
        email = sessions.read_auth2(request).strip().lower()
    except HTTPException:
        sessions.clear_auth2(response)
        raise
    result = await _issue_and_send(codes, "auth2", email, sender.auth2)
    sessions.clear_auth2(response)
    return result


@router.post("/delete-account", response_model=SenderResponse, status_code=status.HTTP_202_ACCEPTED)
async def send_delete_account_email(current_user: CurrentUser, codes: CodesDep, sender: SenderDep):
    """Emails the code that confirms deleting the account of the person logged in."""
    return await _issue_and_send(codes, "delete_account", current_user["email"], sender.delete_account)

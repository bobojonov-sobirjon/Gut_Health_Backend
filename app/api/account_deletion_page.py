"""Public account-deletion page for Google Play. No diary fields."""

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse
from pydantic import EmailStr, TypeAdapter, ValidationError

from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.services.auth_service import delete_account_by_email_code, send_account_deletion_code

router = APIRouter(include_in_schema=False)

_email_adapter = TypeAdapter(EmailStr)


def _page(
    *,
    email: str = "",
    step: str = "email",
    notice: str = "",
    error: str = "",
) -> HTMLResponse:
    safe_email = (
        email.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace('"', "&quot;")
    )
    message = ""
    if error:
        message = f'<p class="error">{_escape(error)}</p>'
    elif notice:
        message = f'<p class="notice">{_escape(notice)}</p>'
    if step == "code":
        form = f"""
        <form method="post" action="/api/v1/delete-account/confirm">
          <input type="hidden" name="email" value="{safe_email}">
          <label>Email</label>
          <p class="email">{safe_email}</p>
          <label for="code">Code from the email</label>
          <input id="code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required>
          <button type="submit">Delete account</button>
        </form>
        """
    else:
        form = f"""
        <form method="post" action="/api/v1/delete-account/send">
          <label for="email">Email on the account</label>
          <input id="email" name="email" type="email" autocomplete="email" value="{safe_email}" required>
          <button type="submit">Send deletion code</button>
        </form>
        """
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Delete your GutDaily account</title>
  <style>
    body {{ margin: 0; background: #FFF8EC; color: #20251F; font-family: Georgia, "Times New Roman", serif; }}
    main {{ max-width: 420px; margin: 0 auto; padding: 40px 20px 64px; }}
    h1 {{ font-size: 32px; line-height: 1.15; margin: 0 0 12px; }}
    p {{ line-height: 1.45; }}
    .muted {{ color: #77766E; }}
    form {{ background: #FFFDF7; border: 1px solid #EFE5D4; border-radius: 20px; padding: 20px; }}
    label {{ display: block; font-size: 14px; margin-bottom: 6px; }}
    input {{ width: 100%; box-sizing: border-box; border: 1px solid #EFE5D4; background: #fff; border-radius: 12px; padding: 12px; font-size: 16px; }}
    button {{ margin-top: 16px; width: 100%; border: 0; border-radius: 14px; background: #246640; color: white; padding: 14px; font-size: 16px; }}
    .notice {{ background: #DDEED8; border-radius: 12px; padding: 12px; }}
    .error {{ background: #F8E4D8; border-radius: 12px; padding: 12px; }}
    .email {{ font-weight: 700; margin-top: 0; }}
  </style>
</head>
<body>
  <main>
    <h1>Delete your GutDaily account</h1>
    <p class="muted">This page works without the app. A code is sent to the account email. Confirming it deletes the profile, diary, reports, and device records on the server. This cannot be undone. GutDaily does not diagnose or treat medical conditions.</p>
    {message}
    {form}
  </main>
</body>
</html>"""
    return HTMLResponse(html)


def _escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _clean_email(raw: str) -> str:
    try:
        return str(_email_adapter.validate_python(raw.strip().lower()))
    except ValidationError as exc:
        raise AppError(400, "Enter the email address on the account", "invalid_email") from exc


@router.get("/delete-account")
async def deletion_form() -> HTMLResponse:
    return _page()


@router.post("/delete-account/send")
async def deletion_send(session: DbSession, email: str = Form()) -> HTMLResponse:
    try:
        cleaned = _clean_email(email)
        await send_account_deletion_code(session, cleaned)
    except AppError as exc:
        return _page(email=email.strip(), error=exc.detail if isinstance(exc.detail, str) else "Try again.")
    return _page(
        email=cleaned,
        step="code",
        notice="If an account exists for this email, we sent a 6-digit code. It expires soon.",
    )


@router.post("/delete-account/confirm")
async def deletion_confirm(
    session: DbSession,
    email: str = Form(),
    code: str = Form(),
) -> HTMLResponse:
    try:
        cleaned = _clean_email(email)
    except AppError as exc:
        return _page(error=exc.detail if isinstance(exc.detail, str) else "Enter a valid email.")
    digits = "".join(character for character in code if character.isdigit())
    if len(digits) != 6:
        return _page(email=cleaned, step="code", error="Enter the 6-digit code from the email.")
    try:
        await delete_account_by_email_code(session, cleaned, digits)
    except AppError as exc:
        return _page(
            email=cleaned,
            step="code",
            error=exc.detail if isinstance(exc.detail, str) else "Could not delete the account.",
        )
    return _page(
        notice="If an account existed for that email, it has been deleted, including the diary, reports, and device records.",
    )

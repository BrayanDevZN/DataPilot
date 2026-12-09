"""Sends the verification emails through Gmail SMTP; each method is one template."""

import asyncio

import yagmail

from script.backend.exceptions import SenderError
from script.backend.logs import logger
from script.backend.sender.templates.file import get_templates

CODE_LENGTH = 6


class Sender:
    def __init__(self, user: str | None, password: str | None, timeout: int = 30) -> None:
        if not (user or "").strip() or not (password or "").strip():
            logger.error("The sender needs an email user and password")
            raise SenderError("set up the sender", "the email user and password are required")
        self.templates = get_templates()
        # yagmail only opens the connection when the first email goes out.
        self.client = yagmail.SMTP(user.strip(), password, timeout=timeout)
        logger.info("Sender ready")

    async def create_account(self, email: str, code: str) -> None:
        await self._send(email, code, "create_account", "Código de verificação para criação de conta")

    async def change_password(self, email: str, code: str) -> None:
        await self._send(email, code, "change_password", "Código de verificação para alterar senha")

    async def delete_account(self, email: str, code: str) -> None:
        await self._send(email, code, "delete_account", "Código de verificação para excluir conta")

    async def auth2(self, email: str, code: str) -> None:
        await self._send(email, code, "auth2", "Código de autenticação em duas etapas")

    async def _send(self, email: str, code: str, template: str, subject: str) -> None:
        if not str(email).strip():
            logger.error("Failed to send the email (no recipient)")
            raise SenderError("send the email", "the recipient is required")
        if not (isinstance(code, str) and len(code) == CODE_LENGTH and code.isascii() and code.isdigit()):
            logger.error("Failed to send the email (invalid code)")
            raise SenderError("send the email", f"the code must have {CODE_LENGTH} digits")

        contents = self.templates[template].replace("{{code}}", code)
        try:
            await asyncio.to_thread(self.client.send, to=email.strip(), subject=subject, contents=contents)
        except Exception as error:
            self.client.close()  # the next email opens a new connection
            logger.error(f"Failed to send the '{template}' email ({type(error).__name__})")
            raise SenderError("send the email", "the email server did not accept it") from error
        logger.info(f"Email '{template}' sent")

    async def aclose(self) -> None:
        await asyncio.to_thread(self.client.close)

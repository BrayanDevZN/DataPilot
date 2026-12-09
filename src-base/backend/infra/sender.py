"""Email delivery through Gmail SMTP using yagmail."""

import asyncio

import yagmail

from src.backend.logs.log import logger, log_operation


class Sender:
    @log_operation
    def __init__(
        self,
        user: str | None,
        password: str | None,
        *,
        timeout: int = 30,
        environment: str = "test",
    ) -> None:
        self._user = (user or "").strip()
        self._password = password or ""
        self._timeout = timeout
        self._environment = environment

    @property
    def configured(self) -> bool:
        return bool(self._user and self._password)

    @log_operation
    def _send(self, to: str, subject: str, contents: str) -> None:
        try:
            with yagmail.SMTP(
                self._user,
                self._password,
                timeout=self._timeout,
            ) as client:
                client.send(to=to, subject=subject, contents=contents)
        except Exception as error:
            raise RuntimeError(f"Unable to send email via yagmail: {error}") from error

    @log_operation
    async def send(self, to: str, subject: str, contents: str, *, html: bool = False) -> dict[str, bool]:
        if not to.strip() or not subject.strip() or not contents.strip():
            raise ValueError("Provide recipient, subject and email contents")

        if not self.configured:
            if self._environment == "test":
                logger.warning(
                    "EMAIL_USER/EMAIL_PASSWORD ausentes: envio ignorado em modo de teste"
                )
                return {"sent": True}
            raise ValueError("EMAIL_USER and EMAIL_PASSWORD are required to send email")

        await asyncio.to_thread(self._send, to, subject, contents)

        logger.info("E-mail enviado com sucesso")
        return {"sent": True}

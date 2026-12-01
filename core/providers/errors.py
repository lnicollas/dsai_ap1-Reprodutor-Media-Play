"""Structured errors with fixed messages; remote payloads are never accepted."""

import math

from core.i18n import N_


class ProviderError(Exception):
    code = "provider_error"
    message = N_("Não foi possível concluir a operação do provedor.")
    retryable = False
    http_status = None

    def __init__(self):
        # No caller-supplied message: URLs, payloads and tokens cannot leak here.
        super().__init__(self.message)

    def __repr__(self):
        return f"{type(self).__name__}(code={self.code!r}, retryable={self.retryable!r})"

    def public(self):
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "http_status": self.http_status,
        }


class ConfigError(ProviderError):
    code = "configuration"
    message = N_("A configuração do provedor é inválida ou está incompleta.")


class AuthError(ProviderError):
    code = "authentication"
    message = N_("A autenticação do provedor foi recusada.")
    http_status = 401


class ForbiddenError(ProviderError):
    code = "forbidden"
    message = N_("O provedor não autorizou esta operação.")
    http_status = 403


class NotFoundError(ProviderError):
    code = "not_found"
    message = N_("O item não foi encontrado no provedor.")
    http_status = 404


class RateLimited(ProviderError):
    code = "rate_limited"
    message = N_("O limite de consultas do provedor foi atingido. Tente novamente depois.")
    retryable = True
    http_status = 429

    def __init__(self, *, retry_after=0):
        if (isinstance(retry_after, bool) or not isinstance(retry_after, (int, float))
                or not math.isfinite(retry_after) or retry_after < 0):
            raise ValueError("Invalid retry interval")
        self.retry_after = float(retry_after)
        super().__init__()

    def public(self):
        return {**super().public(), "retry_after": self.retry_after}


class UnavailableError(ProviderError):
    code = "unavailable"
    message = N_("O provedor está indisponível no momento.")
    retryable = True
    http_status = 503


class ProtocolError(ProviderError):
    code = "protocol"
    message = N_("O provedor devolveu uma resposta inválida.")


class LimitError(ProviderError):
    code = "limit"
    message = N_("A operação do provedor excedeu o limite permitido.")


class UnsupportedCapability(ProviderError):
    code = "unsupported"
    message = N_("Esta capacidade não está disponível neste provedor.")


class ReauthRequired(AuthError):
    code = "reauth_required"
    message = N_("Conecte novamente sua conta no provedor.")

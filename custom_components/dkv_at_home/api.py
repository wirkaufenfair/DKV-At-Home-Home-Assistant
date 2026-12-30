"""DKV@Home API client."""

# pyright: reportMissingImports=false, reportMissingModuleSource=false

import base64
import functools
import hashlib
import html
import json
import logging
import re
import secrets
import threading
import time
from datetime import UTC, datetime
from urllib.parse import urlencode

import requests

from .const import (
    BASE_URL,
    CLIENT_ID,
    CONFIRM_INTERVAL_SECONDS,
    CONFIRM_TIMEOUT_SECONDS,
    STOP_APP_TOKEN,
    STOP_URL,
    TOKEN_URL,
    USER_AGENT,
)

AUTH_URL = (
    "https://my.dkv-mobility.com/auth/realms/dkv/"
    "protocol/openid-connect/auth"
)
USERINFO_URL = (
    "https://my.dkv-mobility.com/auth/realms/dkv/"
    "protocol/openid-connect/userinfo"
)

_LOGGER = logging.getLogger(__name__)

REFRESH_LEEWAY_SECONDS = 120


class DkvApiError(Exception):
    """Raised when the DKV API returns an unexpected response."""


class DkvAuthError(DkvApiError):
    """Raised when authentication/authorization is no longer valid."""


class DkvTransientError(DkvApiError):
    """Raised for temporary backend errors (e.g. HTTP 5xx).

    These errors may resolve on their own without user intervention.
    """


class DkvBlockedError(DkvApiError):
    """Raised when the protection service in front of DKV turns us away.

    DKV sits behind Akamai, which answers a request it does not accept with
    HTTP 403 and an "Access Denied" page. That is neither a wrong code nor a
    dead login: the session stays valid, the request just did not get through
    (a blocked address, a bot rule). It must not trigger a new login.
    """


_REFERENCE = re.compile(r"Reference\s*#\s*([\w.]+)")


def _raise_if_blocked(response, *, any_403: bool = False) -> None:
    """Raise ``DkvBlockedError`` for a 403 turned away by the shield.

    The shield's "Access Denied" page is the sure sign. With ``any_403`` every
    403 counts as a block, also one without that page (an empty or JSON
    answer, a changed page, a challenge): treating it as a dead login would
    stop the polling until someone logs in again, and that login runs against
    the same shield. Waiting and asking on slowly is the safe reaction.
    """
    if response.status_code != 403:
        return
    text = html.unescape(response.text or "")
    shield = "Access Denied" in text
    if not shield and not any_403:
        return
    if shield:
        match = _REFERENCE.search(text)
        reference = f" (Referenz {match.group(1)})" if match else ""
        raise DkvBlockedError(
            "DKV weist die Anfrage ab (HTTP 403, Zugriff verweigert durch "
            f"den Schutzdienst vor dem DKV-Server){reference}. Das liegt "
            "nicht am Code oder am Login, sondern an der Adresse oder der "
            "Art der Anfrage."
        )
    raise DkvBlockedError(
        "DKV weist die Anfrage ab (HTTP 403, ohne Seite des Schutzdienstes). "
        "Die Ursache ist unklar, die Integration fragt später erneut."
    )


def describe_shape(value):
    """Describe the structure of an answer: keys and types, never values."""
    if isinstance(value, dict):
        return {key: describe_shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [describe_shape(value[0])] if value else []
    return type(value).__name__


def _locked(method):
    """Run a public client call while holding the client's lock.

    The status poll and a start/stop run in separate executor threads. DKV
    rotates the refresh token, so two threads refreshing at once would send
    the same token twice and the second one gets ``invalid_grant``.
    """

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


class DkvApiClient:
    """Synchronous HTTP client for the DKV@Home at-home API.

    Designed to be called inside ``hass.async_add_executor_job``.
    After any successful call the caller should persist the updated
    ``refresh_token`` and ``access_token`` attributes back to the
    config entry so they survive a HA restart.
    """

    def __init__(
        self,
        refresh_token: str,
        app_token: str,
        client_id: str = CLIENT_ID,
        access_token: str | None = None,
    ) -> None:
        self.refresh_token = refresh_token
        self.app_token = app_token
        self.client_id = client_id
        self.access_token = access_token
        self._lock = threading.RLock()
        self._shapes: dict[str, object] = {}

    @staticmethod
    def _decode_jwt_exp(token: str | None) -> int | None:
        """Decode ``exp`` claim from a JWT without verifying signature."""
        if not token:
            return None

        parts = token.split(".")
        if len(parts) != 3:
            return None

        payload = parts[1]
        payload += "=" * (-len(payload) % 4)

        try:
            decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
            data = json.loads(decoded.decode("utf-8"))
        except (
            ValueError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
        ):
            return None

        exp = data.get("exp")
        if isinstance(exp, int):
            return exp
        return None

    @staticmethod
    def _decode_jwt_claims(token: str | None) -> dict:
        """Decode JWT payload claims without verifying signature."""
        if not token:
            return {}
        parts = token.split(".")
        if len(parts) != 3:
            return {}
        payload = parts[1]
        payload += "=" * (-len(payload) % 4)
        try:
            decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
            return json.loads(decoded.decode("utf-8"))
        except (
            ValueError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
        ):
            return {}

    def _log_token_type(self, token_name: str, token: str | None) -> None:
        """Log the token type (Offline vs regular) for diagnostics."""
        claims = self._decode_jwt_claims(token)
        typ = claims.get("typ", "unknown")
        exp = claims.get("exp")
        _LOGGER.info(
            "%s Typ: %s%s",
            token_name,
            typ,
            (
                ", läuft ab: "
                + datetime.fromtimestamp(
                    exp, tz=UTC
                ).isoformat()
                if isinstance(exp, int)
                else " (kein exp-Claim)"
            ),
        )

    def _log_token_expiry(self, token_name: str, token: str | None) -> None:
        """Log token expiry time in debug mode when JWT exp is available."""
        exp = self._decode_jwt_exp(token)
        if exp is None:
            _LOGGER.debug("%s: keine JWT-exp Angabe erkennbar", token_name)
            return

        expires_at = datetime.fromtimestamp(exp, tz=UTC)
        seconds_left = exp - int(time.time())
        _LOGGER.debug(
            "%s läuft ab um %s (in %ss)",
            token_name,
            expires_at.isoformat(),
            seconds_left,
        )

    def _ensure_access_token(self) -> None:
        """Refresh access token only when missing or close to expiry."""
        if not self.access_token:
            self._refresh()
            return

        exp = self._decode_jwt_exp(self.access_token)
        if exp is None:
            # Unknown token shape: keep current token and avoid forced refresh.
            return

        now = int(time.time())
        if exp - now <= REFRESH_LEEWAY_SECONDS:
            self._refresh()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _refresh(self) -> None:
        """Exchange the refresh token for a new access token (in-place)."""
        r = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "refresh_token": self.refresh_token,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
        if r.status_code != 200:
            _raise_if_blocked(r)
            if r.status_code == 400 and "invalid_grant" in r.text:
                raise DkvAuthError(
                    "DKV-Anmeldung abgelaufen oder ungültig "
                    "(invalid_grant). Bitte Integration neu verbinden."
                )
            raise DkvApiError(
                "Token-Refresh fehlgeschlagen: "
                f"HTTP {r.status_code} – {r.text}"
            )
        self._store_tokens(r)
        _LOGGER.debug("DKV access token erneuert")
        self._log_token_type(
            "refresh_token (nach Refresh)", self.refresh_token
        )
        self._log_token_expiry("access_token", self.access_token)
        self._log_token_expiry("refresh_token", self.refresh_token)

    def _store_tokens(self, response) -> None:
        """Take both tokens from a token endpoint answer."""
        try:
            result = response.json()
            access_token = result["access_token"]
            refresh_token = result["refresh_token"]
        except (ValueError, KeyError, TypeError) as err:
            # DKV changed the answer; say so instead of a bare KeyError.
            raise DkvApiError(
                "Unerwartete Token-Antwort von DKV (access_token oder "
                f"refresh_token fehlt): {err!r}"
            ) from err
        self.access_token = access_token
        self.refresh_token = refresh_token

    def _log_shape(self, name: str, data) -> None:
        """Log the structure of an answer when it is new or has changed.

        Only keys and types are logged, so ids and other values stay out of
        the log. A change of structure shows what DKV altered.
        """
        shape = describe_shape(data)
        if self._shapes.get(name) != shape:
            self._shapes[name] = shape
            _LOGGER.debug(
                "API-Struktur %s: %s", name, json.dumps(shape, sort_keys=True)
            )

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": USER_AGENT,
            "Authorization": f"Bearer {self.access_token}",
        }

    def _get_charge_point(self) -> dict:
        r = requests.get(
            f"{BASE_URL}/overview/v3/charge-points",
            headers=self._headers(),
            timeout=30,
        )
        if r.status_code == 401:
            self._refresh()
            r = requests.get(
                f"{BASE_URL}/overview/v3/charge-points",
                headers=self._headers(),
                timeout=30,
            )
            if r.status_code == 401:
                raise DkvAuthError(
                    "Nicht autorisiert (401). Bitte Integration neu "
                    "verbinden."
                )
        if r.status_code >= 500:
            raise DkvTransientError(
                "DKV-Backend derzeit nicht erreichbar "
                f"(HTTP {r.status_code}). Bitte später erneut versuchen."
            )
        _raise_if_blocked(r, any_403=True)
        r.raise_for_status()
        data = r.json()
        self._log_shape("charge-points", data)
        points = data if isinstance(data, list) else data.get(
            "chargePoints", [data]
        )
        if not points:
            raise DkvApiError(
                "Keine Charge Points in der API-Antwort gefunden"
            )
        return points[0]

    def _get_cards(self) -> list[dict]:
        """Return the payment cards of the account (usually one)."""
        r = requests.get(
            f"{BASE_URL}/cards/service-card",
            headers=self._headers(),
            timeout=30,
        )
        if r.status_code == 401:
            self._refresh()
            r = requests.get(
                f"{BASE_URL}/cards/service-card",
                headers=self._headers(),
                timeout=30,
            )
            if r.status_code == 401:
                raise DkvAuthError(
                    "Nicht autorisiert (401). Bitte Integration neu "
                    "verbinden."
                )
        if r.status_code >= 500:
            raise DkvTransientError(
                "DKV-Backend derzeit nicht erreichbar "
                f"(HTTP {r.status_code}). Bitte später erneut versuchen."
            )
        _raise_if_blocked(r, any_403=True)
        r.raise_for_status()
        data = r.json()
        self._log_shape("service-card", data)
        cards = (
            data
            if isinstance(data, list)
            else (data.get("cards") or data.get("data") or [data])
        )
        if not cards:
            raise DkvApiError("Keine Ladekarten in der API-Antwort gefunden")
        return cards

    def _get_card_id(self) -> str:
        cards = self._get_cards()
        card_id = cards[0].get("id")
        if not card_id:
            raise DkvApiError("Card-ID fehlt in der API-Antwort")
        _LOGGER.debug(
            "Karte: Schluessel=%s Booleans=%s",
            sorted(cards[0]),
            {k: v for k, v in cards[0].items() if isinstance(v, bool)},
        )
        return card_id

    @_locked
    def fetch_cards(self) -> list[dict]:
        """Return the payment cards (for the diagnostics, on demand)."""
        self._ensure_access_token()
        return self._get_cards()

    @staticmethod
    def generate_pkce_pair() -> tuple[str, str]:
        """Generate a PKCE (verifier, challenge) pair using S256."""
        verifier = base64.urlsafe_b64encode(
            secrets.token_bytes(64)
        ).decode("ascii").rstrip("=")
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).decode("ascii").rstrip("=")
        return verifier, challenge

    @staticmethod
    def build_authorize_url(
        state: str,
        redirect_uri: str,
        code_challenge: str,
    ) -> str:
        """Build OAuth authorize URL for the DKV portal client.

        Uses Authorization Code Flow with PKCE (S256). The DKV Keycloak
        client ``dkv-portal`` enforces PKCE; ``code_challenge`` and the
        redirect URI ``https://my.dkv-mobility.com/auth/callback`` are
        required. The ``/auth/callback`` page is a static Keycloak page
        that does NOT consume the code, so we have time to exchange it.

        The ``offline_access`` scope is requested so Keycloak issues an
        Offline-Token (typ ``Offline``) that is not bound to the realm's
        SSO Session Max (which is only a few hours on the DKV realm).
        This is supported by the ``dkv-app`` client used since v1.0.25
        (the same client the official DKV mobile app uses); the previously
        used ``dkv-portal`` client rejected the scope.
        """
        params = {
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": redirect_uri,
            "scope": "openid email profile offline_access",
            "state": state,
            "prompt": "login",
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{AUTH_URL}?{urlencode(params)}"

    def exchange_code(
        self,
        *,
        code: str,
        redirect_uri: str,
        code_verifier: str,
    ) -> None:
        """Exchange authorization code for refresh/access token (in-place)."""
        _LOGGER.debug(
            "Token-Austausch: client_id=%s redirect_uri=%s code_prefix=%s",
            self.client_id,
            redirect_uri,
            code[:8] if code else "NONE",
        )
        r = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": self.client_id,
                "code": code,
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
        if r.status_code != 200:
            _raise_if_blocked(r)
            _LOGGER.error(
                "Code-Austausch fehlgeschlagen: HTTP %s – %s",
                r.status_code,
                r.text,
            )
            raise DkvApiError(
                "Code-Austausch fehlgeschlagen: "
                f"HTTP {r.status_code} – {r.text}"
            )

        self._store_tokens(r)
        self._log_token_type(
            "refresh_token (Code-Exchange)", self.refresh_token
        )
        self._log_token_expiry("access_token", self.access_token)
        self._log_token_expiry("refresh_token", self.refresh_token)

    def fetch_preferred_username(self) -> str:
        """Fetch ``preferred_username`` from the OIDC userinfo endpoint."""
        if not self.access_token:
            raise DkvApiError("Kein Access Token vorhanden")

        # The account number is already in the access token: no request
        # needed (and none that DKV's protection could turn away).
        claim = self._decode_jwt_claims(self.access_token).get(
            "preferred_username"
        )
        if isinstance(claim, str) and claim:
            return claim

        r = requests.get(
            USERINFO_URL,
            headers=self._headers(),
            timeout=30,
        )
        if r.status_code != 200:
            _raise_if_blocked(r)
            raise DkvApiError(
                "Userinfo konnte nicht geladen werden: "
                f"HTTP {r.status_code} – {r.text}"
            )

        data = r.json()
        preferred_username = data.get("preferred_username")
        if not preferred_username:
            raise DkvApiError(
                "preferred_username fehlt in der Userinfo-Antwort"
            )
        return preferred_username

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @_locked
    def fetch_status(self) -> dict:
        """Refresh token and return the raw charge-point dict.

        Intended to be called from the DataUpdateCoordinator.
        """
        self._ensure_access_token()
        return self._get_charge_point()

    @_locked
    def validate(self) -> None:
        """Validate credentials by performing a token refresh.

        Raises ``DkvApiError`` on failure. Used by config flow.
        """
        self._refresh()

    @_locked
    def start(self) -> str | None:
        """Start a charging session.

        Returns the confirmed ``activeSessionId`` on success,
        or ``None`` if the wallbox did not confirm within the timeout.
        Raises ``DkvApiError`` on hard failures.
        """
        self._ensure_access_token()

        cp = self._get_charge_point()
        hw = cp.get("hardwareInfo", {})
        evse_uid = cp.get("evseUid") or hw.get("evseUid")
        location_id = cp.get("locationIdCa") or hw.get("locationIdCa")

        if not evse_uid or not location_id:
            raise DkvApiError(
                f"evseUid oder locationId fehlt (evseUid={evse_uid}, "
                f"locationId={location_id})"
            )

        payment_method_id = self._get_card_id()

        # Keys and booleans only: the log is pasted into bug reports, so no
        # ids or contract data. The structure is logged by _log_shape().
        _LOGGER.debug(
            "Charge-Point: Schluessel=%s Booleans=%s hardwareInfo-Booleans=%s",
            sorted(cp),
            {k: v for k, v in cp.items() if isinstance(v, bool)},
            {k: v for k, v in hw.items() if isinstance(v, bool)},
        )

        r = requests.post(
            f"{BASE_URL}/station-management/session/start",
            json={
                "evseUid": evse_uid,
                "locationId": location_id,
                "paymentMethodId": payment_method_id,
                "isHomeCharger": True,
            },
            headers=self._headers(),
            timeout=30,
        )
        if r.status_code not in (200, 201, 202):
            raise DkvApiError(
                "Session-Start fehlgeschlagen: "
                f"HTTP {r.status_code} – {r.text}"
            )

        try:
            requested_id: str | None = r.json().get("chargeSessionId")
        except ValueError:
            requested_id = None

        _LOGGER.debug(
            "Session-Start akzeptiert, chargeSessionId vorhanden=%s",
            requested_id is not None,
        )

        # Poll charge point until it reports an active session.
        attempts = CONFIRM_TIMEOUT_SECONDS // CONFIRM_INTERVAL_SECONDS
        for attempt in range(1, attempts + 1):
            cp = self._get_charge_point()
            active_id: str | None = cp.get("activeSessionId")
            _LOGGER.debug(
                "Start-Bestätigung %d/%d: status=%s aktive Session=%s",
                attempt,
                attempts,
                cp.get("status"),
                active_id is not None,
            )
            if active_id:
                return active_id
            if attempt < attempts:
                time.sleep(CONFIRM_INTERVAL_SECONDS)

        _LOGGER.warning(
            "Wallbox hat den Ladevorgang nicht innerhalb von %ds bestätigt",
            CONFIRM_TIMEOUT_SECONDS,
        )
        return None

    @_locked
    def stop(self) -> bool:
        """Stop the active charging session.

        Returns ``True`` once the charge point no longer reports an
        ``activeSessionId`` (also when there was nothing to stop), or
        ``False`` if the session was still active after the timeout.
        Raises ``DkvApiError`` on hard failures.
        """
        self._ensure_access_token()

        session_id = self._get_charge_point().get("activeSessionId")
        if not session_id:
            _LOGGER.debug("Stopp angefordert, aber keine aktive Session")
            return True

        r = requests.post(
            STOP_URL,
            params={"appToken": STOP_APP_TOKEN},
            json={"chargeSessionId": session_id},
            headers=self._headers(),
            timeout=30,
        )
        if r.status_code not in (200, 201, 202, 204):
            raise DkvApiError(
                "Session-Stopp fehlgeschlagen: "
                f"HTTP {r.status_code} – {r.text}"
            )
        _LOGGER.debug("Session-Stopp akzeptiert (HTTP %s)", r.status_code)

        attempts = CONFIRM_TIMEOUT_SECONDS // CONFIRM_INTERVAL_SECONDS
        for attempt in range(1, attempts + 1):
            cp = self._get_charge_point()
            active_id: str | None = cp.get("activeSessionId")
            _LOGGER.debug(
                "Stopp-Bestätigung %d/%d: status=%s aktive Session=%s",
                attempt,
                attempts,
                cp.get("status"),
                active_id is not None,
            )
            if not active_id:
                return True
            if attempt < attempts:
                time.sleep(CONFIRM_INTERVAL_SECONDS)

        _LOGGER.warning(
            "Wallbox hat das Ende der Session nicht innerhalb von %ds "
            "bestätigt",
            CONFIRM_TIMEOUT_SECONDS,
        )
        return False

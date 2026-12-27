import logging
from typing import Callable

import ldap

from gns_api.default_settings import api_settings as settings
from gns_api.singleton import SingletonMetaclass

logger = logging.getLogger(__name__)
LDAP_SETTINGS = settings.LDAP


class LDAPAuth(metaclass=SingletonMetaclass):
    _conn: ldap.ldapobject.SimpleLDAPObject | None = None
    _search_scope = ldap.SCOPE_SUBTREE  # pylint: disable=no-member

    def __init__(
        self,
        host: str | None = None,
        port: str | None = None,
        username: str | None = None,
        password: str | None = None,
        base_dn: str | None = None,
        search_filter: Callable[[dict[str, str]], str] | None = None,
    ) -> None:
        self.host = host or LDAP_SETTINGS["host"]
        self.port = port or LDAP_SETTINGS["port"]
        self.username = username or LDAP_SETTINGS["username"]
        self.password = password or LDAP_SETTINGS["password"]
        self.base_dn = base_dn or LDAP_SETTINGS["base_dn"]
        self.search_filter = search_filter or LDAP_SETTINGS["search_filter"]

    def ldap_connect(self) -> None:
        try:
            self._conn = ldap.initialize(f"{self.host}:{self.port}")
            self._conn.simple_bind_s(self.username, self.password)
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc

    def _search_filter(self, user: str) -> str:
        return self.search_filter({"user": user})

    def is_user_exist(self, user: str) -> bool:
        assert self._conn is not None
        result = self._conn.search_s(self.base_dn, self._search_scope, self._search_filter(user))
        return bool(result)

    def disconnect(self) -> None:
        if self._conn:
            self._conn.unbind()

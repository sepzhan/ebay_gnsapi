from collections.abc import Mapping, Sequence
from typing import Any

from typing_extensions import TypedDict

from gns_api.structure import DictStrAny

class DefaultsSettings(TypedDict, total=False):
    TOKEN_REDIS: DictStrAny
    NET_BRAIN: DictStrAny
    NET_BRAIN_MONGODB: DictStrAny
    SMART_IT: DictStrAny
    SNow: DictStrAny
    MMI: DictStrAny
    slack: DictStrAny
    CLEAR_PASS: DictStrAny
    ATOM: DictStrAny
    LDAP: DictStrAny
    IPAM: DictStrAny
    MIST: DictStrAny
    JIRA: DictStrAny

GNS_API_SETTINGS: DefaultsSettings
IMPORT_STRINGS: Sequence[str]
REMOVED_SETTINGS: Sequence[str]

def perform_import(val: Any | None, setting_name: str) -> Any | None: ...
def import_from_string(val: Any | None, setting_name: str) -> Any: ...

class APISettings:
    defaults: DefaultsSettings
    import_strings: Sequence[str]
    def __init__(
        self,
        user_settings: DefaultsSettings | None = ...,
        defaults: DefaultsSettings | None = ...,
        import_strings: Sequence[str] | None = ...,
    ): ...
    @property
    def user_settings(self) -> Mapping[str, Any]: ...
    def __getattr__(self, attr: str) -> Any: ...
    def __check_user_settings(self, user_settings: Mapping[str, Any]) -> Mapping[str, Any]: ...
    def reload(self) -> None: ...

class _Settings(APISettings):
    TOKEN_REDIS: DictStrAny
    NET_BRAIN: DictStrAny
    NET_BRAIN_MONGODB: DictStrAny
    SMART_IT: DictStrAny
    SNow: DictStrAny
    MMI: DictStrAny
    slack: DictStrAny
    CLEAR_PASS: DictStrAny
    ATOM: DictStrAny
    LDAP: DictStrAny
    IPAM: DictStrAny
    MIST: DictStrAny
    JIRA: DictStrAny

api_settings: _Settings

def reload_api_settings(*args: Any, **kwargs: Any) -> None: ...

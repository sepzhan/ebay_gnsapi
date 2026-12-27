from typing import Any

from gns_api.singleton import SingletonMetaclass
from gns_api.structure import DictStrAny


class ITSMBase(metaclass=SingletonMetaclass):
    @property
    def headers(self) -> dict[str, str]:
        raise NotImplementedError()

    def _get_params(self, request_name: str, **kwargs: Any) -> dict[str, str]:
        raise NotImplementedError()

    def get_change_request(self, *args: Any, **kwargs: Any) -> DictStrAny:
        raise NotImplementedError()

    def create_change_request(self, *args: Any, **kwargs: Any) -> DictStrAny:
        raise NotImplementedError()


class ITSMFactory:
    @staticmethod
    def create(system_type: str) -> ITSMBase:
        from gns_api.smart_it import SmartIt
        from gns_api.snow import SNow

        if system_type == "smartit":
            return SmartIt()
        if system_type == "snow":
            return SNow()
        raise ValueError("Invalid system type")

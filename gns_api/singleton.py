from typing import Any

from gns_api.structure import DictAny


class SingletonMetaclass(type):
    _instances: DictAny = {}

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        if kwargs.pop("is_init", False):
            cls._instances = {}
        if cls not in cls._instances:
            cls._instances[cls] = super(SingletonMetaclass, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

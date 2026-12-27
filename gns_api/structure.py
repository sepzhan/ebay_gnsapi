from typing import Any, Dict, List, Set, TypedDict, Union

DictStrAny = Dict[str, Any]
DictAny = Dict[Any, Any]
SetStr = Set[str]
ListStr = List[str]
ListAny = List[Any]
IntStr = Union[int, str]


class DeviceList(TypedDict):
    hostname: str
    description: str

import logging
import time
from typing import Any, Dict, List, Union

import requests
import urllib3
from lxml import html
from requests.exceptions import Timeout
from urllib3.exceptions import InsecureRequestWarning

from gns_api.const import (
    DEFAULT_IPAM_LOCK_KEY,
    DEFAULT_IPAM_LOCK_PREFIX,
    DEFAULT_IPAM_TOKEN_KEY,
    DEFAULT_IPAM_TOKEN_PREFIX,
)
from gns_api.default_settings import api_settings as settings
from gns_api.exception import RedisLockTimeOutError
from gns_api.singleton import SingletonMetaclass
from gns_api.structure import DeviceList, DictStrAny
from gns_api.utils import generate_response_detail_info

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)

IPAM_SETTINGS = settings.IPAM
is_redis_keep_token = IPAM_SETTINGS.get("token_cache", None) == "redis"

if is_redis_keep_token:
    from gns_api.redis_handler import RedisHandler

IPAM_LOCK_KEY = (
    f"{IPAM_SETTINGS.get('redis_lock_prefix', DEFAULT_IPAM_LOCK_PREFIX) or DEFAULT_IPAM_LOCK_PREFIX}:"
    f"{IPAM_SETTINGS.get('redis_lock_key', DEFAULT_IPAM_LOCK_KEY) or DEFAULT_IPAM_LOCK_KEY}"
)
IPAM_TOKEN_KEY = (
    f"{IPAM_SETTINGS.get('redis_token_prefix', DEFAULT_IPAM_TOKEN_PREFIX) or DEFAULT_IPAM_TOKEN_PREFIX}:"
    f"{IPAM_SETTINGS.get('redis_token_key', DEFAULT_IPAM_TOKEN_KEY) or DEFAULT_IPAM_TOKEN_KEY}"
)

TIMEOUT = IPAM_SETTINGS.get("timeout", 5) or 5

LOGIN = "login"
LOCATION_SEARCH = "location_search"
GET_VLAN_NAME = "get_vlan_name"
LOCATION_ADD = "location_add"
LOCATION_MAPPING = "location_mapping"
IP_BLOCK = "ip_block"
IP_BLOCK_ADD = "ip_block_add"
IP_PLAN_ADD = "ip_plan_add"
BRIDGE_GROUP_MAPPING = "bridge_group_mapping"
BRIDGE_GROUP_ADD = "bridge_group_add"
DEVICE_ADD = "device_add"
DEVICE_IP_INFO_ADD = "device_ip_info_add"
DEVICE_MAPPING = "device_mapping"
VLAN_ADD = "vlan_add"
VLAN_SUBNET_ADD = "vlan_subnet_add"
VLAN_SUBNET_TAGS_ADD = "vlan_subnet_tags_add"
VLAN_MAPPING = "vlan_mapping"
SUBNET_MAPPING = "subnet_mapping"
LOCATION_XPATH = "//*[@id='new-location-parent']"
BRIDGE_GROUP_XPATH = "//*[@id='new-vlan-bridge-group']"
DEVICE_XPATH = "//*[@id='device_information']/div[2]/table"
VLAN_XPATH = "//*[@id='update-vlan-id']"
SUBNET_XPATH = "//*[@id='ip-plan']/div[2]/table"

request_body_mapping: DictStrAny = {
    LOCATION_ADD: lambda x: {
        "name": x["name"],
        "description": x["description"],
        "parent": x["parent"],
    },
    IP_BLOCK_ADD: lambda x: {
        "namespace": x["namespace"],
        "subnet": x["subnet"],
        "description": x["description"],
        "location_name": x["location_name"],
    },
    IP_PLAN_ADD: lambda x: {
        "namespace": x["namespace"],
        "subnet": x["subnet"],
        "description": x["description"],
        "location_name": x["location_name"],
        "is_netsec": x["is_netsec"],
        "tags": x["tags"]
    },
    BRIDGE_GROUP_ADD: lambda x: {
        "location_name": x["location_name"],
        "bridge_group_name": x["bridge_group_name"],
    },
    DEVICE_ADD: lambda x: {
        "location_name": x["location_name"],
        "device_list": x["device_list"],
        "bridge_group_id": x["bridge_group_id"],
    },
    DEVICE_IP_INFO_ADD: lambda x: {
        "device_id": x["device_id"],
        "namespace": x["namespace"],
        "subnet": x["subnet"],
        "description": x["description"],
        "location_name": x["location_name"],
    },
    VLAN_ADD: lambda x: {
        "vlan_number": x["vlan_number"],
        "vlan_name": x["vlan_name"],
        "bridge_group_id": x["bridge_group_id"],
        "description": x["description"],
        "location_name": x["location_name"],
        "is_netsec": x["is_netsec"],
    },
    VLAN_SUBNET_ADD: lambda x: {
        "vlan_id": x["vlan_id"],
        "namespace": x["namespace"],
        "subnet": x["subnet"],
        "description": x["description"],
        "location_name": x["location_name"],
    },
    VLAN_SUBNET_TAGS_ADD: lambda x: {
        "subnet_id": x["subnet_id"],
        "description": x["description"],
        "tags": x["tags"],
    },
}
request_params_mapping: DictStrAny = {
    LOCATION_SEARCH: lambda x: {
        "target": "subnet",
        "method": "include",
        "type": "3",
        "q": x["ip_addr"],
    },
    IP_BLOCK: lambda x: {
        "prefix_len": x["prefix_len"],
        "parent_subnet_id": x["parent_subnet_id"],
    },
}


class Ipam(metaclass=SingletonMetaclass):
    root = {
        LOGIN: "/auth/check_login",
        LOCATION_SEARCH: "/ipam/searchsvc",
        GET_VLAN_NAME: "/ipam/subnet/location/{}/vlansvc",
        LOCATION_ADD: "/ipam/manage/location/add",
        LOCATION_MAPPING: "/ipam/subnet",
        IP_BLOCK: "/ipam/subnet/free/ip_block",
        IP_BLOCK_ADD: "/ipam/subnet/add/ip_block",
        IP_PLAN_ADD: "/ipam/subnet/add/ip_plan",
        BRIDGE_GROUP_MAPPING: "/ipam/subnet/location/{}/vlan",
        BRIDGE_GROUP_ADD: "/ipam/bridge_groups/add",
        DEVICE_ADD: "/ipam/device/multiadd",
        DEVICE_MAPPING: "/ipam/subnet/location/{}/device",
        DEVICE_IP_INFO_ADD: "/ipam/subnet/add/device",
        VLAN_ADD: "/ipam/vlan/add",
        VLAN_SUBNET_ADD: "/ipam/subnet/add/vlan",
        VLAN_SUBNET_TAGS_ADD: "/ipam/subnet/update",
        VLAN_MAPPING: "/ipam/subnet/location/{}/vlan",
        SUBNET_MAPPING: "/ipam/subnet/location/{}/vlan",
    }

    def __init__(
        self, host: Union[str, None] = None, username: Union[str, None] = None, password: Union[str, None] = None
    ):
        self.host: str = host or IPAM_SETTINGS["host"]
        self.username: str = username or IPAM_SETTINGS["username"]
        self.password: str = password or IPAM_SETTINGS["password"]
        self._token: Union[str, None] = None

    @property
    def token(self) -> Dict[str, str]:
        if is_redis_keep_token:
            _token = self._get_token_from_redis()
        else:
            _token = self._get_token_from_ipam()
        return {"network_session_id": _token}

    def _get_token_from_ipam(self) -> str:
        if self._token is None:
            # get latest token
            self._token = self.get_token_from_ipam()
        assert self._token is not None
        return self._token

    def _get_token_from_redis(self) -> str:
        # get token from redis once unlock, in case other procession is resetting token
        _token = RedisHandler.get_token(lock_name=IPAM_LOCK_KEY, token_name=IPAM_TOKEN_KEY)
        if _token is None:
            self._reset_token_for_redis()
            # get token from redis once unlock, in case reset token failed in this
            # procession
            _token = RedisHandler.get_token(lock_name=IPAM_LOCK_KEY, token_name=IPAM_TOKEN_KEY)
        assert _token is not None
        return _token

    def _get_url(self, request_name: str) -> str:
        url = self.host + self.root[request_name]
        return url

    def _get_body(self, request_name: str, **kwargs: Any) -> str:
        body = request_body_mapping[request_name](kwargs)
        return body

    def _get_params(self, request_name: str, **kwargs: Any) -> str:
        params = request_params_mapping[request_name](kwargs)
        return params

    def _validate(self, resp: requests.Response, uri: str) -> None:
        data = resp.json()
        assert data["code"] == 0, f"There is a wrong response during call api: {uri}, response data: {data}"

    def _reset_token_for_redis(self) -> None:
        """
        try to reset token, exit if other procession is resetting
        :returns:
        :exception: `RedisLockTimeOutError`, token operation timeout
        """
        # try to acquire a lock
        if identifier := RedisHandler.acquire_lock_with_timeout(lock_name=IPAM_LOCK_KEY):

            # get latest token
            _token = self.get_token_from_ipam()

            # try to update token and release lock
            if not RedisHandler.set_token_and_release_lock(
                lock_name=IPAM_LOCK_KEY, identifier=identifier, token_name=IPAM_TOKEN_KEY, token=_token
            ):
                time_cost = time.time() - float(identifier)
                logger.error(
                    f"request token timeout, lock_name:{IPAM_LOCK_KEY}, "
                    f"identifier: {identifier}, clear_pass_token: {_token}, "
                    f"time cost: {time_cost} seconds"
                )
                raise RedisLockTimeOutError()

    def get_token_from_ipam(self) -> str:
        body = {"ansible_username": self.username, "ansible_password": self.password}
        session = requests.Session()
        try:
            uri = self._get_url(LOGIN)
            response = session.post(url=uri, data=body, verify=False, timeout=TIMEOUT)
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.error(generate_response_detail_info("get token of ipam", response))
            response.raise_for_status()
        _token = session.cookies.get_dict()["network_session_id"]  # type:ignore
        return _token

    def _reset_token_from_ipam(self) -> None:
        self._token = self.get_token_from_ipam()

    def get_location_name(self, ip_addr: str) -> Union[DictStrAny, None]:
        try:
            uri = self._get_url(LOCATION_SEARCH)
            response = requests.get(
                url=uri,
                params=self._get_params(LOCATION_SEARCH, ip_addr=ip_addr),
                verify=False,
                cookies=self.token,
                timeout=TIMEOUT,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            response.raise_for_status()
        return response.json()

    def get_vlan_name(self, location_name: str, subnet: str) -> str:
        try:
            uri = self._get_url(GET_VLAN_NAME).format(location_name)
            response = requests.get(url=uri, verify=False, cookies=self.token, timeout=TIMEOUT)
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            response.raise_for_status()
        for item in response.json()["data"]:
            if not item["subnet"]:
                continue
            if item["subnet"][0]["subnet"] == subnet:
                vlan_name = item["vlan_name"]
                return vlan_name
        return "Unknown"

    def get_location_id_by_name(self, location_name: str) -> str:
        try:
            uri = self._get_url(request_name=LOCATION_MAPPING)
            response = requests.get(
                url=uri,
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.warning(generate_response_detail_info("get location mapping of ipam", response))
            response.raise_for_status()
        html_doc = html.fromstring(response.text)
        select_element = html_doc.xpath(LOCATION_XPATH)[0]
        option_elements = select_element.xpath(".//option")
        location_mapping = {option.text: option.get("value") for option in option_elements}
        return location_mapping[location_name]

    def add_new_location(self, name: str, description: str, parent: str) -> None:
        try:
            uri = self._get_url(request_name=LOCATION_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(request_name=LOCATION_ADD, name=name, description=description, parent=parent),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new location of ipam", response))
            response.raise_for_status()

    def get_ip_block(self, prefix_len: str, parent_subnet_id: str) -> DictStrAny:
        try:
            uri = self._get_url(request_name=IP_BLOCK)
            response = requests.get(
                url=uri,
                params=self._get_params(
                    request_name=IP_BLOCK, prefix_len=prefix_len, parent_subnet_id=parent_subnet_id
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("get ip block of ipam", response))
            response.raise_for_status()
        return response.json()

    def add_new_ip_block(self, namespace: str, subnet: str, description: str, location_name: str) -> None:
        try:
            uri = self._get_url(request_name=IP_BLOCK_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=IP_BLOCK_ADD,
                    namespace=namespace,
                    subnet=subnet,
                    description=description,
                    location_name=location_name,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new ip block of ipam", response))
            response.raise_for_status()

    def add_new_ip_plan(
        self, namespace: str, subnet: str, description: str, location_name: str, is_netsec: str = "0", tags: str = ""
    ) -> None:
        try:
            uri = self._get_url(request_name=IP_PLAN_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=IP_PLAN_ADD,
                    namespace=namespace,
                    subnet=subnet,
                    description=description,
                    location_name=location_name,
                    is_netsec=is_netsec,
                    tags=tags
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new ip plan of ipam", response))
            response.raise_for_status()

    def get_bridge_group_id_by_name(self, location_name: str, bridge_group_name: str) -> str:
        try:
            uri = self._get_url(request_name=BRIDGE_GROUP_MAPPING).format(location_name)
            response = requests.get(
                url=uri,
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.warning(generate_response_detail_info("get bridge group mapping of ipam", response))
            response.raise_for_status()
        html_doc = html.fromstring(response.text)
        select_element = html_doc.xpath(BRIDGE_GROUP_XPATH)[0]
        option_elements = select_element.xpath(".//option")
        bridge_group_mapping = {option.text: option.get("value") for option in option_elements}
        return bridge_group_mapping[bridge_group_name]

    def add_new_bridge_group(self, location_name: str, bridge_group_name: str) -> None:
        try:
            uri = self._get_url(request_name=BRIDGE_GROUP_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=BRIDGE_GROUP_ADD,
                    location_name=location_name,
                    bridge_group_name=bridge_group_name,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new bridge group of ipam", response))
            response.raise_for_status()

    def add_new_device(self, location_name: str, device_list: List[DeviceList], bridge_group_id: str) -> None:
        try:
            uri = self._get_url(request_name=DEVICE_ADD)
            response = requests.post(
                url=uri,
                json=self._get_body(
                    request_name=DEVICE_ADD,
                    location_name=location_name,
                    device_list=device_list,
                    bridge_group_id=bridge_group_id,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new device of ipam", response))
            response.raise_for_status()

    def get_device_mapping_by_location(self, location_name: str) -> Dict[str, str]:
        try:
            uri = self._get_url(request_name=DEVICE_MAPPING).format(location_name)
            response = requests.get(
                url=uri,
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.warning(generate_response_detail_info("get device mapping by location of ipam", response))
            response.raise_for_status()
        html_doc = html.fromstring(response.text)
        table_element = html_doc.xpath(DEVICE_XPATH)[0]
        td_input_elements = table_element.xpath(".//tr//td//input")
        device_mapping = {tdi.get("device-name"): tdi.get("device-id") for tdi in td_input_elements}
        return device_mapping

    def add_new_device_ip_info(
        self, device_id: str, namespace: str, subnet: str, description: str, location_name: str
    ) -> None:
        try:
            uri = self._get_url(request_name=DEVICE_IP_INFO_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=DEVICE_IP_INFO_ADD,
                    device_id=device_id,
                    namespace=namespace,
                    subnet=subnet,
                    description=description,
                    location_name=location_name,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new device ip info of ipam", response))
            response.raise_for_status()

    def add_new_vlan(
        self,
        vlan_number: str,
        vlan_name: str,
        bridge_group_id: str,
        description: str,
        location_name: str,
        is_netsec: str = "0",
    ) -> None:
        try:
            uri = self._get_url(request_name=VLAN_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=VLAN_ADD,
                    vlan_number=vlan_number,
                    vlan_name=vlan_name,
                    bridge_group_id=bridge_group_id,
                    description=description,
                    location_name=location_name,
                    is_netsec=is_netsec,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new vlan of ipam", response))
            response.raise_for_status()

    def get_vlan_id_by_vlan_number(self, location_name: str, vlan_number: str) -> str:
        try:
            uri = self._get_url(request_name=VLAN_MAPPING).format(location_name)
            response = requests.get(
                url=uri,
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.warning(generate_response_detail_info("get vlan id by vlan number of ipam", response))
            response.raise_for_status()
        html_doc = html.fromstring(response.text)
        select_element = html_doc.xpath(VLAN_XPATH)[0]
        vlan_mapping = {
            (option.text).split()[0]: option.get("value") for option in select_element if option.get("value")
        }
        return vlan_mapping[vlan_number]

    def add_new_vlan_subnet(
        self, vlan_id: str, namespace: str, subnet: str, description: str, location_name: str
    ) -> None:
        try:
            uri = self._get_url(request_name=VLAN_SUBNET_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=VLAN_SUBNET_ADD,
                    vlan_id=vlan_id,
                    namespace=namespace,
                    subnet=subnet,
                    description=description,
                    location_name=location_name,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new vlan subnet of ipam", response))
            response.raise_for_status()

    def get_subnet_id_by_location(self, location_name: str) -> Dict[str, str]:
        try:
            uri = self._get_url(request_name=SUBNET_MAPPING).format(location_name)
            response = requests.get(
                url=uri,
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.warning(generate_response_detail_info("get subnet mapping by location of ipam", response))
            response.raise_for_status()
        html_doc = html.fromstring(response.text)
        table_element = html_doc.xpath(SUBNET_XPATH)[0]
        td_input_elements = table_element.xpath(".//tr//td//input")
        subnet_mapping = {tdi.get("subnet-name"): tdi.get("subnet-id") for tdi in td_input_elements}
        return subnet_mapping

    def add_new_vlan_subnet_tags(self, subnet_id: str, description: str, tags: str) -> None:
        try:
            uri = self._get_url(request_name=VLAN_SUBNET_TAGS_ADD)
            response = requests.post(
                url=uri,
                data=self._get_body(
                    request_name=VLAN_SUBNET_TAGS_ADD,
                    subnet_id=subnet_id,
                    description=description,
                    tags=tags,
                ),
                cookies=self.token,
                verify=False,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        self._validate(response, uri)
        if not response.ok:
            logger.warning(generate_response_detail_info("add new vlan subnet tags of ipam", response))
            response.raise_for_status()

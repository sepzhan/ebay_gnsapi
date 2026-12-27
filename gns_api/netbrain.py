import logging
import re
import time
import json
from typing import Any

import requests
import urllib3
from requests.exceptions import Timeout
from urllib3.exceptions import InsecureRequestWarning

from gns_api.const import (
    DEFAULT_NETBRAIN_LOCK_KEY,
    DEFAULT_NETBRAIN_LOCK_PREFIX,
    DEFAULT_NETBRAIN_TOKEN_KEY,
    DEFAULT_NETBRAIN_TOKEN_PREFIX,
)
from gns_api.default_settings import api_settings as settings
from gns_api.singleton import SingletonMetaclass

from .exception import RedisLockTimeOutError, TriggerQappFailed
from .mongodb import get_mongodb_handle
from .structure import DictStrAny
from .utils import generate_response_detail_info

NETBRAIN_SETTINGS = settings.NET_BRAIN
NETBRAIN_LOCK_KEY = (
    f"{NETBRAIN_SETTINGS.get('redis_lock_prefix', DEFAULT_NETBRAIN_LOCK_PREFIX) or DEFAULT_NETBRAIN_LOCK_PREFIX}:"
    f"{NETBRAIN_SETTINGS.get('redis_lock_key', DEFAULT_NETBRAIN_LOCK_KEY) or DEFAULT_NETBRAIN_LOCK_KEY}"
)
NETBRAIN_TOKEN_KEY = (
    f"{NETBRAIN_SETTINGS.get('redis_token_prefix', DEFAULT_NETBRAIN_TOKEN_PREFIX) or DEFAULT_NETBRAIN_TOKEN_PREFIX}:"
    f"{NETBRAIN_SETTINGS.get('redis_token_key', DEFAULT_NETBRAIN_TOKEN_KEY) or DEFAULT_NETBRAIN_TOKEN_KEY}"
)

is_redis_keep_token = NETBRAIN_SETTINGS.get("token_cache", None) == "redis"
if is_redis_keep_token:
    from gns_api.redis_handler import RedisHandler

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)

TIMEOUT = NETBRAIN_SETTINGS.get("timeout", 5) or 5


class NetBrain(metaclass=SingletonMetaclass):
    root = {
        "get_token": "/ServicesAPI/API/V1/Session",
        "get_tenant_id": "/ServicesAPI/API/V1/CMDB/Tenants",
        "get_domain_id": "/ServicesAPI/API/V1/CMDB/Domains",
        "submit_ticket": "/ServicesAPI/API/V1/Triggers/Run",
    }

    def __init__(self, user: str | None = None, password: str | None = None, host: str | None = None):
        self.user = user or NETBRAIN_SETTINGS["user_name"]
        self.password = password or NETBRAIN_SETTINGS["password"]
        self.host = host or NETBRAIN_SETTINGS["host"]
        self.tenant_id: str | None = None
        self._token: str | None = None
        self.domain_id: str | None = None
        self.root = self.root

    @property
    def token(self) -> str:
        if is_redis_keep_token:
            _token = self._get_token_from_redis()
            return _token
        if not self._token:
            self._token = self.get_token()
        else:
            logger.info("netbrain token reuse in the memory")
        return self._token

    def reset_token(self) -> None:
        if is_redis_keep_token:
            self._reset_token_for_redis()
            logger.info("netbrain token reset in redis")
        else:
            self._token = self.get_token()
            logger.info("netbrain token reset in memory")

    def _get_token_from_redis(self) -> str:
        # get token from redis once unlock, in case other procession is resetting token
        _token = RedisHandler.get_token(lock_name=NETBRAIN_LOCK_KEY, token_name=NETBRAIN_TOKEN_KEY)
        if _token is None:
            self._reset_token_for_redis()
            # get token from redis once unlock, in case reset token failed in this
            # procession
            _token = RedisHandler.get_token(lock_name=NETBRAIN_LOCK_KEY, token_name=NETBRAIN_TOKEN_KEY)
        else:
            logger.info("netbrain token hit in redis")
        assert _token is not None
        return _token

    def _reset_token_for_redis(self) -> None:
        """
        try to reset token, exit if other procession is resetting
        :returns:
        :exception: `RedisLockTimeOutError`, token operation timeout
        """
        # try to acquire a lock
        if identifier := RedisHandler.acquire_lock_with_timeout(lock_name=NETBRAIN_LOCK_KEY):

            # get latest token
            _token = self.get_token()

            # try to update token and release lock
            if not RedisHandler.set_token_and_release_lock(
                lock_name=NETBRAIN_LOCK_KEY, identifier=identifier, token_name=NETBRAIN_TOKEN_KEY, token=_token
            ):
                time_cost = time.time() - float(identifier)
                logger.error(
                    f"request token timout, lock_name:{NETBRAIN_LOCK_KEY}, "
                    f"identifier: {identifier}, smart_it_token: {_token}, "
                    f"time cost: {time_cost} seconds"
                )
                raise RedisLockTimeOutError()

    def _get_url(self, key: str) -> str:
        url = self.host + self.root[key]
        return url

    def _validate(self, resp: requests.Response) -> requests.Response:
        if resp.status_code == 401:
            self.reset_token()
            resp.request.headers.update({"Token": self.token})
            kwargs: Any = {
                "method": resp.request.method,
                "url": resp.request.url,
                "headers": resp.request.headers,
                "verify": False,
            }

            if resp.request.method == "GET":
                response = requests.request(timeout=TIMEOUT, **kwargs)
            else:
                kwargs.update({"data": resp.request.body})
                response = requests.request(timeout=TIMEOUT, **kwargs)
            return response
        return resp

    def _set_token(self) -> None:
        body = {"username": self.user, "password": self.password}
        headers = {"content-type": "application/json"}
        try:
            response = requests.post(
                url=self._get_url("get_token"), json=body, headers=headers, verify=False, timeout=TIMEOUT
            )
        except Timeout as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.error(generate_response_detail_info("set token of Netbrain", response))
            response.raise_for_status()

        self._token = response.json()["token"]

    def get_token(self) -> str:
        body = {"username": self.user, "password": self.password}
        headers = {"content-type": "application/json"}
        try:
            response = requests.post(
                url=self._get_url("get_token"), json=body, headers=headers, verify=False, timeout=TIMEOUT
            )
        except Timeout as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            logger.error(generate_response_detail_info("set token of Netbrain", response))
            response.raise_for_status()

        return response.json()["token"]

    def _get_tenant_id(self) -> str:
        if not self.tenant_id:
            headers = {"Token": self.token}
            try:
                response = requests.get(
                    url=self._get_url("get_tenant_id"), headers=headers, verify=False, timeout=TIMEOUT
                )
            except Timeout as exc:
                import traceback

                logger.error(traceback.format_exc())
                raise exc
            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("get tenant id of Netbrain", response))
                response.raise_for_status()

            tenant_id = response.json()["tenants"][0]["tenantId"]
            return tenant_id
        return self.tenant_id

    def _get_domain_id(self) -> str:
        if not self.domain_id:
            params = {"tenantId": self.tenant_id}
            headers = {"Token": self.token}
            try:
                response = requests.get(
                    url=self._get_url("get_domain_id"), headers=headers, params=params, verify=False, timeout=TIMEOUT
                )
            except Timeout as exc:
                import traceback

                logger.error(traceback.format_exc())
                raise exc
            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("get domain id of Netbrain", response))
                response.raise_for_status()

            domain_id = response.json()["domains"][0]["domainId"]
            return domain_id
        return self.domain_id

    def get_body(
        self, stub_name: str, device: str, triggered_by: str, params: dict[str, str], **kwargs: Any
    ) -> DictStrAny:
        self.tenant_id = self._get_tenant_id()
        self.domain_id = self._get_domain_id()
        params_list = [{"name": k, "value": v} for k, v in params.items()]
        body = {
            "qapp_settings": [{"inputVariableParameters": params_list}],
            "domain_setting": {"tenant_id": self.tenant_id, "domain_id": self.domain_id},
            "basic_setting": {
                "user": self.user,
                "device": device,
                "stub_name": stub_name,
                "triggered_by": triggered_by,
            },
        }
        return body

    def trigger_stub(self, body: dict[str, Any]) -> str:
        """trigger stub and return task num"""
        headers = {"Token": self.token, "Content-Type": "application/json"}
        try:
            response = requests.post(
                url=self._get_url("submit_ticket"), json=body, headers=headers, verify=False, timeout=TIMEOUT
            )
        except Timeout as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("trigger stub of Netbrain", response))
            response.raise_for_status()

        try:
            task_num = response.json()["taskId"]
            return task_num
        except KeyError as exc:
            logger.error(
                generate_response_detail_info("get task num from response after trigger stub of Netbrain", response)
            )
            raise TriggerQappFailed() from exc

    @staticmethod
    def get_neighbor_interface(device_name: str, interface_name: str | list[str] | None) -> tuple[
        str | None, str | None]:
        neighbor_device_id, neighbor_device_name, neighbor_interface_name = None, None, None
        try:
            _mongo_config: dict[str, Any] = settings.NET_BRAIN_MONGODB
            mongo_db = get_mongodb_handle(
                db_name=_mongo_config["db_name"],
                host=_mongo_config["host"],
                port=_mongo_config["port"],
                username=_mongo_config["username"],
                password=_mongo_config["password"],
                authsource=_mongo_config["authsource"],
            )
            col_names = mongo_db.list_collection_names()  # type: ignore
            col_list = [i for i in col_names if re.match(r"^L2_Topo_Type_\d", i)]
            col_device, col_topo = mongo_db["Device"], mongo_db[max(col_list)]
            if device_qs := col_device.find_one({"name": device_name}):
                device_id = device_qs["_id"]
            else:
                logger.info(f"{device_name} not in netbrain mongodb")
                return neighbor_device_name, neighbor_interface_name
            if res1 := col_topo.find_one({"localDevId": device_id, "localIntfName": interface_name}):
                neighbor_device_id, neighbor_interface_name = res1["nbrDevId"], res1["nbrIntfName"]
            elif res2 := col_topo.find_one({"nbrDevId": device_id, "nbrIntfName": interface_name}):
                neighbor_device_id, neighbor_interface_name = res2["localDevId"], res2["localIntfName"]
            if neighbor_device_id and neighbor_interface_name:
                res = col_device.find_one({"_id": neighbor_device_id})
                if not res:
                    logger.error(
                        f"Not found neighbor device name,"
                        f"interface:{device_name}--{interface_name},"
                        f"neighbor interface:{neighbor_device_id}--{neighbor_interface_name}"
                    )
                else:
                    neighbor_device_name = res["name"]
            else:
                logger.info(f"{device_name}--{interface_name} have no neighbor interface")
        except Exception:
            import traceback

            logger.error(traceback.format_exc())
        return neighbor_device_name, neighbor_interface_name

    @staticmethod
    def read_qapp_result_table(table_name: str) -> list[tuple]:
        _mongo_config: dict[str, Any] = settings.NET_BRAIN_MONGODB
        db = get_mongodb_handle(
            db_name=_mongo_config["db_name"],
            host=_mongo_config["host"],
            port=_mongo_config["port"],
            username=_mongo_config["username"],
            password=_mongo_config["password"],
            authsource=_mongo_config["authsource"],
        )
        activity_data_table = (
            db.ActivityDataTable.find({"table.name": table_name, "table.type": "CSV"})
            .sort("operateInfo.opTime", -1)
            .limit(1)
        )
        table = activity_data_table[0]["table"]
        if "rows" in table:
            return table["rows"]
        file_name = table["fileName"]
        files_id = db["ActivityDataTable.files"].find_one({"filename": file_name})["_id"]
        files = db["ActivityDataTable.chunks"].find({"files_id": files_id}).sort("n", 1)
        result = []
        for f in files:
            result.append(f["data"].decode())
        return json.loads("".join(result))
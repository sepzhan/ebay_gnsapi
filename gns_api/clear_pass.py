import datetime
import json
import logging
import time
from typing import Any

import requests
import urllib3
from requests.exceptions import Timeout
from retry import retry
from urllib3.exceptions import InsecureRequestWarning

from gns_api.const import (
    DEFAULT_CLEAR_PASS_LOCK_KEY,
    DEFAULT_CLEAR_PASS_LOCK_PREFIX,
    DEFAULT_CLEAR_PASS_TOKEN_KEY,
    DEFAULT_CLEAR_PASS_TOKEN_PREFIX,
)
from gns_api.default_settings import api_settings as settings
from gns_api.exception import RedisLockTimeOutError
from gns_api.singleton import SingletonMetaclass
from gns_api.structure import DictStrAny, ListStr
from gns_api.utils import generate_response_detail_info

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)

CLEAR_PASS_SETTINGS = settings.CLEAR_PASS
is_redis_keep_token = CLEAR_PASS_SETTINGS.get("token_cache", None) == "redis"

if is_redis_keep_token:
    from gns_api.redis_handler import RedisHandler

CLEAR_PASS_LOCK_KEY = (
    f"{CLEAR_PASS_SETTINGS.get('redis_lock_prefix', DEFAULT_CLEAR_PASS_LOCK_PREFIX) or DEFAULT_CLEAR_PASS_LOCK_PREFIX}:"
    f"{CLEAR_PASS_SETTINGS.get('redis_lock_key', DEFAULT_CLEAR_PASS_LOCK_KEY) or DEFAULT_CLEAR_PASS_LOCK_KEY}"
)
CLEAR_PASS_TOKEN_KEY = (
    f"{CLEAR_PASS_SETTINGS.get('redis_token_prefix', DEFAULT_CLEAR_PASS_TOKEN_PREFIX) or DEFAULT_CLEAR_PASS_TOKEN_PREFIX}:"
    f"{CLEAR_PASS_SETTINGS.get('redis_token_key', DEFAULT_CLEAR_PASS_TOKEN_KEY) or DEFAULT_CLEAR_PASS_TOKEN_KEY}"
)

TIMEOUT = CLEAR_PASS_SETTINGS.get("timeout", 5) or 5
SYNC_ENDPOINT_RETRY_TIMES = CLEAR_PASS_SETTINGS.get("sync_endpoint_retry_times", 3) or 3
SYNC_ENDPOINT_DELAY_SECONDS = CLEAR_PASS_SETTINGS.get("sync_endpoint_delay_seconds", 1) or 1
GET_GUEST_ACCESS_CODE_RETRY_TIMES = CLEAR_PASS_SETTINGS.get("get_guest_access_code_retry_times", 3) or 3
GET_GUEST_ACCESS_CODE_DELAY_SECONDS = CLEAR_PASS_SETTINGS.get("get_guest_access_code_delay_seconds", 10) or 1
CREATE_GUEST_ACCESS_CODE_RETRY_TIMES = CLEAR_PASS_SETTINGS.get("create_guest_access_code_retry_times", 3) or 3
CREATE_GUEST_ACCESS_CODE_DELAY_SECONDS = CLEAR_PASS_SETTINGS.get("create_guest_access_code_delay_seconds", 10) or 1
ALLOW_LIST = CLEAR_PASS_SETTINGS.get("allow_list")
ALLOW_LIST_TICKET = CLEAR_PASS_SETTINGS.get("allow_list_ticket")
ALLOW_LIST_CONTACT_DL = CLEAR_PASS_SETTINGS.get("allow_list_contact_dl")

LOGIN = "login"
# allow list
CHECK_ENDPOINT_IN_ALLOWLIST = "check_endpoint_in_allowlist"
CHECK_ENDPOINT_IN_CLEARPASS = "check_endpoint_in_clearpass"
GET_ENDPOINT_IN_ALLOWLIST_FOR_GENERAL = "get endpoint in allowlist for general"
CREATE_ENDPOINT_IN_ALLOWLIST = "create_endpoint_in_allowlist"
UPDATE_ENDPOINT_IN_ALLOWLIST = "update_endpoint_in_allowlist"
REMOVE_ENDPOINT_IN_ALLOWLIST = "remove_endpoint_in_allowlist"
TRIGGER_COA_ENFORCE_REAUTHENTICATION = "trigger_coa_enforce_reauthentication"
# endpoint search
GET_SESSIONS_BY_SWITCH_IP = "get_sessions_by_switch_ip"
GET_ENDPOINT_GROUP_BY_MAC = "get_endpoint_group_by_mac"
GET_GUEST_ACCESS_CODE = "get_guest_access_code"
CREATE_GUEST_ACCESS_CODE = "create_guest_access_code"

request_body_mapping: DictStrAny = {
    CREATE_ENDPOINT_IN_ALLOWLIST: lambda x: {
        "mac_address": x["mac_address"],
        "status": "Known",
        "attributes": {
            ALLOW_LIST: "true",
            ALLOW_LIST_TICKET: x["vault_allowlist_ticket"],
            ALLOW_LIST_CONTACT_DL: x["vault_allowlist_contactdl"],
        },
    },
    UPDATE_ENDPOINT_IN_ALLOWLIST: lambda x: {
        "status": "Known",
        "attributes": {
            ALLOW_LIST: "true",
            ALLOW_LIST_TICKET: x["vault_allowlist_ticket"],
            ALLOW_LIST_CONTACT_DL: x["vault_allowlist_contactdl"],
        },
    },
    REMOVE_ENDPOINT_IN_ALLOWLIST: lambda x: {
        "attributes": {
            ALLOW_LIST: "false",
            ALLOW_LIST_TICKET: x["vault_allowlist_ticket"],
            ALLOW_LIST_CONTACT_DL: x["vault_allowlist_contactdl"],
        }
    },
    TRIGGER_COA_ENFORCE_REAUTHENTICATION: lambda x: {
        "content": {"enf_profile_name": "Force Reauthentication", "mac_address": x["mac_address"]},
        "id": "1",
        "name": "radius_enfprofile_request",
    },
    CREATE_GUEST_ACCESS_CODE: lambda x: {
        "username": x["username"],
        "password": x["password"],
        "start_time": x["start_time"],
        "expire_time": x["expire_time"],
        "enabled": True,
        "notes": x["notes"],
        "role_id": 2,
        "do_expire": "2",
        "expire_usage": "0",
        "username_auth": "1",
        "expire_postlogin": "0",
        "simultaneous_use": "0",
        "expired_notify_status": "1",
    },
}
request_params_mapping: DictStrAny = {
    CHECK_ENDPOINT_IN_ALLOWLIST: lambda x: {
        "filter": f'{{"mac_address":{json.dumps(x["mac_address_list"])},'
        f'{json.dumps(ALLOW_LIST)}:{json.dumps(x["vault_allowlist"])}}}',
        "limit": 1000,
        "offset": x["offset"],
        "calculate_count": "true",
    },
    CHECK_ENDPOINT_IN_CLEARPASS: lambda x: {
        "filter": f'{{"mac_address":{json.dumps(x["mac_address_list"])}}}',
        "limit": 1000,
        "offset": x["offset"],
        "calculate_count": "true",
    },
    GET_SESSIONS_BY_SWITCH_IP: lambda x: {
        "filter": f'{{"$and":[{{"nasipaddress":{json.dumps(x["nasipaddress"])}}},'
        f'{{"updated_at":{{"$gte":{json.dumps(x["last_date"])}}}}}]}}',
        "limit": 200,
        "offset": 0,
        "calculate_count": "true",
        "sort": "-id",
    },
    GET_GUEST_ACCESS_CODE: lambda x: {
        "filter": f'{{"username":{json.dumps(x["username"])}}}',
        "limit": 200,
        "offset": 0,
        "calculate_count": "true",
        "sort": "-id",
    },
}


class ClearPass(metaclass=SingletonMetaclass):
    root = {
        LOGIN: "/api/oauth",
        # allow list
        CHECK_ENDPOINT_IN_ALLOWLIST: "/api/endpoint",
        GET_ENDPOINT_IN_ALLOWLIST_FOR_GENERAL: "/api/endpoint",
        CREATE_ENDPOINT_IN_ALLOWLIST: "/api/endpoint",
        UPDATE_ENDPOINT_IN_ALLOWLIST: "/api/endpoint/mac-address/{}",
        REMOVE_ENDPOINT_IN_ALLOWLIST: "/api/endpoint/mac-address/{}",
        TRIGGER_COA_ENFORCE_REAUTHENTICATION: "/async_netd/cmdctrl/radenfprofile",
        # endpoint search
        GET_SESSIONS_BY_SWITCH_IP: "/api/session",
        GET_ENDPOINT_GROUP_BY_MAC: "/api/endpoint/mac-address/{}",
        # guest access code
        GET_GUEST_ACCESS_CODE: "/api/guest",
        CREATE_GUEST_ACCESS_CODE: "/api/guest",
    }

    def __init__(self, client_secret: str, client_id: str, grant_type: str | None = None, host: str | None = None):
        self.client_secret = client_secret
        self.client_id = client_id
        self.grant_type = grant_type or CLEAR_PASS_SETTINGS["grant_type"]
        self.master_host = host or CLEAR_PASS_SETTINGS["master_host"]
        self.standby_host = host or CLEAR_PASS_SETTINGS["standby_host"]
        self._token: str | None = None
        self.lock_name = f"{CLEAR_PASS_LOCK_KEY}:{client_id}"
        self.token_name = f"{CLEAR_PASS_TOKEN_KEY}:{client_id}"
        # self.session = requests.Session()
        # retries = Retry(total=3,
        #                 backoff_factor=0.1,
        #                 status_forcelist=[500, 502, 503, 504],
        #                 method_whitelist=frozenset(['GET', 'POST']))
        # self.session.mount('https://', HTTPAdapter(max_retries=retries))

    @property
    def token(self) -> str:
        if is_redis_keep_token:
            _token = self._get_token_from_redis()
        else:
            _token = self._get_token_from_clear_pass()
        return _token

    def _get_token_from_clear_pass(self) -> str:
        if self._token is None:
            # get latest token
            self._token = self.get_token_from_clear_pass()
        assert self._token is not None
        return self._token

    def _get_token_from_redis(self) -> str:
        # get token from redis once unlock, in case other procession is resetting token
        _token = RedisHandler.get_token(lock_name=self.lock_name, token_name=self.token_name)
        if _token is None:
            self._reset_token_for_redis()
            # get token from redis once unlock, in case reset token failed in this
            # procession
            _token = RedisHandler.get_token(lock_name=self.lock_name, token_name=self.token_name)
        assert _token is not None
        return _token

    @property
    def headers(self) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.token}"}
        return headers

    def _get_master_url(self, request_name: str, format_data: str | None = None) -> str:
        if format_data:
            prefix = self.master_host + self.root[request_name]
            url = prefix.format(format_data)
        else:
            url = self.master_host + self.root[request_name]
        return url

    def _get_standby_url(self, request_name: str, format_data: str | None = None) -> str:
        if format_data:
            prefix = self.standby_host + self.root[request_name]
            url = prefix.format(format_data)
        else:
            url = self.standby_host + self.root[request_name]
        return url

    def _get_body(self, request_name: str, **kwargs: Any) -> str:
        body = request_body_mapping[request_name](kwargs)
        return body

    def _get_params(self, request_name: str, **kwargs: Any) -> str:
        params = request_params_mapping[request_name](kwargs)
        return params

    def _reset_token_for_redis(self) -> None:
        """
        try to reset token, exit if other procession is resetting
        :returns:
        :exception: `RedisLockTimeOutError`, token operation timeout
        """
        # try to acquire a lock
        if identifier := RedisHandler.acquire_lock_with_timeout(lock_name=self.lock_name):

            # get latest token
            _token = self.get_token_from_clear_pass()

            # try to update token and release lock
            if not RedisHandler.set_token_and_release_lock(
                lock_name=self.lock_name, identifier=identifier, token_name=self.token_name, token=_token
            ):
                time_cost = time.time() - float(identifier)
                logger.error(
                    f"request token timeout, lock_name:{self.lock_name}, "
                    f"identifier: {identifier}, clear_pass_token: {_token}, "
                    f"time cost: {time_cost} seconds"
                )
                raise RedisLockTimeOutError()

    def get_token_from_clear_pass(self) -> str:
        headers = {"content-type": "application/json"}
        body = {"grant_type": self.grant_type, "client_secret": self.client_secret, "client_id": self.client_id}
        try:
            response = self.clearpass_request(
                method="POST", url_params=LOGIN, headers=headers, json_data=body, timeout=TIMEOUT
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        if not response.ok:
            logger.error(generate_response_detail_info("get token of clear pass", response))
            response.raise_for_status()
        _token = response.json()["access_token"]
        return _token

    def _reset_token_from_clear_pass(self) -> None:
        self._token = self.get_token_from_clear_pass()

    def _validate(self, resp: requests.Response) -> requests.Response:
        if resp.status_code == 403:
            logger.warning(generate_response_detail_info("Failed to access clearpass", resp))
            if is_redis_keep_token:
                self._reset_token_for_redis()
            else:
                self._reset_token_from_clear_pass()
            resp.request.headers.update({"Authorization": f"Bearer {self.token}"})

            kwargs: Any = {"method": resp.request.method, "url": resp.request.url, "headers": resp.request.headers}

            if resp.request.method == "GET":
                response = requests.request(timeout=TIMEOUT, **kwargs)
            else:
                kwargs.update({"data": resp.request.body})
                response = requests.request(timeout=TIMEOUT, **kwargs)
            return response
        return resp

    def clearpass_request(
        self,
        method: str,
        url_params: str,
        headers: dict[str, str],
        timeout: int,
        format_data: str | None = None,
        params: str | None = None,
        json_data: Any = None,
        **kwargs: Any,
    ) -> requests.Response:
        master_url = self._get_master_url(url_params, format_data=format_data)
        standby_url = self._get_standby_url(url_params, format_data=format_data)
        try:
            resp = requests.request(
                method=method, url=master_url, params=params, json=json_data, headers=headers, timeout=timeout, **kwargs
            )
            return resp
        except Timeout:
            logger.warning(
                f"The master server: {self.master_host} maybe down, switch to the standby server: {self.standby_host}"
            )
            resp = requests.request(
                method=method,
                url=standby_url,
                params=params,
                json=json_data,
                headers=headers,
                timeout=timeout,
                **kwargs,
            )
            return resp

    @staticmethod
    def split_mac_address(all_mac_address_list: ListStr) -> list[ListStr]:
        count = 200
        return [all_mac_address_list[i : i + count] for i in range(0, len(all_mac_address_list), count)]

    def check_endpoint_in_allowlist(
        self, mac_address_list: ListStr, offset: int, vault_allowlist: str
    ) -> dict[str, ListStr | bool]:
        all_mac_address_list = self.split_mac_address(mac_address_list)
        in_allowlist = []
        for i in all_mac_address_list:
            try:
                response = self.clearpass_request(
                    method="GET",
                    headers=self.headers,
                    url_params=CHECK_ENDPOINT_IN_ALLOWLIST,
                    params=self._get_params(
                        request_name=CHECK_ENDPOINT_IN_ALLOWLIST,
                        mac_address_list=i,
                        offset=offset,
                        vault_allowlist=vault_allowlist,
                    ),
                    timeout=TIMEOUT,
                )
            except Timeout as exc:
                import traceback

                logger.warning(traceback.format_exc())
                raise exc

            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("check endpoint in allowlist of clear pass", response))
                response.raise_for_status()
            logger.info(generate_response_detail_info("clearpass was accessed successfully", response))
            current_in_allowlist = [i["mac_address"] for i in response.json()["_embedded"]["items"]]
            in_allowlist += current_in_allowlist
        return {"in_allowlist": in_allowlist, "status": True}

    def check_endpoint_in_clearpass(self, mac_address_list: list[str], offset: int) -> dict[str, ListStr | bool]:
        all_mac_address_list = self.split_mac_address(mac_address_list)
        in_allowlist = []
        for i in all_mac_address_list:
            try:
                response = self.clearpass_request(
                    method="GET",
                    headers=self.headers,
                    url_params=CHECK_ENDPOINT_IN_ALLOWLIST,
                    params=self._get_params(
                        request_name=CHECK_ENDPOINT_IN_CLEARPASS,
                        mac_address_list=i,
                        offset=offset,
                    ),
                    timeout=TIMEOUT,
                )
            except Timeout as exc:
                import traceback

                logger.warning(traceback.format_exc())
                raise exc

            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("check endpoint in allowlist of clear pass", response))
                response.raise_for_status()
            logger.info(generate_response_detail_info("clearpass was accessed successfully", response))
            current_in_allowlist = [i["mac_address"] for i in response.json()["_embedded"]["items"]]
            in_allowlist += current_in_allowlist
        return {"in_allowlist": in_allowlist, "status": True}

    def get_endpoint_info_in_clearpass(self, mac_address_list: list[str], offset: int) -> dict[str, dict[str, str]]:
        all_mac_address_list = self.split_mac_address(mac_address_list)
        mac_address_2_attributes = {}
        for i in all_mac_address_list:
            try:
                response = self.clearpass_request(
                    method="GET",
                    headers=self.headers,
                    url_params=CHECK_ENDPOINT_IN_ALLOWLIST,
                    params=self._get_params(
                        request_name=CHECK_ENDPOINT_IN_CLEARPASS,
                        mac_address_list=i,
                        offset=offset,
                    ),
                    timeout=TIMEOUT,
                )
            except Timeout as exc:
                import traceback

                logger.warning(traceback.format_exc())
                raise exc

            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("get endpoint info in allowlist of clear pass", response))
                response.raise_for_status()

            for info in response.json()["_embedded"]["items"]:
                attributes = info["attributes"]
                sorted_attributes = {k: attributes[k] for k in sorted(attributes.keys())}
                mac_address_2_attributes[info["mac_address"]] = sorted_attributes
        return mac_address_2_attributes

    def check_endpoint_allow_list_info(self, mac_address_list: ListStr, offset: int) -> dict[str, str | bool]:
        all_mac_address_list = self.split_mac_address(mac_address_list)
        allow_list_info = str()
        for i in all_mac_address_list:
            try:
                response = self.clearpass_request(
                    method="GET",
                    headers=self.headers,
                    url_params=CHECK_ENDPOINT_IN_ALLOWLIST,
                    params=self._get_params(
                        request_name=CHECK_ENDPOINT_IN_CLEARPASS,
                        mac_address_list=i,
                        offset=offset,
                    ),
                    timeout=TIMEOUT,
                )
            except Timeout as exc:
                import traceback

                logger.warning(traceback.format_exc())
                raise exc

            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("check endpoint allowlist info of clear pass", response))
                response.raise_for_status()
            current_allow_list_info = str()
            for info in response.json()["_embedded"]["items"]:
                endpoint_info = str()
                for key, value in info["attributes"].items():
                    # if key in [ALLOW_LIST, ALLOW_LIST_TICKET, ALLOW_LIST_CONTACT_DL]:
                    endpoint_info += f"'{key}': '{value}',\n"
                endpoint_info = f"{info['mac_address']}\n" + endpoint_info + "\n"
                current_allow_list_info += endpoint_info
            allow_list_info += current_allow_list_info

        return {"allow_list_info": allow_list_info, "status": True}

    def create_endpoint_in_allowlist_for_general(self, mac_address: str, attributes: dict[str, Any]) -> DictStrAny:

        try:
            response = self.clearpass_request(
                method="POST",
                url_params=CREATE_ENDPOINT_IN_ALLOWLIST,
                json_data={"mac_address": mac_address, "status": "Known", "attributes": attributes},
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("general create endpoint in allowlist of clear pass", response))
            response.raise_for_status()

        return response.json()

    def create_endpoint_in_allowlist(
        self, mac_address: str, vault_allowlist_ticket: str, vault_allowlist_contactdl: str
    ) -> DictStrAny:
        try:
            response = self.clearpass_request(
                method="POST",
                url_params=CREATE_ENDPOINT_IN_ALLOWLIST,
                json_data=self._get_body(
                    request_name=CREATE_ENDPOINT_IN_ALLOWLIST,
                    mac_address=mac_address,
                    vault_allowlist_ticket=vault_allowlist_ticket,
                    vault_allowlist_contactdl=vault_allowlist_contactdl,
                ),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("create endpoint in allowlist of clear pass", response))
            response.raise_for_status()

        return response.json()

    def update_endpoint_in_allowlist_for_general(self, mac_address: str, attributes: dict[str, Any]) -> DictStrAny:
        try:
            response = self.clearpass_request(
                method="PATCH",
                url_params=UPDATE_ENDPOINT_IN_ALLOWLIST,
                format_data=mac_address,
                json_data={"mac_address": mac_address, "status": "Known", "attributes": attributes},
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("update endpoint in allowlist of clear pass", response))
            response.raise_for_status()

        return response.json()

    def update_endpoint_in_allowlist(
        self, mac_address: str, vault_allowlist_ticket: str, vault_allowlist_contactdl: str
    ) -> DictStrAny:
        try:
            response = self.clearpass_request(
                method="PATCH",
                url_params=UPDATE_ENDPOINT_IN_ALLOWLIST,
                format_data=mac_address,
                json_data=self._get_body(
                    request_name=UPDATE_ENDPOINT_IN_ALLOWLIST,
                    vault_allowlist_ticket=vault_allowlist_ticket,
                    vault_allowlist_contactdl=vault_allowlist_contactdl,
                ),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("update endpoint in allowlist of clear pass", response))
            response.raise_for_status()

        return response.json()

    def remove_endpoint_in_allowlist(
        self, mac_address: str, vault_allowlist_ticket: str, vault_allowlist_contactdl: str
    ) -> DictStrAny:
        try:
            response = self.clearpass_request(
                method="PATCH",
                url_params=REMOVE_ENDPOINT_IN_ALLOWLIST,
                format_data=mac_address,
                json_data=self._get_body(
                    request_name=REMOVE_ENDPOINT_IN_ALLOWLIST,
                    vault_allowlist_ticket=vault_allowlist_ticket,
                    vault_allowlist_contactdl=vault_allowlist_contactdl,
                ),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("remove endpoint in allowlist of clear pass", response))
            response.raise_for_status()

        return response.json()

    def remove_endpoint_in_allowlist_for_general(self, mac_address: str, attributes: dict[str, Any]) -> DictStrAny:
        try:
            response = self.clearpass_request(
                method="PATCH",
                url_params=REMOVE_ENDPOINT_IN_ALLOWLIST,
                format_data=mac_address,
                json_data={"attributes": attributes},
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("remove endpoint in allowlist of clear pass", response))
            response.raise_for_status()

        return response.json()

    def trigger_coa_enforce_reauthentication(self, mac_address: str) -> DictStrAny:
        try:
            headers = {"content-type": "application/json"}

            response = self.clearpass_request(
                method="POST",
                url_params=TRIGGER_COA_ENFORCE_REAUTHENTICATION,
                json_data=self._get_body(request_name=TRIGGER_COA_ENFORCE_REAUTHENTICATION, mac_address=mac_address),
                headers=headers,
                timeout=TIMEOUT,
                auth=(
                    CLEAR_PASS_SETTINGS.get("trigger_coa_username", ""),
                    CLEAR_PASS_SETTINGS.get("trigger_coa_password", ""),
                ),
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("trigger coa enforce reauthentication of clear pass", response))
            response.raise_for_status()

        return response.json()

    def _date_format(self) -> str:
        date = datetime.datetime.now() + datetime.timedelta(days=-1)
        return f'{date.strftime("%Y-%m-%d")} 00:00:00+00'

    @retry(
        exceptions=Exception,
        tries=SYNC_ENDPOINT_RETRY_TIMES,
        delay=SYNC_ENDPOINT_DELAY_SECONDS,
    )
    def _get_sessions_list_and_next_link(
        self, nasipaddress: str | None = None, next_url: str | None = None
    ) -> tuple[list[DictStrAny], str | None]:
        if not next_url:
            response = self.clearpass_request(
                method="GET",
                headers=self.headers,
                url_params=GET_SESSIONS_BY_SWITCH_IP,
                params=self._get_params(
                    request_name=GET_SESSIONS_BY_SWITCH_IP, nasipaddress=nasipaddress, last_date=self._date_format()
                ),
                timeout=TIMEOUT * 10,
            )
        else:
            response = requests.get(headers=self.headers, url=next_url, timeout=TIMEOUT * 10)
        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get sessions by filtering switch ip", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info("clearpass was accessed successfully", response))
        sessions_list = [i for i in response.json()["_embedded"]["items"] if i["state"] == "active"]
        if next_link := response.json()["_links"].get("next"):
            return sessions_list, next_link["href"]
        return sessions_list, None

    def get_sessions_by_switch_ip(self, nasipaddress: str) -> list[DictStrAny]:
        try:
            sessions_list, next_url = self._get_sessions_list_and_next_link(nasipaddress=nasipaddress)
        except Exception:
            import traceback

            logger.error(traceback.format_exc())
            logger.error(f"Switch:{nasipaddress}, sync endpoint data from ClearPass timeout.")
            return []
        while next_url:
            try:
                _sessions_list, next_url = self._get_sessions_list_and_next_link(next_url=next_url)
                sessions_list.extend(_sessions_list)
            except Exception:
                import traceback

                logger.error(traceback.format_exc())
                logger.error(f"Switch:{nasipaddress}, sync endpoint data from ClearPass timeout.")
                break
        return sessions_list

    @retry(
        exceptions=Exception,
        tries=SYNC_ENDPOINT_RETRY_TIMES,
        delay=SYNC_ENDPOINT_DELAY_SECONDS,
    )
    def get_endpoint_group_by_mac(self, mac_address: str) -> DictStrAny | None:
        try:
            response = self.clearpass_request(
                method="GET",
                headers=self.headers,
                url_params=GET_ENDPOINT_GROUP_BY_MAC,
                format_data=mac_address,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)

        if not response.ok:
            logger.error(generate_response_detail_info("get endpoint group name by mac", response))
            if response.status_code == 404:
                return None
            response.raise_for_status()
        return response.json()

    @retry(
        exceptions=Exception,
        tries=GET_GUEST_ACCESS_CODE_RETRY_TIMES,
        delay=GET_GUEST_ACCESS_CODE_DELAY_SECONDS,
    )
    def _get_guest_access_code_and_next_link(self, next_url: str | None = None) -> tuple[list[str], str | None]:
        if not next_url:
            username = {"$regex": "^9\\d{8}$"}
            response = self.clearpass_request(
                method="GET",
                headers=self.headers,
                url_params=GET_GUEST_ACCESS_CODE,
                params=self._get_params(request_name=GET_GUEST_ACCESS_CODE, username=username),
                timeout=TIMEOUT * 10,
            )
        else:
            response = requests.get(headers=self.headers, url=next_url, timeout=TIMEOUT * 10)
        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get guest access code from ClearPass", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info("clearpass was accessed successfully", response))
        access_code_list = [i["username"] for i in response.json()["_embedded"]["items"]]
        if next_link := response.json()["_links"].get("next"):
            return access_code_list, next_link["href"]
        return access_code_list, None

    def get_guest_access_code(self) -> list[str]:
        try:
            access_code_list, next_url = self._get_guest_access_code_and_next_link()
        except Exception:
            import traceback

            logger.error(traceback.format_exc())
            logger.error(f"get guest access code from ClearPass timeout.")
            raise
        while next_url:
            try:
                _access_code_list, next_url = self._get_guest_access_code_and_next_link(next_url=next_url)
                access_code_list.extend(_access_code_list)
            except Exception:
                import traceback

                logger.error(traceback.format_exc())
                logger.error(f"next_url:{next_url}, get guest access code from ClearPass timeout.")
                raise
        return access_code_list

    @retry(
        exceptions=Exception,
        tries=CREATE_GUEST_ACCESS_CODE_RETRY_TIMES,
        delay=CREATE_GUEST_ACCESS_CODE_DELAY_SECONDS,
    )
    def create_guest_access_code(
        self, username: str, password: str, start_time: int, expire_time: int, notes: str
    ) -> str:
        try:
            response = self.clearpass_request(
                method="POST",
                url_params=CREATE_GUEST_ACCESS_CODE,
                json_data=self._get_body(
                    request_name=CREATE_GUEST_ACCESS_CODE,
                    username=username,
                    password=password,
                    start_time=start_time,
                    expire_time=expire_time,
                    notes=notes,
                ),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Exception:
            import traceback

            logger.error(traceback.format_exc())
            raise

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("create guest access code of clear pass", response))
            response.raise_for_status()
        access_code = response.json()["username"]
        logger.info(f"create guest access code: {access_code} successfully.")
        return access_code

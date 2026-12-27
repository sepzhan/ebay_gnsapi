import logging
import time
from typing import Any

import requests
import urllib3
from requests.exceptions import Timeout
from retry import retry
from urllib3.exceptions import InsecureRequestWarning

from gns_api.const import (
    DEFAULT_SNOW_LOCK_KEY,
    DEFAULT_SNOW_LOCK_PREFIX,
    DEFAULT_SNOW_TOKEN_KEY,
    DEFAULT_SNOW_TOKEN_PREFIX,
)
from gns_api.default_settings import api_settings as settings
from gns_api.exception import (
    IncidentTaskNumberIsNotCorrect,
    IncidentTicketNumberIsNotCorrect,
    RedisLockTimeOutError,
)
from gns_api.itsm import ITSMBase
from gns_api.structure import DictStrAny
from gns_api.utils import generate_response_detail_info

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)
SNOW_SETTINGS = settings.SNow
TIMEOUT = SNOW_SETTINGS.get("timeout", 5) or 5
LIGHTHOUSE_CALLER = "u_sa_ebay_lighthouse"
GET_INCIDENT_NUMBER_RETRY_TIMES = 3
GET_INCIDENT_NUMBER_DELAY_SECONDS = 1

GET_OAUTH_TOKEN = "get_oauth_token"
GET_CHANGE_REQUEST = "get_change_request"
CREATE_CHANGE_REQUEST = "create_change_request"
# GET_CHANGE_REQUEST_BY_CR_NUMBER = "get_change_request_by_cr_number"
# GET_CHANGE_REQUEST_BY_TRANSACTIONID = "get_change_request_by_transactionid"
UPDATE_CHANGE_REQUEST = "update_change_request"
GET_INCIDENT_TICKET = "get_incident_ticket"
CREATE_INCIDENT_TICKET = "create_incident_ticket"
UPDATE_INCIDENT_TICKET = "update_incident_ticket"
GET_INCIDENT_TASK = "get_incident_task"
CREATE_INCIDENT_TASK = "create_incident_task"
UPDATE_INCIDENT_TASK = "update_incident_task"
CREATE_STANDARD_REQUEST = "create_standard_request"

INCIDENT_TICKET_INIT_STATE = "New"
LIGHTHOUSE_REPORTER = "Lighthouse"
CORP_NETOPS = "Corp NetOps"
INCIDENT_TICKET_INIT_INCIDENT_CLASS = "Class 5"
RESTORE = "Restore"
INCIDENT_TASK_INIT_STATE = "Open"
ITSS_CORRECTIVE_ACTION = "ITSS Corrective action"
AUTOMATED_RECOVERY = "Automated recovery"
RESOLVED_BY_CALLER = "Closed/Resolved by Caller"
CLOSED_COMPLETE = "Closed Complete"
STATUS_RESOLVED = "Resolved"
STATUS_CANCELED = "Canceled"
STATUS_CLOSED = "Closed"
NO_FURTHER_ACTION_REQUIRED = "No Further Action Required"

SNOW_LOCK_KEY = (
    f"{SNOW_SETTINGS.get('redis_lock_prefix', DEFAULT_SNOW_LOCK_PREFIX) or DEFAULT_SNOW_LOCK_PREFIX}:"
    f"{SNOW_SETTINGS.get('redis_lock_key', DEFAULT_SNOW_LOCK_KEY) or DEFAULT_SNOW_LOCK_KEY}"
)
SNOW_TOKEN_KEY = (
    f"{SNOW_SETTINGS.get('redis_token_prefix', DEFAULT_SNOW_TOKEN_PREFIX) or DEFAULT_SNOW_TOKEN_PREFIX}:"
    f"{SNOW_SETTINGS.get('redis_token_key', DEFAULT_SNOW_TOKEN_KEY) or DEFAULT_SNOW_TOKEN_KEY}"
)

is_redis_keep_token = SNOW_SETTINGS.get("token_cache", None) == "redis"

if is_redis_keep_token:
    from gns_api.redis_handler import RedisHandler


class SNow(ITSMBase):  # pylint: disable=too-many-public-methods
    request_params_mapping: DictStrAny = {
        GET_CHANGE_REQUEST: lambda x: {
            "sysparm_query": x["sysparm_query"],
            "sysparm_display_value": True,
            "sysparm_exclude_reference_link": True,
        },
        # GET_CHANGE_REQUEST_BY_CR_NUMBER: lambda x: {"sysparm_query": f"number={x['cr_number']}"},
        # GET_CHANGE_REQUEST_BY_TRANSACTIONID: lambda x: {
        #     "sysparm_query": f"x_ebay_message_bus_msb_transaction_id={x['transactionid']}"}
        GET_INCIDENT_TICKET: lambda x: {
            "sysparm_query": x["sysparm_query"],
            "sysparm_display_value": True,
            "sysparm_exclude_reference_link": True,
        },
        GET_INCIDENT_TASK: lambda x: {
            "sysparm_query": x["sysparm_query"],
            "sysparm_display_value": True,
            "sysparm_exclude_reference_link": True,
        },
    }

    root = {
        GET_CHANGE_REQUEST: "/api/now/table/change_request",
        # GET_CHANGE_REQUEST_BY_CR_NUMBER: "/api/now/table/change_request",
        # GET_CHANGE_REQUEST_BY_TRANSACTIONID: "/api/now/table/change_request",
        CREATE_CHANGE_REQUEST: "/api/message/send",
        UPDATE_CHANGE_REQUEST: "/api/message/send",
        GET_INCIDENT_TICKET: "/api/now/table/incident",
        CREATE_INCIDENT_TICKET: "/api/message/send",
        UPDATE_INCIDENT_TICKET: "/api/message/send",
        GET_INCIDENT_TASK: "/api/now/table/incident_task",
        CREATE_INCIDENT_TASK: "/api/message/send",
        UPDATE_INCIDENT_TASK: "/api/message/send",
        CREATE_STANDARD_REQUEST: "/api/message/send",
        GET_OAUTH_TOKEN: "/oauth_token.do",
    }

    def __init__(  # pylint: disable=too-many-arguments, too-many-positional-arguments
        self,
        user: str | None = None,
        password: str | None = None,
        host: str | None = None,
        vip_host: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        grant_type: str | None = None,
    ):
        self.user = user or SNOW_SETTINGS["user_name"]
        self.password = password or SNOW_SETTINGS["password"]
        self.host = host or SNOW_SETTINGS["host"]
        self.vip_host = vip_host or SNOW_SETTINGS["vip_host"]
        self.client_id = client_id or SNOW_SETTINGS["client_id"]
        self.client_secret = client_secret or SNOW_SETTINGS["client_secret"]
        self.grant_type = grant_type or SNOW_SETTINGS["grant_type"]
        self._token: str | None = None

    @property
    def token(self) -> str:
        if is_redis_keep_token:
            _token = self._get_token_from_redis()
        else:
            _token = self._get_token_from_snow()
        return _token

    def _get_token_from_snow(self) -> str:
        if self._token is None:
            # get latest token
            self._token = self.get_token_from_snow()
        assert self._token is not None
        return self._token

    def _get_token_from_redis(self) -> str:
        # get token from redis once unlock, in case other procession is resetting token
        _token = RedisHandler.get_token(
            lock_name=SNOW_LOCK_KEY, token_name=SNOW_TOKEN_KEY
        )  # pylint: disable=possibly-used-before-assignment
        if _token is None:
            self._reset_token_for_redis()
            # get token from redis once unlock, in case reset token failed in this
            # procession
            _token = RedisHandler.get_token(lock_name=SNOW_LOCK_KEY, token_name=SNOW_TOKEN_KEY)
            logger.info("after _reset_token_for_redis _token: %s", _token)
        assert _token is not None
        return _token

    def _reset_token_for_redis(self) -> None:
        """
        try to reset token, exit if other procession is resetting
        :returns:
        :exception: `RedisLockTimeOutError`, token operation timeout
        """
        # try to acquire a lock
        if identifier := RedisHandler.acquire_lock_with_timeout(lock_name=SNOW_LOCK_KEY):

            # get latest token
            _token = self.get_token_from_snow()
            # try to update token and release lock
            if not RedisHandler.set_token_and_release_lock(
                lock_name=SNOW_LOCK_KEY, identifier=identifier, token_name=SNOW_TOKEN_KEY, token=_token
            ):
                time_cost = time.time() - float(identifier)
                logger.error(
                    f"request token timeout, lock_name:{SNOW_LOCK_KEY}, "
                    f"identifier: {identifier}, snow_token: {_token}, "
                    f"time cost: {time_cost} seconds"
                )
                raise RedisLockTimeOutError()

    def get_token_from_snow(self) -> str:
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        body = {
            "grant_type": self.grant_type,
            "client_secret": self.client_secret,
            "client_id": self.client_id,
            "username": self.user,
            "password": self.password,
        }
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=GET_OAUTH_TOKEN),
                data=body,
                headers=headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        action_description = "get oauth token of SNow"
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()

        _token = response.json()["access_token"]
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return _token

    def _reset_token_from_snow(self) -> None:
        self._token = self.get_token_from_snow()

    def _validate(self, action_description: str, resp: requests.Response) -> requests.Response:
        if resp.status_code == 401:
            logger.warning(generate_response_detail_info(f"warning request for {action_description}", resp))
            if is_redis_keep_token:
                self._reset_token_for_redis()
            else:
                self._reset_token_from_snow()
            resp.request.headers.update({"Authorization": f"Bearer {self.token}"})

            kwargs: Any = {"method": resp.request.method, "url": resp.request.url, "headers": resp.request.headers}

            if resp.request.method == "GET":
                response = requests.request(timeout=TIMEOUT, verify=False, **kwargs)
            else:
                kwargs.update({"data": resp.request.body})
                response = requests.request(timeout=TIMEOUT, verify=False, **kwargs)
            logger.info(generate_response_detail_info(f"Refreshed SNow token and {action_description}", response))
            return response
        elif resp.status_code != 200:
            logger.error(generate_response_detail_info(f"error request for for {action_description}", resp))
            resp.raise_for_status()
        return resp

    @property
    def headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.token}"}
        return headers

    def _get_url(self, request_name: str) -> str:
        if "get" in request_name:
            url = self.host + self.root[request_name]
        else:
            url = self.vip_host + self.root[request_name]
        return url

    def _get_params(self, request_name: str, **kwargs: Any) -> dict[str, str]:
        params = self.request_params_mapping[request_name](kwargs)
        return params

    def get_change_request(self, sysparm_query: str) -> DictStrAny:  # pylint: disable=arguments-differ
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_CHANGE_REQUEST),
                headers=self.headers,
                params=self._get_params(request_name=GET_CHANGE_REQUEST, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get change request info of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    # def get_change_request_by_cr_number(self, cr_number: str) -> DictStrAny:
    #     try:
    #         response = requests.get(
    #             url=self._get_url(request_name=GET_CHANGE_REQUEST_BY_CR_NUMBER),
    #             headers=self.headers,
    #             params=self._get_params(request_name=GET_CHANGE_REQUEST_BY_CR_NUMBER, cr_number=cr_number),
    #             timeout=TIMEOUT * 5,
    #         )
    #     except Timeout as exc:
    #         import traceback
    #         logger.warning(traceback.format_exc())
    #         raise exc
    #     if not response.ok:
    #         logger.error(generate_response_detail_info("Get cr info of SNow", response))
    #         response.raise_for_status()
    #     return response.json()
    #
    # def get_change_request_by_transactionid(self, transactionid: str) -> DictStrAny:
    #     try:
    #         response = requests.get(
    #             url=self._get_url(request_name=GET_CHANGE_REQUEST_BY_TRANSACTIONID),
    #             headers=self.headers,
    #             params=self._get_params(request_name=GET_CHANGE_REQUEST_BY_TRANSACTIONID, transactionid=transactionid),
    #             timeout=TIMEOUT * 5,
    #         )
    #     except Timeout as exc:
    #         import traceback
    #         logger.warning(traceback.format_exc())
    #         raise exc
    #     if not response.ok:
    #         logger.error(generate_response_detail_info("Get cr info of SNow", response))
    #         response.raise_for_status()
    #     return response.json()

    def create_change_request(self, body: DictStrAny) -> DictStrAny:  # pylint: disable=arguments-differ
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=CREATE_CHANGE_REQUEST),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "create change request of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    def update_change_request(self, body: DictStrAny) -> DictStrAny:
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=UPDATE_CHANGE_REQUEST),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "update change request of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    def get_incident_ticket(self, sysparm_query: str) -> DictStrAny:  # pylint: disable=arguments-differ
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_INCIDENT_TICKET),
                headers=self.headers,
                params=self._get_params(request_name=GET_INCIDENT_TICKET, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get incident ticket of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    def create_incident_ticket(self, body: DictStrAny) -> str:  # pylint: disable=arguments-differ
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=CREATE_INCIDENT_TICKET),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "create incident ticket of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()["transactionid"]

    def update_incident_ticket(self, body: DictStrAny) -> DictStrAny:
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=UPDATE_INCIDENT_TICKET),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "update incident ticket of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    def get_incident_ticket_status(self, sysparm_query: str) -> str:
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_INCIDENT_TICKET),
                headers=self.headers,
                params=self._get_params(request_name=GET_INCIDENT_TICKET, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get incident ticket status of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        try:
            status = response.json()["result"][0]["state"]
        except IndexError as exc:
            raise IncidentTicketNumberIsNotCorrect() from exc
        return status

    @retry(
        exceptions=Exception,
        tries=GET_INCIDENT_NUMBER_RETRY_TIMES,
        delay=GET_INCIDENT_NUMBER_DELAY_SECONDS,
    )
    def get_incident_ticket_number(self, sysparm_query: str) -> str:
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_INCIDENT_TICKET),
                headers=self.headers,
                params=self._get_params(request_name=GET_INCIDENT_TICKET, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get incident ticket number of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        try:
            incident_ticket_num = response.json()["result"][0]["number"]
            if not incident_ticket_num:
                raise IncidentTicketNumberIsNotCorrect(f"Can't get incident ticket number: {incident_ticket_num}")
        except IndexError as exc:
            raise IncidentTicketNumberIsNotCorrect() from exc
        return incident_ticket_num

    def resolve_incident_ticket(
        self, incident_ticket_no: str, status_reason: str = NO_FURTHER_ACTION_REQUIRED, is_flow_exception: bool = False
    ) -> DictStrAny:
        if is_flow_exception:
            return self.change_incident_ticket_status(
                incident_ticket_no, status=STATUS_RESOLVED, status_reason="", close_code=RESOLVED_BY_CALLER
            )
        return self.change_incident_ticket_status(
            incident_ticket_no, status=STATUS_RESOLVED, status_reason=status_reason, close_code=AUTOMATED_RECOVERY
        )

    # def cancelled_incident_ticket(self, incident_ticket_no: str) -> DictStrAny:
    #     return self.change_incident_ticket_status(
    #         incident_ticket_no, status=STATUS_CANCELED, status_reason="", close_code=""
    #     )

    def change_incident_ticket_status(
        self, incident_ticket_no: str, status: str, status_reason: str, close_code: str
    ) -> DictStrAny:
        try:
            response = self.get_incident_ticket(f"number={incident_ticket_no}")
            transaction_id = response["result"][0]["x_ebay_message_bus_msb_transaction_id"]
        except IndexError as exc:
            raise IncidentTicketNumberIsNotCorrect(f"incident ticket {incident_ticket_no} is not correct") from exc
        update_incident_ticket_info = {
            "state": status,
            "close_code": close_code,
            "close_notes": status_reason,
            "transactionid": transaction_id,
        }
        body = SNOW_SETTINGS["request_body_mapping"]["update_incident_ticket"](update_incident_ticket_info)
        return self.update_incident_ticket(body)

    def is_incident_ticket_resolve(self, incident_ticket_num: str) -> bool:
        status = self.get_incident_ticket_status(f"number={incident_ticket_num}")
        return status == STATUS_CLOSED

    def get_incident_task(self, sysparm_query: str) -> DictStrAny:  # pylint: disable=arguments-differ
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_INCIDENT_TASK),
                headers=self.headers,
                params=self._get_params(request_name=GET_INCIDENT_TASK, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get incident task of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    def create_incident_task(self, body: DictStrAny) -> str:  # pylint: disable=arguments-differ
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=CREATE_INCIDENT_TASK),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "create incident task of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()["transactionid"]

    def update_incident_task(self, body: DictStrAny) -> DictStrAny:
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=UPDATE_INCIDENT_TASK),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "update incident task of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    @retry(
        exceptions=Exception,
        tries=GET_INCIDENT_NUMBER_RETRY_TIMES,
        delay=GET_INCIDENT_NUMBER_DELAY_SECONDS,
    )
    def get_incident_task_number(self, sysparm_query: str) -> str:  # pylint: disable=arguments-differ
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_INCIDENT_TASK),
                headers=self.headers,
                params=self._get_params(request_name=GET_INCIDENT_TASK, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get incident task number of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        try:
            incident_task_num = response.json()["result"][0]["number"]
        except IndexError as exc:
            raise IncidentTaskNumberIsNotCorrect() from exc
        return incident_task_num

    def get_incident_task_status(self, sysparm_query: str) -> str:
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_INCIDENT_TASK),
                headers=self.headers,
                params=self._get_params(request_name=GET_INCIDENT_TASK, sysparm_query=sysparm_query),
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get incident task status of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        try:
            status = response.json()["result"][0]["state"]
        except IndexError as exc:
            raise IncidentTaskNumberIsNotCorrect() from exc
        return status

    def is_incident_task_resolve(self, incident_task_num: str) -> bool:
        status = self.get_incident_task_status(f"number={incident_task_num}")
        return status == CLOSED_COMPLETE

    def get_asset_details_by_passing_endpoint_name(  # pylint: disable=invalid-name
        self, endpoint_names: str  # pylint: disable=unused-argument
    ) -> list[DictStrAny] | None:
        ...
        # try:
        #     response = requests.get(
        #         url=self._get_url(request_name=GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME),
        #         headers=self.headers,
        #         params=self._get_params(
        #             request_name=GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME, endpoint_names=endpoint_names
        #         ),
        #         timeout=TIMEOUT * 12,
        #     )
        # except Timeout as exc:
        #     import traceback
        #
        #     logger.warning(traceback.format_exc())
        #     raise exc
        # response = self._validate(response)
        # if not response.ok:
        #     logger.error(generate_response_detail_info("get asset details by passing endpoint name", response))
        #     response.raise_for_status()
        # return response.json()["entries"]

    def create_standard_request(self, body: DictStrAny) -> DictStrAny:  # pylint: disable=arguments-differ
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.post(
                url=self._get_url(request_name=CREATE_STANDARD_REQUEST),
                json=body,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "create standard request of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))
        return response.json()

    def get_req_number(self, uri: str) -> str:  # pylint: disable=arguments-differ
        try:
            urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"  # type: ignore  # pylint: disable=no-member
            response = requests.get(
                url=uri,
                headers=self.headers,
                timeout=TIMEOUT * 5,
                verify=False,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        action_description = "get REQ number of SNow"
        response = self._validate(action_description, response)
        if not response.ok:
            logger.error(generate_response_detail_info(f"{action_description} failed", response))
            response.raise_for_status()

        result = response.json()["result"]
        logger.info(generate_response_detail_info(f"{action_description} successfully", response))

        return result

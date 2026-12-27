import logging
import time
from datetime import datetime, timedelta
from typing import Any
from urllib import parse

import requests
import urllib3
from requests.exceptions import Timeout
from urllib3.exceptions import InsecureRequestWarning

from gns_api.const import (
    DEFAULT_SMART_IT_LOCK_KEY,
    DEFAULT_SMART_IT_LOCK_PREFIX,
    DEFAULT_SMART_IT_TOKEN_KEY,
    DEFAULT_SMART_IT_TOKEN_PREFIX,
    STATUS_COMPLETED,
    STATUS_RESOLVED,
)
from gns_api.default_settings import api_settings as settings
from gns_api.exception import (
    CrNumberIsNotCorrect,
    IncidentTicketNumberIsNotCorrect,
    RedisLockTimeOutError,
    WorkOderTicketNumberIsNotCorrect,
)
from gns_api.itsm import ITSMBase
from gns_api.structure import DictStrAny
from gns_api.utils import generate_response_detail_info

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)

SMART_IT_SETTINGS = settings.SMART_IT
if (SMART_IT_BODY_TEMPLATE := SMART_IT_SETTINGS.get("templates", None)) is None:
    raise ImportError("'templates' should clarify inner the GNS_API_SETTINGS['SMART_IT'] in the settings.py")
is_redis_keep_token = bool(SMART_IT_SETTINGS.get("token_cache", None) == "redis")

if is_redis_keep_token:
    from gns_api.redis_handler import RedisHandler

SMART_IT_LOCK_KEY = (
    f"{SMART_IT_SETTINGS.get('redis_lock_prefix', DEFAULT_SMART_IT_LOCK_PREFIX) or DEFAULT_SMART_IT_LOCK_PREFIX}:"
    f"{SMART_IT_SETTINGS.get('redis_lock_key', DEFAULT_SMART_IT_LOCK_KEY) or DEFAULT_SMART_IT_LOCK_KEY}"
)
SMART_IT_TOKEN_KEY = (
    f"{SMART_IT_SETTINGS.get('redis_token_prefix', DEFAULT_SMART_IT_TOKEN_PREFIX) or DEFAULT_SMART_IT_TOKEN_PREFIX}:"
    f"{SMART_IT_SETTINGS.get('redis_token_key', DEFAULT_SMART_IT_TOKEN_KEY) or DEFAULT_SMART_IT_TOKEN_KEY}"
)

TIMEOUT = SMART_IT_SETTINGS.get("timeout", 5) or 5

LIGHTHOUSE_FLOW = "lighthouse_flow"
LIGHTHOUSE = "lighthouse"

CREATE_INCIDENT_TICKET = "create_incident_ticket"
CREATE_INCIDENT_TICKET_FOR_SELF_HEALING = "create_incident_ticket_for_self_healing"
CREATE_WORK_ORDER = "create_work_order"
CREATE_CHANGE_REQUEST_FOR_QUICK_ALLOW_LIST = "create_change_request_for_quick_allow_list"
create_incident_ticket_template = SMART_IT_BODY_TEMPLATE.get(CREATE_INCIDENT_TICKET, None)
create_incident_ticket_template_for_self_healing = SMART_IT_BODY_TEMPLATE.get(
    CREATE_INCIDENT_TICKET_FOR_SELF_HEALING, None
)
create_work_order_template = SMART_IT_BODY_TEMPLATE.get(CREATE_WORK_ORDER, None)
create_change_request_for_quick_allow_list = SMART_IT_BODY_TEMPLATE.get(
    CREATE_CHANGE_REQUEST_FOR_QUICK_ALLOW_LIST, None
)
REQUESTOR_ID = create_change_request_for_quick_allow_list["Requestor ID"]

NO_FURTHER_ACTION_REQUIRED = "No Further Action Required"

ADD_NOTE_TO_INCIDENT_TICKET = "add_note_to_incident_ticket"
ADD_WORK_ORDER_TO_INCIDENT_TICKET = "add_work_order_to_incident_ticket"
ADD_INCIDENT_TICKET_TO_WORK_ORDER = "add_incident_ticket_to_work_order"
CHANGE_INCIDENT_TICKET_STATUS = "change_incident_ticket_status"
CHANGE_INCIDENT_TICKET_ASSIGNEE = "change_incident_ticket_assignee"
CHECK_WORK_ORDER_STATUS = "check_work_order_status"
CHECK_INCIDENT_TICKET_STATUS = "check_incident_ticket_status"
GET_INCIDENT_REQUEST_ID = "get_incident_request_id"
CR_QUERY = "cr_query"
GROUP_CHECK = "group_check"
GET_CHANGE_REQUEST = "get_change_request"
GET_CR_COORDINATOR = "get_cr_coordinator"
CREATE_CHANGE_REQUEST = "create_change_request"
CREATE_CHANGE_REQUEST_NOTE = "create_change_request_note"
GET_RECONCILIATION_ID = "get_reconciliation_id"
CREATE_CHANGE_REQUEST_CI01 = "create_change_request_ci01"
CREATE_CHANGE_REQUEST_CI02 = "create_change_request_ci02"
CHANGE_CR_STATUS_TO_IN_PROGRESS = "change_cr_status_to_in_progress"
CHANGE_CR_STATUS_TO_COMPLETED = "change_cr_status_to_completed"
CHANGE_CR_STATUS_TO_CLOSED = "change_cr_status_to_closed"
CHANGE_CR_STATUS_TO_CANCELLED = "change_cr_status_to_cancelled"
CHANGE_CR_STATUS = "change_cr_status"
CHANGE_CR_DESCRIPTION = "change_cr_description"
CHANGE_CR_DESCRIPTION_FOR_ADD = "change_cr_description_for_add"
CHANGE_CR_DESCRIPTION_FOR_REMOVE = "change_cr_description_for_remove"
GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME = "get_asset_details_by_passing_endpoint_name"

request_body_mapping: DictStrAny = {
    CREATE_WORK_ORDER: lambda x: {
        "values": {
            "Summary": x["summary"],
            "Detailed Description": x["description"],
            "Customer Company": "eBay, Inc.",
            "Product Cat Tier 1(2)": x.get("tier_1", "Network"),
            "Product Cat Tier 2 (2)": x.get("tier_2", "Connectivity"),
            "Product Cat Tier 3 (2)": x.get("tier_3", "Circuit"),
            **create_work_order_template,
        }
    },
    CREATE_INCIDENT_TICKET: lambda x: {
        "values": {
            "Description": x["summary"],
            "Detailed_Decription": x["description"],
            "Reported Source": "Other",
            "z1D_Action": "CREATE",
            "Product Categorization Tier 1": x.get("tier_1", "Network"),
            "Product Categorization Tier 2": x.get("tier_2", "Connectivity"),
            "Product Categorization Tier 3": x.get("tier_3", "Circuit"),
            **create_incident_ticket_template,
        }
    },
    CREATE_INCIDENT_TICKET_FOR_SELF_HEALING: lambda x: {
        "values": {
            "Description": x["summary"],
            "Detailed_Decription": x["description"],
            "Reported Source": "Other",
            "z1D_Action": "CREATE",
            "Product Categorization Tier 1": x.get("tier_1", "Network"),
            "Product Categorization Tier 2": x.get("tier_2", "Connectivity"),
            "Product Categorization Tier 3": x.get("tier_3", "Circuit"),
            **create_incident_ticket_template_for_self_healing,
        }
    },
    ADD_NOTE_TO_INCIDENT_TICKET: lambda x: {
        "values": {
            "Status": "Enabled",
            "Detailed Description": x["note"],
            "Communication Source": "Web",
            "Work Log Type": "General Information",
            "Incident Number": x["incident_ticket_num"],
            "Secure Work Log": "No",
            "View Access": "Public",
        }
    },
    ADD_INCIDENT_TICKET_TO_WORK_ORDER: lambda x: {
        "values": {
            "Request ID01": x["work_order_num"],
            "Request ID02": x["incident_ticket_num"],
            "Request Description01": x["summary"],
            "Association Type01": "Related to",
            "Request Type01": "Work Order",
            "Form Name02": "HPD:Help Desk",
            "Form Name01": "WOI:WorkOrder",
            "Status": "Enabled",
        }
    },
    ADD_WORK_ORDER_TO_INCIDENT_TICKET: lambda x: {
        "values": {
            "Request ID01": x["incident_ticket_num"],
            "Request ID02": x["work_order_num"],
            "Request Description01": x["summary"],
            "Association Type01": "Related to",
            "Request Type01": "Incident",
            "Form Name02": "WOI:WorkOrder",
            "Form Name01": "HPD:Help Desk",
            "Status": "Enabled",
        }
    },
    CHANGE_INCIDENT_TICKET_STATUS: lambda x: {
        "values": {"Status": x["status"], "Status_Reason": x["status_reason"], "Resolution": "Resolve through Rest API"}
    },
    CHANGE_INCIDENT_TICKET_ASSIGNEE: lambda x: {
        "values": {"Status": "Assigned", "Assignee": x["user_name"], "Assignee Login ID": x["login_id"]}
    },
    CREATE_CHANGE_REQUEST: lambda x: {
        "values": {
            "Requestor ID": REQUESTOR_ID,
            "Detailed Description": x["description"],
            "z1D_Action": "CREATE",
            "Company": "eBay, Inc.",
            "EBAY_SAFE Process Review": "NO",
            "Does this change require communication to be distributed?": "No",
            "TemplateID": x["template_id"],
            "Status": "Request For Authorization",
            "Scheduled Start Date": x["scheduled_start_date"],
            "Scheduled End Date": x["scheduled_end_date"],
        }
    },
    CREATE_CHANGE_REQUEST_NOTE: lambda x: {
        "values": {
            "Detailed Description": x["note"],
            "Infrastructure Change ID": x["infrastructure_change_id"],
            "Work Log Type": "General Information",
            "View Access": "Public",
        }
    },
    CREATE_CHANGE_REQUEST_CI01: lambda x: {
        "values": {
            "Form Name01": "AST:ComputerSystem",
            "Form Name02": "CHG:Infrastructure Change",
            "Request ID01": x["reconciliation_id"],
            "Request ID02": x["infrastructure_change_id"],
            "Request Description01": "Relating to Change",
            "Association Type01": "Related to",
            "Request Type01": "Configuration Item",
        }
    },
    CREATE_CHANGE_REQUEST_CI02: lambda x: {
        "values": {
            "Form Name01": "CHG:Infrastructure Change",
            "Form Name02": "AST:ComputerSystem",
            "Request ID01": x["infrastructure_change_id"],
            "Request ID02": x["reconciliation_id"],
            "Request Description01": "Relating to Change",
            "Association Type01": "Related to",
            "Request Type01": "Configuration Item",
        }
    },
    CHANGE_CR_STATUS_TO_IN_PROGRESS: lambda x: {
        "values": {
            "Company": "eBay, Inc.",
            "Change Request Status": "Implementation In Progress",
            "Actual Start Date": x["actual_start_date"],
        }
    },
    CHANGE_CR_STATUS_TO_COMPLETED: lambda x: {
        "values": {
            "Change Request Status": "Completed",
            "Status Reason": "Final Review Complete",
            "Actual End Date": x["actual_end_date"],
        }
    },
    CHANGE_CR_STATUS_TO_CLOSED: lambda x: {
        "values": {"Change Request Status": "Closed", "Status Reason": "Successful"}
    },
    CHANGE_CR_STATUS_TO_CANCELLED: lambda x: {
        "values": {"Company": "eBay, Inc.", "Change Request Status": "Cancelled"}
    },
    CHANGE_CR_DESCRIPTION: lambda x: {"values": {"Detailed Description": x["description"]}},
}

request_params_mapping: DictStrAny = {
    GET_INCIDENT_REQUEST_ID: lambda x: {
        "q": f"'Incident Number'=\"{x['incident_ticket_num']}\"",
        "fields": "values(Request ID)",
    },
    CREATE_WORK_ORDER: lambda x: {"fields": "values(WorkOrder_ID)"},
    CHECK_WORK_ORDER_STATUS: lambda x: {
        "q": f"'Work Order ID'=\"{x['work_order_num']}\"",
        "fields": "values(Status)",
    },
    CHECK_INCIDENT_TICKET_STATUS: lambda x: {
        "q": f"'Incident Number'=\"{x['incident_ticket_num']}\"",
        "fields": "values(Status)",
    },
    CREATE_INCIDENT_TICKET: lambda x: {"fields": "values(Incident Number)"},
    CR_QUERY: lambda x: {
        "fields": "values(Scheduled Start Date,Scheduled End Date)",
        "q": f"'Infrastructure Change ID'=\"{x['cr_number']}\"",
    },
    GROUP_CHECK: lambda x: {
        "fields": "values(Login ID)",
        "q": f"'Support Group ID'=\"{x['group_id']}\"  AND 'Login ID'=\"{x['login_id']}\"  AND 'Status'=\"Enabled\"",
    },
    GET_CHANGE_REQUEST: lambda x: {"q": f"'Change_Entry_ID'=\"{x['change_entry_id']}\""},
    CREATE_CHANGE_REQUEST: lambda x: {"fields": "values()"},
    GET_RECONCILIATION_ID: lambda x: {
        "q": f"'Name'=\"{x['hostname']}\" AND 'Data Set Id' = \"BMC.ASSET\"",
        "fields": "values(Reconciliation Identity)",
    },
    CREATE_CHANGE_REQUEST_CI01: lambda x: {"fields": "values()"},
    CREATE_CHANGE_REQUEST_CI02: lambda x: {"fields": "values()"},
    GET_CR_COORDINATOR: lambda x: {"q": f"'Infrastructure Change ID'=\"{x['infrastructure_change_id']}\""},
    GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME: lambda x: {
        "q": f'((\'DNS Host Name\' in ({x["endpoint_names"]})) AND (\'Data Set Id\' = "BMC.ASSET") '
        f"AND ('AssetLifecycleStatus' = \"Deployed\"))",
        "fields": "values(Name,Owner_contact,Primary Capability)",
    },
}

cr_description_mapping: DictStrAny = {
    CHANGE_CR_DESCRIPTION_FOR_ADD: lambda x: f"""
****Change Communication
- No impact. This is to add allowlist for endpoints


****Change Planning/Pre-Steps
- Preparing the MAC address list

****Change Execution/Implementation Plan
- Endpoint MAC addresses to be added using ClearPass API:
{x["need_create_in_allowlist"]}

- Endpoint MAC addresses to be updated using ClearPass API:
{x["need_update_in_allowlist"]}

- Endpoint attributes to be assigned:
"Ginza-Allowlist": "true",
"Ginza-Allowlist-Ticket": "{x["vault_allowlist_ticket"]}"
"Ginza-Allowlist-ContactDL": "{x["vault_allowlist_contactdl"]}"


****Checkpoint

- After adding the MAC addresses

****Rollback Steps
- Login lvs-clras-101 via a bastion
- Go to Policy Manager->Configuration->Identity->Endpoints, remove the new added MAC addresses:
{x["need_create_in_allowlist"]}

- Endpoint MAC addresses to be updated:
{x["need_update_in_allowlist"]}

- Endpoint attributes to be assigned:
{x["allow_list_info"]}


****Post Implementation/Verification Steps

- Verify endpoint attributes using ClearPass API""",
    CHANGE_CR_DESCRIPTION_FOR_REMOVE: lambda x: f"""
****Change Communication
- No impact. This is to remove allowlist for endpoints


****Change Planning/Pre-Steps
- Preparing the MAC address list

****Change Execution/Implementation Plan
- Endpoint MAC addresses to be removed using ClearPass API:
{x["mac_address_list"]}

- Endpoint attributes to be assigned:
"Ginza-Allowlist": "false",
"Ginza-Allowlist-Ticket": "{x["vault_allowlist_ticket"]}"
"Ginza-Allowlist-ContactDL": "{x["vault_allowlist_contactdl"]}"


****Checkpoint

- After removing the MAC addresses

****Rollback Steps
- Login lvs-clras-101 via a bastion
- Go to Policy Manager->Configuration->Identity->Endpoints, remove the new removed MAC addresses:
{x["mac_address_list"]}

- Endpoint attributes to be assigned:
{x["allow_list_info"]}


****Post Implementation/Verification Steps

- Verify endpoint attributes using ClearPass API""",
}


class SmartIt(ITSMBase):
    root = {
        "login": "/api/jwt/login",
        CREATE_INCIDENT_TICKET: "/api/arsys/v1/entry/HPD:IncidentInterface_Create",
        CREATE_WORK_ORDER: "/api/arsys/v1/entry/WOI:WorkOrderInterface_Create",
        ADD_INCIDENT_TICKET_TO_WORK_ORDER: "/api/arsys/v1/entry/HPD:Associations",
        ADD_WORK_ORDER_TO_INCIDENT_TICKET: "/api/arsys/v1/entry/WOI:Associations",
        CHANGE_INCIDENT_TICKET_STATUS: "/api/arsys/v1/entry/HPD:IncidentInterface/{}",
        CHANGE_INCIDENT_TICKET_ASSIGNEE: "/api/arsys/v1/entry/HPD:IncidentInterface/{}",
        CHECK_WORK_ORDER_STATUS: "/api/arsys/v1/entry/WOI:WorkOrder",
        CHECK_INCIDENT_TICKET_STATUS: "/api/arsys/v1/entry/HPD:Help Desk",
        GET_INCIDENT_REQUEST_ID: "/api/arsys/v1/entry/HPD:IncidentInterface",
        ADD_NOTE_TO_INCIDENT_TICKET: "/api/arsys/v1/entry/HPD:WorkLog",
        CR_QUERY: "/api/arsys/v1/entry/CHG:Infrastructure Change",
        GROUP_CHECK: "/api/arsys/v1/entry/CTM:Support Group Association",
        GET_CHANGE_REQUEST: "/api/arsys/v1/entry/CHG:ChangeInterface",  # get cr & cr coordinator
        CREATE_CHANGE_REQUEST: "/api/arsys/v1/entry/CHG:ChangeInterface_Create",
        CREATE_CHANGE_REQUEST_NOTE: "/api/arsys/v1/entry/CHG:WorkLog",
        GET_RECONCILIATION_ID: "/api/arsys/v1/entry/AST:BaseElement",
        CREATE_CHANGE_REQUEST_CI01: "/api/arsys/v1/entry/CHG:Associations",
        CREATE_CHANGE_REQUEST_CI02: "/api/arsys/v1/entry/AST:CMDB Associations",
        CHANGE_CR_STATUS: "/api/arsys/v1/entry/CHG:ChangeInterface/{}|{}",
        GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME: "/api/arsys/v1/entry/AST:ComputerSystem",
    }

    def __init__(self, user: str | None = None, password: str | None = None, host: str | None = None):
        self.user = user or SMART_IT_SETTINGS["user_name"]
        self.password = password or SMART_IT_SETTINGS["password"]
        self.host = host or SMART_IT_SETTINGS["host"]
        self._token: str | None = None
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
            _token = self._get_token_from_smart_it()
        return _token

    def _get_token_from_smart_it(self) -> str:
        if self._token is None:
            # get latest token
            self._token = self.get_token_from_smart_it()
        return self._token

    def _get_token_from_redis(self) -> str:
        # get token from redis once unlock, in case other procession is resetting token
        _token = RedisHandler.get_token(lock_name=SMART_IT_LOCK_KEY, token_name=SMART_IT_TOKEN_KEY)
        if _token is None:
            self._reset_token_for_redis()
            # get token from redis once unlock, in case reset token failed in this
            # procession
            _token = RedisHandler.get_token(lock_name=SMART_IT_LOCK_KEY, token_name=SMART_IT_TOKEN_KEY)
        assert _token is not None
        return _token

    @property
    def headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json", "Authorization": f"AR-JWT {self.token}"}
        return headers

    def _get_url(self, request_name: str) -> str:
        url = self.host + self.root[request_name]
        return url

    def _get_body(self, request_name: str, **kwargs: Any) -> dict[str, dict[str, str]]:
        body = request_body_mapping[request_name](kwargs)
        return body

    def _get_params(self, request_name: str, **kwargs: Any) -> dict[str, str]:
        params = request_params_mapping[request_name](kwargs)
        return params

    def get_description(self, workflow_name: str, **kwargs: Any) -> str:
        description = cr_description_mapping[workflow_name](kwargs)
        return description

    def _reset_token_for_redis(self) -> None:
        """
        try to reset token, exit if other procession is resetting
        :returns:
        :exception: `RedisLockTimeOutError`, token operation timeout
        """
        # try to acquire a lock
        if identifier := RedisHandler.acquire_lock_with_timeout(lock_name=SMART_IT_LOCK_KEY):

            # get latest token
            _token = self.get_token_from_smart_it()

            # try to update token and release lock
            if not RedisHandler.set_token_and_release_lock(
                lock_name=SMART_IT_LOCK_KEY, identifier=identifier, token_name=SMART_IT_TOKEN_KEY, token=_token
            ):
                time_cost = time.time() - float(identifier)
                logger.error(
                    f"request token timout, lock_name:{SMART_IT_LOCK_KEY}, "
                    f"identifier: {identifier}, smart_it_token: {_token}, "
                    f"time cost: {time_cost} seconds"
                )
                raise RedisLockTimeOutError()

    def get_token_from_smart_it(self) -> str:
        headers = {"content-type": "application/x-www-form-urlencoded"}
        body = {"username": self.user, "password": self.password}
        try:
            response = requests.post(
                url=self._get_url("login"), data=parse.urlencode(body), headers=headers, timeout=TIMEOUT
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        if not response.ok:
            logger.error(generate_response_detail_info("get token of smart it", response))
            response.raise_for_status()
        _token = response.text
        return _token

    def _reset_token_from_smart_it(self) -> None:
        self._token = self.get_token_from_smart_it()

    def _validate(self, resp: requests.Response) -> requests.Response:
        if resp.status_code in [400, 401]:
            old_token = self.token
            if is_redis_keep_token:
                self._reset_token_for_redis()
            else:
                self._reset_token_from_smart_it()
            resp.request.headers.update({"Authorization": f"AR-JWT {self.token}"})

            kwargs: Any = {"method": resp.request.method, "url": resp.request.url, "headers": resp.request.headers}

            if resp.request.method == "GET":
                response = requests.request(timeout=TIMEOUT, **kwargs)
            else:
                kwargs.update({"data": resp.request.body})
                response = requests.request(timeout=TIMEOUT, **kwargs)

            if response.status_code in [400, 401]:
                logger.error(
                    f"smart it use new token to request still get status code: "
                    f"{response.status_code}, Details as below:\n"
                    f"old token: {old_token}\n,"
                    f"new token: {self.token}"
                )
            return response
        return resp

    def get_incident_request_id(self, incident_ticket_num: str) -> str:
        try:
            retry_count = 15
            while retry_count:
                response = requests.get(
                    url=self._get_url(request_name=GET_INCIDENT_REQUEST_ID),
                    params=self._get_params(
                        request_name=GET_INCIDENT_REQUEST_ID, incident_ticket_num=incident_ticket_num
                    ),
                    headers=self.headers,
                    timeout=TIMEOUT,
                )
                if response.status_code != 404:
                    break
                retry_count -= 1
                time.sleep(0.5)
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get incident request id of smart it", response))
            response.raise_for_status()
        try:
            request_id = response.json()["entries"][0]["values"]["Request ID"]
        except IndexError as exc:
            raise IncidentTicketNumberIsNotCorrect() from exc
        return request_id

    def create_work_order(self, summary: str, description: str, **kwargs: Any) -> str:
        try:
            response = requests.post(
                url=self._get_url(request_name=CREATE_WORK_ORDER),
                params=self._get_params(request_name=CREATE_WORK_ORDER),
                json=self._get_body(request_name=CREATE_WORK_ORDER, summary=summary, description=description, **kwargs),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("create work order of smart it", response))
            response.raise_for_status()

        work_order_num = response.json()["values"]["WorkOrder_ID"]
        return work_order_num

    def add_note_to_incident_ticket(self, note: str, incident_ticket_num: str) -> None:
        try:
            response = requests.post(
                url=self._get_url(request_name=ADD_NOTE_TO_INCIDENT_TICKET),
                json=self._get_body(
                    request_name=ADD_NOTE_TO_INCIDENT_TICKET,
                    note=note,
                    incident_ticket_num=incident_ticket_num,
                    timeout=TIMEOUT,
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
            logger.error(generate_response_detail_info("add note to incident ticket of smart it", response))
            response.raise_for_status()

    def add_incident_ticket_to_work_order(self, work_order_num: str, incident_ticket_num: str, summary: str) -> None:
        try:
            response = requests.post(
                url=self._get_url(request_name=ADD_INCIDENT_TICKET_TO_WORK_ORDER),
                json=self._get_body(
                    request_name=ADD_INCIDENT_TICKET_TO_WORK_ORDER,
                    work_order_num=work_order_num,
                    incident_ticket_num=incident_ticket_num,
                    summary=summary,
                    timeout=TIMEOUT,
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
            logger.error(generate_response_detail_info("add incident ticket to work order of smart it", response))
            response.raise_for_status()

    def add_work_order_to_incident_ticket(self, work_order_num: str, incident_ticket_num: str, summary: str) -> None:
        try:
            response = requests.post(
                url=self._get_url(request_name=ADD_WORK_ORDER_TO_INCIDENT_TICKET),
                json=self._get_body(
                    request_name=ADD_WORK_ORDER_TO_INCIDENT_TICKET,
                    work_order_num=work_order_num,
                    incident_ticket_num=incident_ticket_num,
                    summary=summary,
                    timeout=TIMEOUT,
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
            logger.error(generate_response_detail_info("add work order to incident ticket of smart it", response))
            response.raise_for_status()

    def get_work_order_status(self, work_order_num: str) -> str:
        try:
            response = requests.get(
                url=self._get_url(request_name=CHECK_WORK_ORDER_STATUS).format(work_order_num),
                params=self._get_params(request_name=CHECK_WORK_ORDER_STATUS, work_order_num=work_order_num),
                headers=self.headers,
                timeout=TIMEOUT * 3,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        response = self._validate(response)
        if not response.ok:
            logger.warning(generate_response_detail_info("get work order status of smart it", response))
            response.raise_for_status()
        try:
            status = response.json()["entries"][0]["values"]["Status"]
        except IndexError as exc:
            raise WorkOderTicketNumberIsNotCorrect() from exc
        return status

    def get_incident_ticket_status(self, incident_ticket_num: str) -> str:
        try:
            response = requests.get(
                url=self._get_url(request_name=CHECK_INCIDENT_TICKET_STATUS).format(incident_ticket_num),
                params=self._get_params(
                    request_name=CHECK_INCIDENT_TICKET_STATUS, incident_ticket_num=incident_ticket_num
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
            logger.error(generate_response_detail_info("get incident status of smart it", response))
            response.raise_for_status()
        try:
            status = response.json()["entries"][0]["values"]["Status"]
        except IndexError as exc:
            raise IncidentTicketNumberIsNotCorrect() from exc
        return status

    def change_assignee_ticket_status(
        self, incident_ticket_num: str, user_name: str, login_id: str
    ) -> (requests.Response):
        inc_request_id = self.get_incident_request_id(incident_ticket_num)
        try:
            retry_count = 15
            while retry_count:
                response = requests.put(
                    headers=self.headers,
                    url=self._get_url(request_name=CHANGE_INCIDENT_TICKET_ASSIGNEE).format(inc_request_id),
                    json=self._get_body(
                        request_name=CHANGE_INCIDENT_TICKET_ASSIGNEE, user_name=user_name, login_id=login_id
                    ),
                    timeout=TIMEOUT,
                )
                if response.status_code != 404:
                    break
                retry_count -= 1
                time.sleep(0.5)
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change assignee ticket status of smart it", response))
            response.raise_for_status()
        return response

    def create_incident_ticket(self, summary: str, description: str, caller: str, **kwargs: Any) -> str:
        if caller == LIGHTHOUSE:
            body_request_name = CREATE_INCIDENT_TICKET
        elif caller == LIGHTHOUSE_FLOW:
            body_request_name = CREATE_INCIDENT_TICKET_FOR_SELF_HEALING
        try:
            response = requests.post(
                url=self._get_url(request_name=CREATE_INCIDENT_TICKET),
                headers=self.headers,
                params=self._get_params(request_name=CREATE_INCIDENT_TICKET),
                json=self._get_body(request_name=body_request_name, summary=summary, description=description, **kwargs),
                timeout=TIMEOUT * 5,
            )
            response = self._validate(response)
            if not response.ok:
                logger.error(generate_response_detail_info("create incident ticket of smart it", response))
                response.raise_for_status()
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        incident_ticket_num = response.json()["values"]["Incident Number"]
        return incident_ticket_num

    def create_work_order_to_incident(
        self,
        summary: str,
        incident_ticket_num: str,
        description: str | None = None,
        note: str | None = None,
        **kwags: Any,
    ) -> str:
        """
        1 add note for incident
        2 create work_order
        3 attach work_order to incident ticket
        :return: work_order_num
        """
        description = description or ""
        note = note or summary
        # step 1
        self.add_note_to_incident_ticket(incident_ticket_num=incident_ticket_num, note=note)
        # step 2
        work_order_num = self.create_work_order(summary=summary, description=description, **kwags)
        # step 3
        self.add_incident_ticket_to_work_order(
            incident_ticket_num=incident_ticket_num, work_order_num=work_order_num, summary=note.split(" -> ")[-1][:255]
        )
        self.add_work_order_to_incident_ticket(
            incident_ticket_num=incident_ticket_num, work_order_num=work_order_num, summary=note.split(" -> ")[-1][:255]
        )
        return work_order_num

    def change_incident_ticket_status(
        self, incident_ticket_num: str, status: str, status_reason: str
    ) -> requests.Response:
        inc_request_id = self.get_incident_request_id(incident_ticket_num)
        try:
            response = requests.put(
                headers=self.headers,
                url=self._get_url(request_name=CHANGE_INCIDENT_TICKET_STATUS).format(inc_request_id),
                json=self._get_body(
                    request_name=CHANGE_INCIDENT_TICKET_STATUS, status_reason=status_reason, status=status
                ),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change incident ticket status of smart it", response))
            response.raise_for_status()
        return response

    def resolve_incident_ticket(
        self, incident_ticket_num: str, status_reason: str = NO_FURTHER_ACTION_REQUIRED
    ) -> requests.Response:
        return self.change_incident_ticket_status(
            incident_ticket_num, status=STATUS_RESOLVED, status_reason=status_reason
        )

    def is_work_order_resolve(self, work_order_num: str) -> bool:
        status = self.get_work_order_status(work_order_num)
        return status == STATUS_COMPLETED

    def is_incident_ticket_resolve(self, incident_ticket_num: str) -> bool:
        status = self.get_incident_ticket_status(incident_ticket_num)
        return status == STATUS_RESOLVED

    def query_start_and_end_date_by_cr(self, cr_number: str) -> tuple[str, str]:
        response = requests.get(
            url=self._get_url(request_name=CR_QUERY),
            headers=self.headers,
            params=self._get_params(request_name=CR_QUERY, cr_number=cr_number),
            timeout=TIMEOUT,
        )

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("query duration of cr of smart it", response))
            response.raise_for_status()
        try:
            data = response.json()["entries"][0]["values"]
        except IndexError as exc:
            raise CrNumberIsNotCorrect() from exc
        start_date = data["Scheduled Start Date"]
        end_date = data["Scheduled End Date"]
        return start_date, end_date

    def query_start_and_end_datetime_by_cr(self, cr_number: str) -> tuple[datetime, datetime]:
        start_date, end_date = self.query_start_and_end_date_by_cr(cr_number)
        start_datetime = datetime.fromisoformat("".join([start_date[:-2], ":00"]))
        end_datetime = datetime.fromisoformat("".join([end_date[:-2], ":00"]))
        return start_datetime, end_datetime

    def is_user_belong_group(self, login_id: str, group_id: str) -> bool:
        try:
            response = requests.get(
                url=self._get_url(request_name=GROUP_CHECK),
                headers=self.headers,
                params=self._get_params(request_name=GROUP_CHECK, group_id=group_id, login_id=login_id),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get incident status of smart it", response))
            response.raise_for_status()
        try:
            response.json()["entries"][0]["values"]["Login ID"]
        except IndexError:
            return False
        return True

    def get_change_request(self, change_entry_id: str) -> DictStrAny:  # pylint: disable=arguments-differ
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_CHANGE_REQUEST),
                headers=self.headers,
                params=self._get_params(request_name=GET_CHANGE_REQUEST, change_entry_id=change_entry_id),
                timeout=TIMEOUT * 5,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get cr status of smart it", response))
            response.raise_for_status()
        return response.json()

    def create_change_request(  # pylint: disable=arguments-differ
        self, description: str, template_id: str
    ) -> DictStrAny:
        try:
            scheduled_start_date = datetime.utcnow().isoformat()
            scheduled_end_date = (datetime.utcnow() + timedelta(days=+1)).isoformat()
            response = requests.post(
                url=self._get_url(request_name=CREATE_CHANGE_REQUEST),
                json=self._get_body(
                    request_name=CREATE_CHANGE_REQUEST,
                    description=description,
                    template_id=template_id,
                    scheduled_start_date=scheduled_start_date,
                    scheduled_end_date=scheduled_end_date,
                ),
                params=self._get_params(request_name=CREATE_CHANGE_REQUEST),
                headers=self.headers,
                timeout=TIMEOUT * 5,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("create cr of smart it", response))
            response.raise_for_status()

        return response.json()

    def create_change_request_note(self, note: str, infrastructure_change_id: str) -> int:
        try:
            response = requests.post(
                url=self._get_url(request_name=CREATE_CHANGE_REQUEST_NOTE),
                json=self._get_body(
                    request_name=CREATE_CHANGE_REQUEST_NOTE,
                    note=note,
                    infrastructure_change_id=infrastructure_change_id,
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
            logger.error(generate_response_detail_info("create cr note of smart it", response))
            response.raise_for_status()

        return response.status_code

    def get_reconciliation_id(self, hostname: str) -> str:
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_RECONCILIATION_ID),
                headers=self.headers,
                params=self._get_params(request_name=GET_RECONCILIATION_ID, hostname=hostname),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get reconciliation id of smart it", response))
            response.raise_for_status()
        return response.json()["entries"][0]["values"]["Reconciliation Identity"]

    def create_change_request_ci01(self, infrastructure_change_id: str, reconciliation_id: str) -> DictStrAny:
        try:
            response = requests.post(
                url=self._get_url(request_name=CREATE_CHANGE_REQUEST_CI01),
                json=self._get_body(
                    request_name=CREATE_CHANGE_REQUEST_CI01,
                    infrastructure_change_id=infrastructure_change_id,
                    reconciliation_id=reconciliation_id,
                ),
                params=self._get_params(request_name=CREATE_CHANGE_REQUEST_CI01),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("create cr ci01 of smart it", response))
            response.raise_for_status()

        return response.json()

    def create_change_request_ci02(self, infrastructure_change_id: str, reconciliation_id: str) -> DictStrAny:
        try:
            response = requests.post(
                url=self._get_url(request_name=CREATE_CHANGE_REQUEST_CI02),
                json=self._get_body(
                    request_name=CREATE_CHANGE_REQUEST_CI02,
                    infrastructure_change_id=infrastructure_change_id,
                    reconciliation_id=reconciliation_id,
                ),
                params=self._get_params(request_name=CREATE_CHANGE_REQUEST_CI02),
                headers=self.headers,
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("create cr ci02 of smart it", response))
            response.raise_for_status()

        return response.json()

    def create_change_request_ci(self, hostname: str, infrastructure_change_id: str) -> str:
        reconciliation_id = self.get_reconciliation_id(hostname=hostname)
        self.create_change_request_ci01(
            infrastructure_change_id=infrastructure_change_id, reconciliation_id=reconciliation_id
        )
        response = self.create_change_request_ci02(
            infrastructure_change_id=infrastructure_change_id, reconciliation_id=reconciliation_id
        )
        return response["values"]["Submitter"]

    def change_cr_status_to_in_progress(self, change_entry_id: str) -> bool:
        try:
            actual_start_date = datetime.utcnow().isoformat()
            response = requests.put(
                headers=self.headers,
                url=self._get_url(request_name=CHANGE_CR_STATUS).format(change_entry_id, change_entry_id),
                json=self._get_body(
                    request_name=CHANGE_CR_STATUS_TO_IN_PROGRESS,
                    actual_start_date=actual_start_date,
                ),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change cr status of smart it", response))
            response.raise_for_status()
        return response.ok

    def change_cr_status_to_completed(self, change_entry_id: str) -> bool:
        try:
            actual_end_date = datetime.utcnow().isoformat()
            response = requests.put(
                headers=self.headers,
                url=self._get_url(request_name=CHANGE_CR_STATUS).format(change_entry_id, change_entry_id),
                json=self._get_body(
                    request_name=CHANGE_CR_STATUS_TO_COMPLETED,
                    actual_end_date=actual_end_date,
                ),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change cr status of smart it", response))
            response.raise_for_status()
        return response.ok

    def change_cr_status_to_closed(self, change_entry_id: str) -> bool:
        try:
            response = requests.put(
                headers=self.headers,
                url=self._get_url(request_name=CHANGE_CR_STATUS).format(change_entry_id, change_entry_id),
                json=self._get_body(request_name=CHANGE_CR_STATUS_TO_CLOSED),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change cr status of smart it", response))
            response.raise_for_status()
        return response.ok

    def change_cr_status_to_cancelled(self, change_entry_id: str) -> bool:
        try:
            response = requests.put(
                headers=self.headers,
                url=self._get_url(request_name=CHANGE_CR_STATUS).format(change_entry_id, change_entry_id),
                json=self._get_body(request_name=CHANGE_CR_STATUS_TO_CANCELLED),
                timeout=TIMEOUT,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change cr status of smart it", response))
            response.raise_for_status()
        return response.ok

    def change_cr_description(self, change_entry_id: str, description: str) -> bool:
        try:
            response = requests.put(
                headers=self.headers,
                url=self._get_url(request_name=CHANGE_CR_STATUS).format(change_entry_id, change_entry_id),
                json=self._get_body(request_name=CHANGE_CR_DESCRIPTION, description=description),
                timeout=TIMEOUT * 5,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("change cr description of smart it", response))
            response.raise_for_status()
        return response.ok

    def get_asset_details_by_passing_endpoint_name(self, endpoint_names: str) -> list[DictStrAny] | None:
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME),
                headers=self.headers,
                params=self._get_params(
                    request_name=GET_ASSET_DETAILS_BY_PASSING_ENDPOINT_NAME, endpoint_names=endpoint_names
                ),
                timeout=TIMEOUT * 12,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc
        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get asset details by passing endpoint name", response))
            response.raise_for_status()
        return response.json()["entries"]

    def get_cr_coordinator(self, infrastructure_change_id: str) -> list[DictStrAny]:
        try:
            response = requests.get(
                url=self._get_url(request_name=GET_CHANGE_REQUEST),
                headers=self.headers,
                params=self._get_params(
                    request_name=GET_CR_COORDINATOR, infrastructure_change_id=infrastructure_change_id
                ),
                timeout=TIMEOUT * 5,
            )
        except Timeout as exc:
            import traceback

            logger.warning(traceback.format_exc())
            raise exc

        response = self._validate(response)
        if not response.ok:
            logger.error(generate_response_detail_info("get cr coordinator from smart it", response))
            response.raise_for_status()
        return response.json()["entries"]

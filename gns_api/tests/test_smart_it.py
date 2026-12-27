import json
import re
from urllib import parse

import httpretty
import responses

from gns_api.smart_it import LIGHTHOUSE, LIGHTHOUSE_FLOW, SmartIt, is_redis_keep_token

if is_redis_keep_token:
    from gns_api.const import DEFAULT_SMART_IT_TOKEN_KEY, DEFAULT_SMART_IT_TOKEN_PREFIX
    from gns_api.redis_handler import RedisHandler


class TestSmartIT:
    summary: str
    description: str
    note: str
    smart_it: SmartIt
    if is_redis_keep_token:
        SMART_IT_TOKEN_KEY = f"{DEFAULT_SMART_IT_TOKEN_PREFIX}:" f"{DEFAULT_SMART_IT_TOKEN_KEY}"

    @classmethod
    def setup_class(cls) -> None:
        cls.summary = "summary"
        cls.description = "description"
        cls.note = "note"
        cls.smart_it = SmartIt()
        if is_redis_keep_token:
            RedisHandler.delete(cls.SMART_IT_TOKEN_KEY)

    @classmethod
    def teardown_class(cls):
        if is_redis_keep_token:
            RedisHandler.delete(cls.SMART_IT_TOKEN_KEY)

    def test_create_incident_ticket(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_create_incident_ticket(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["fields"][0]
                is_params_validate = query == "values(Incident Number)"
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "HPD_TemplateName",
                        "Login_ID",
                        "First_Name",
                        "Last_Name",
                        "Description",
                        "Detailed_Decription",
                        "Reported Source",
                        "TemplateID",
                        "z1D_Action",
                        "Status",
                        "Product Categorization Tier 1",
                        "Product Categorization Tier 2",
                        "Product Categorization Tier 3",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"values": {"Incident Number": "INC000004115066"}}
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface_Create"),
                callback=request_create_incident_ticket,
            )

            incident_ticket_num = self.smart_it.create_incident_ticket(
                summary=self.summary, description=self.description, caller=LIGHTHOUSE
            )
            assert "INC000004115066" == incident_ticket_num

    def test_create_incident_ticket_for_self_healing(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_create_incident_ticket(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["fields"][0]
                is_params_validate = query == "values(Incident Number)"
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = (
                        set(body_json["values"].keys())
                        == {
                            "HPD_TemplateName",
                            "Login_ID",
                            "First_Name",
                            "Last_Name",
                            "Description",
                            "Detailed_Decription",
                            "Reported Source",
                            "TemplateID",
                            "z1D_Action",
                            "Status",
                            "Product Categorization Tier 1",
                            "Product Categorization Tier 2",
                            "Product Categorization Tier 3",
                        }
                        and body_json["values"]["TemplateID"] == "AGGAQJAYF09TKAQ3UARPQ2VTUO5Y0T"
                    )

                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"values": {"Incident Number": "INC000004115066"}}
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface_Create"),
                callback=request_create_incident_ticket,
            )

            incident_ticket_num = self.smart_it.create_incident_ticket(
                summary=self.summary, description=self.description, caller=LIGHTHOUSE_FLOW
            )
            assert "INC000004115066" == incident_ticket_num

    def test_change_assignee_incident_ticket(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_get_incident_request_id(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)
                fields = query["fields"][0] == "values(Request ID)"
                q = query["q"][0] == "'Incident Number'=\"INC000004115066\""
                is_params_validate = all([fields, q])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Request ID": "INC000000634614|INC000000634614"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/HPD:Incid" "entInterface"),
                callback=request_get_incident_request_id,
            )

            def request_change_assignee_incident_ticket(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                is_body_validate = body_json == {
                    "values": {"Status": "Assigned", "Assignee": "xx", "Assignee Login ID": "xxxx"}
                }
                if all([is_headers_validate, is_body_validate]):
                    return (204, {}, "")
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface"),
                callback=request_change_assignee_incident_ticket,
            )
            response = self.smart_it.change_assignee_ticket_status(
                incident_ticket_num="INC000004115066", user_name="xx", login_id="xxxx"
            )
            assert 204 == response.status_code

    def test_create_work_order_to_incident(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_create_work_order(request):
                headers = request.headers
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_params_validate = querys["fields"][0] == "values(WorkOrder_ID)"
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Template Name",
                        "RequesterLoginID",
                        "TemplateID",
                        "Summary",
                        "Detailed Description",
                        "Customer Company",
                        "Product Cat Tier 1(2)",
                        "Product Cat Tier 2 (2)",
                        "Product Cat Tier 3 (2)",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_params_validate, is_body_validate, is_headers_validate]):
                    body_json = {"values": {"WorkOrder_ID": "WO0000004164418"}}
                    return (201, {}, json.dumps(body_json))
                return (400, {}, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/WOI:WorkOrderInterface_Create"),
                callback=request_create_work_order,
            )

            def request_and_note_to_incident_ticket(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_params_complete = set(body_json["values"].keys()) == {
                        "Status",
                        "Detailed Description",
                        "Communication Source",
                        "Work Log Type",
                        "Secure Work Log",
                        "View Access",
                        "Incident Number",
                    }
                    is_incident_ticket_num_validate = body_json["values"]["Incident Number"] == "INC000004115066"
                    is_status_validate = body_json["values"]["Status"] == "Enabled"
                    is_communication_source_validate = body_json["values"]["Communication Source"] == "Web"
                    is_work_log_type_validate = body_json["values"]["Work Log Type"] == "General Information"
                    is_secure_work_log_validate = body_json["values"]["Secure Work Log"] == "No"
                    is_view_access_validate = body_json["values"]["View Access"] == "Public"
                    is_body_validate = all(
                        [
                            is_body_params_complete,
                            is_incident_ticket_num_validate,
                            is_communication_source_validate,
                            is_work_log_type_validate,
                            is_status_validate,
                            is_secure_work_log_validate,
                            is_view_access_validate,
                        ]
                    )

                except Exception:
                    is_body_validate = False
                if all([is_headers_validate, is_body_validate]):
                    return (201, {}, "")
                return (400, {}, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/HPD:WorkLog"),
                callback=request_and_note_to_incident_ticket,
            )

            def request_add_work_order_to_incident_ticket(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_params_complete = set(body_json["values"].keys()) == {
                        "Request ID01",
                        "Request ID02",
                        "Request Description01",
                        "Association Type01",
                        "Request Type01",
                        "Form Name02",
                        "Form Name01",
                        "Status",
                    }
                    is_request_id01_validate = body_json["values"]["Request ID01"] == "WO0000004164418"
                    is_request_id02_validate = body_json["values"]["Request ID02"] == "INC000004115066"
                    is_association_type01_validate = body_json["values"]["Association Type01"] == "Related to"
                    is_request_type01_validate = body_json["values"]["Request Type01"] == "Work Order"
                    is_form_name02_validate = body_json["values"]["Form Name02"] == "HPD:Help Desk"
                    is_form_name01_validate = body_json["values"]["Form Name01"] == "WOI:WorkOrder"
                    is_status_validate = body_json["values"]["Status"] == "Enabled"
                    is_body_validate = all(
                        [
                            is_request_id01_validate,
                            is_request_id02_validate,
                            is_body_params_complete,
                            is_association_type01_validate,
                            is_request_type01_validate,
                            is_form_name02_validate,
                            is_form_name01_validate,
                            is_status_validate,
                        ]
                    )
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    return (201, {}, "")
                return (400, {}, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/HPD:Associations"),
                callback=request_add_work_order_to_incident_ticket,
            )

            def request_add_incident_ticket_to_work_order(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_params_complete = set(body_json["values"].keys()) == {
                        "Request ID01",
                        "Request ID02",
                        "Request Description01",
                        "Association Type01",
                        "Request Type01",
                        "Form Name02",
                        "Form Name01",
                        "Status",
                    }
                    is_request_id01_validate = body_json["values"]["Request ID01"] == "INC000004115066"
                    is_request_id02_validate = body_json["values"]["Request ID02"] == "WO0000004164418"
                    is_association_type01_validate = body_json["values"]["Association Type01"] == "Related to"
                    is_request_type01_validate = body_json["values"]["Request Type01"] == "Incident"
                    is_form_name02_validate = body_json["values"]["Form Name02"] == "WOI:WorkOrder"
                    is_form_name01_validate = body_json["values"]["Form Name01"] == "HPD:Help Desk"
                    is_status_validate = body_json["values"]["Status"] == "Enabled"
                    is_body_validate = all(
                        [
                            is_request_id01_validate,
                            is_request_id02_validate,
                            is_body_params_complete,
                            is_association_type01_validate,
                            is_request_type01_validate,
                            is_form_name02_validate,
                            is_form_name01_validate,
                            is_status_validate,
                        ]
                    )
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    return (201, {}, "")
                return (400, {}, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/WOI:Associations"),
                callback=request_add_incident_ticket_to_work_order,
            )

            incident_ticket_num = "INC000004115066"
            work_order_num = self.smart_it.create_work_order_to_incident(
                summary=self.summary,
                description=self.description,
                note=self.note,
                incident_ticket_num=incident_ticket_num,
            )
            assert "WO0000004164418" == work_order_num

    def test_request_resolve_incident_ticket(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_get_incident_request_id(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)
                fields = query["fields"][0] == "values(Request ID)"
                q = query["q"][0] == "'Incident Number'=\"INC000004115066\""
                is_params_validate = all([fields, q])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Request ID": "INC000000634614|INC000000634614"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface"),
                callback=request_get_incident_request_id,
            )

            def request_resolve_incident_ticket(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                is_body_validate = body_json == {
                    "values": {
                        "Status": "Resolved",
                        "Status_Reason": "No Further Action Required",
                        "Resolution": "Resolve through Rest API",
                    }
                }
                if all([is_headers_validate, is_body_validate]):
                    return (204, {}, "")
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface"),
                callback=request_resolve_incident_ticket,
            )
            response = self.smart_it.resolve_incident_ticket("INC000004115066")
            assert 204 == response.status_code

    def test_check_work_order_status(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_check_work_order(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = querys["q"][0] == "'Work Order ID'=\"WO0000004164418\""
                is_fields_validate = querys["fields"][0] == "values(Status)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Status": "Assigned"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, "", "")

            rsps.add_callback(
                responses.GET, re.compile(".*/api/arsys/v1/entry/WOI:WorkOrder"), callback=request_check_work_order
            )

            def request_check_work_order(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = querys["q"][0] == "'Work Order ID'=\"WO0000004164418\""
                is_fields_validate = querys["fields"][0] == "values(Status)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Status": "Completed"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, "", "")

            rsps.add_callback(
                responses.GET, re.compile(".*/api/arsys/v1/entry/WOI:WorkOrder"), callback=request_check_work_order
            )

            work_order_num = "WO0000004164418"
            is_finish = self.smart_it.is_work_order_resolve(work_order_num)
            assert is_finish is False

            work_order_num = "WO0000004164418"
            is_finish = self.smart_it.is_work_order_resolve(work_order_num)
            assert is_finish is True

    def test_check_incident_ticket_status(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_incident_ticket_status(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = querys["q"][0] == "'Incident Number'=\"INC000004115066\""
                is_fields_validate = querys["fields"][0] == "values(Status)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Status": "Assigned"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, "", "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/HPD:Help%20Desk"),
                callback=request_incident_ticket_status,
            )

            def request_incident_ticket_status(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = querys["q"][0] == "'Incident Number'=\"INC000004115066\""
                is_fields_validate = querys["fields"][0] == "values(Status)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Status": "Resolved"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, "", "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/HPD:Help%20Desk"),
                callback=request_incident_ticket_status,
            )

            incident_ticket_num = "INC000004115066"
            is_finish = self.smart_it.is_incident_ticket_resolve(incident_ticket_num)

            assert is_finish is False

            incident_ticket_num = "INC000004115066"
            is_finish = self.smart_it.is_incident_ticket_resolve(incident_ticket_num)

            assert is_finish is True

    def test_request_cr(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_cr(request):
                fields = parse.parse_qs(parse.urlparse(request.url).query)["fields"][0]
                q = parse.parse_qs(parse.urlparse(request.url).query)["q"][0]
                is_fields_validate = fields == "values(Scheduled Start Date,Scheduled End Date)"
                is_q_validate = q == "'Infrastructure Change ID'=\"CRQ##########\""
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_headers_validate, is_fields_validate, is_q_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "entries": [
                            {
                                "values": {
                                    "Scheduled Start Date": "2020-05-17T06:00:00.000+0000",
                                    "Scheduled End Date": "2020-05-17T07:00:00.000+0000",
                                }
                            }
                        ]
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.GET, re.compile(".*/api/arsys/v1/entry/CHG:Infrastructure%20Change"), callback=request_cr
            )

            cr_number = "CRQ##########"
            start_datetime, end_datetime = self.smart_it.query_start_and_end_date_by_cr(cr_number=cr_number)
            assert "2020-05-17T06:00:00.000+0000" == start_datetime
            assert "2020-05-17T07:00:00.000+0000" == end_datetime

    def before_test_reset_token(self):
        if is_redis_keep_token:
            RedisHandler.delete(self.SMART_IT_TOKEN_KEY)

    def test_reset_token(self):
        self.before_test_reset_token()
        with responses.RequestsMock() as rsps:
            rsps.add(responses.POST, re.compile(".*/api/jwt/login"), body="111", status=200)
            rsps.add(responses.POST, re.compile(".*/api/jwt/login"), body="222", status=200)

            def request_check_token(request):
                headers = request.headers
                if headers["Authorization"] == "AR-JWT 222":
                    headers = {"Content-Type": "application/json"}
                    body_json = {"values": {"Incident Number": "INC000004115066"}}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (401, {}, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface_Create"),
                callback=request_check_token,
            )

            incident_ticket_num = self.smart_it.create_incident_ticket(
                summary=self.summary, description=self.description, caller=LIGHTHOUSE
            )
            assert "INC000004115066" == incident_ticket_num

    # @httpretty.activate
    # def test_timeout_retry(self):
    #     httpretty.register_uri(
    #         httpretty.POST, re.compile('.*/api/jwt/login'),
    #         responses=[
    #             httpretty.Response(
    #                 body='111',
    #                 status=200,
    #             )])
    #
    #     httpretty.register_uri(
    #         httpretty.POST,
    #         re.compile('.*/api/arsys/v1/entry/HPD:IncidentInterface_Create'),
    #         responses=[
    #             httpretty.Response(
    #                 body='{"values": {"Incident Number": "1"}}',
    #                 status=504,
    #             ),
    #             httpretty.Response(
    #                 body='{"values": {"Incident Number": "2"}}',
    #                 status=503,
    #             ),
    #             httpretty.Response(
    #                 body='{"values": {"Incident Number": "3"}}',
    #                 stxatus=500,
    #             ),
    #             httpretty.Response(
    #                 body='{"values": {"Incident Number": "4"}}',
    #                 status=200,
    #             ),
    #         ]
    #     )
    #
    #     incident_ticket_num = self.smart_it.create_incident_ticket(
    #         summary=self.summary,
    #         description=self.description, caller=LIGHTHOUSE)
    #     assert "4" == incident_ticket_num

    def test_group_check(self):
        self.before_test_reset_token()
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_group_check(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = querys["q"][0] == (
                    "'Support Group ID'=\"cwang14\"  AND 'Login ID'=\"xxx\"  AND 'Status'=\"Enabled\""
                )
                is_fields_validate = querys["fields"][0] == "values(Login ID)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                if all([is_params_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"entries": [{"values": {"Login ID": "cwang14"}}]}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, "", "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/CTM:Support%20Group%20Association"),
                callback=request_group_check,
            )
            is_finish = self.smart_it.is_user_belong_group("xxx", "cwang14")
            assert is_finish is True

    def test_get_incident_request_id(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
            rsps.add(responses.POST, re.compile(".*/api/jwt/login"), body="111", status=200)
            for i in range(14):
                rsps.add(responses.GET, re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface"), status=404)

            rsps.add(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface"),
                body='{"entries":[{"values":{"Request ID":"abc"}}]}',
                status=200,
            )
            incident_ticket_num = "x" * 10
            request_id = self.smart_it.get_incident_request_id(incident_ticket_num)
            assert "abc" == request_id
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
            rsps.add(responses.POST, re.compile(".*/api/jwt/login"), body="111", status=200)
            for i in range(15):
                rsps.add(responses.GET, re.compile(".*/api/arsys/v1/entry/HPD:IncidentInterface"), status=404)

            incident_ticket_num = "x" * 10
            try:
                self.smart_it.get_incident_request_id(incident_ticket_num)
            except Exception:
                assert True
            else:
                assert False

    def test_get_change_request(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_get_change_request(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["q"][0]
                is_params_validate = query == "'Change_Entry_ID'=\"CRQ000000059127\""
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )

                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "values": {
                            "Request ID": "CRQ000000059127|CRQ000000059127",
                            "Submitter": "pshah1",
                            "Change Request Status": "Closed",
                            "Actual Start Date": "2021-08-10T02:30:00.000+0000",
                        }
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_get_change_request,
            )
            change_entry_id = "CRQ000000059127"

            resp = self.smart_it.get_change_request(change_entry_id=change_entry_id)
            assert "pshah1" == resp["values"]["Submitter"]

    def test_create_change_request(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_create_change_request(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["fields"][0]
                is_params_validate = query == "values()"
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Requestor ID",
                        "Detailed Description",
                        "z1D_Action",
                        "Company",
                        "EBAY_SAFE Process Review",
                        "Does this change require communication to be distributed?",
                        "TemplateID",
                        "Status",
                        "Scheduled Start Date",
                        "Scheduled End Date",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "values": {
                            "Request ID": "000000000021339",
                            "Submitter": "lighthouse_dv",
                            "Create Date": "2022-09-05T03:18:01.000+0000",
                            "Last Modified By": "lighthouse_dv",
                            "Modified Date": "2022-09-05T03:18:01.000+0000",
                            "Status": "Request For Authorization",
                        }
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface_Create"),
                callback=request_create_change_request,
            )
            template_id = "IDGFUPVBFRKAIAR25QM7R163LHBD5W"
            description = "xxx"

            resp = self.smart_it.create_change_request(description=description, template_id=template_id)
            assert "lighthouse_dv" == resp["values"]["Submitter"]

    def test_create_change_request_note(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_create_change_request_note(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Detailed Description",
                        "Infrastructure Change ID",
                        "Work Log Type",
                        "View Access",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    return (201, headers, "")
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/CHG:WorkLog"),
                callback=request_create_change_request_note,
            )
            infrastructure_change_id = "IDGFUPVBFRKAIAR25QM7R163LHBD5W"
            note = "xxx"
            status_code = self.smart_it.create_change_request_note(
                note=note, infrastructure_change_id=infrastructure_change_id
            )
            assert 201 == status_code

    def test_create_change_request_ci(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_get_reconciliation_id(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = (
                    querys["q"][0] == "'Name'=\"lvs-clras-003.corp.ebay.com\" AND 'Data Set Id' = \"BMC.ASSET\""
                )
                is_fields_validate = querys["fields"][0] == "values(Reconciliation Identity)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )

                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "entries": [{"values": {"Reconciliation Identity": "OI-607E6EB0F9CF11EB93D8229D9FF12D52"}}]
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/AST:BaseElement"),
                callback=request_get_reconciliation_id,
            )

            def request_create_change_request_ci01(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["fields"][0]
                is_params_validate = query == "values()"
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Form Name01",
                        "Form Name02",
                        "Request ID01",
                        "Request ID02",
                        "Request Description01",
                        "Association Type01",
                        "Request Type01",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "values": {
                            "Associations ID": "CHA000000166600",
                            "Submitter": "lighthouse_dv",
                            "Submit Date": "2022-09-05T08:07:34.000+0000",
                            "Last Modified By": "lighthouse_dv",
                        }
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/CHG:Associations"),
                callback=request_create_change_request_ci01,
            )

            def request_create_change_request_ci02(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["fields"][0]
                is_params_validate = query == "values()"
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Form Name01",
                        "Form Name02",
                        "Request ID01",
                        "Request ID02",
                        "Request Description01",
                        "Association Type01",
                        "Request Type01",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "values": {
                            "Associations ID": "CHA000000166600",
                            "Submitter": "lighthouse_dv",
                            "Submit Date": "2022-09-05T08:07:34.000+0000",
                            "Last Modified By": "lighthouse_dv",
                        }
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.POST,
                re.compile(".*/api/arsys/v1/entry/AST:CMDB%20Associations"),
                callback=request_create_change_request_ci02,
            )
            hostname = "lvs-clras-003.corp.ebay.com"
            infrastructure_change_id = "CRQ000000494602"

            submitter = self.smart_it.create_change_request_ci(
                hostname=hostname, infrastructure_change_id=infrastructure_change_id
            )
            assert "lighthouse_dv" == submitter

    def test_change_cr_status_to_in_progress(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_change_cr_status_to_in_progress(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Company",
                        "Change Request Status",
                        "Actual Start Date",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    return (204, headers, "")
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_change_cr_status_to_in_progress,
            )
            change_entry_id = "CRQ000000059139"

            resp = self.smart_it.change_cr_status_to_in_progress(change_entry_id=change_entry_id)
            assert True == resp

    def test_change_cr_status_to_completed(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_change_cr_status_to_completed(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {
                        "Change Request Status",
                        "Status Reason",
                        "Actual End Date",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    return (204, headers, "")
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_change_cr_status_to_completed,
            )
            change_entry_id = "CRQ000000059139"

            resp = self.smart_it.change_cr_status_to_completed(change_entry_id=change_entry_id)
            assert True == resp

    def test_change_cr_status_to_closed(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_change_cr_status_to_closed(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {"Change Request Status", "Status Reason"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    return (204, headers, "")
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_change_cr_status_to_closed,
            )
            change_entry_id = "CRQ000000059139"

            resp = self.smart_it.change_cr_status_to_closed(change_entry_id=change_entry_id)
            assert True == resp

    def test_change_cr_status_to_cancelled(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_change_cr_status_to_cancelled(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {"Company", "Change Request Status"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    return (204, headers, "")
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_change_cr_status_to_cancelled,
            )
            change_entry_id = "CRQ000000059139"

            resp = self.smart_it.change_cr_status_to_cancelled(change_entry_id=change_entry_id)
            assert True == resp

    def test_change_cr_description(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_change_cr_description(request):
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["values"].keys()) == {"Detailed Description"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    return (204, headers, "")
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.PUT,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_change_cr_description,
            )
            change_entry_id = "CRQ000000059139"
            description = "test"

            resp = self.smart_it.change_cr_description(change_entry_id=change_entry_id, description=description)
            assert True == resp

    def test_get_cr_coordinator(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_get_cr_coordinator(request):
                query = parse.parse_qs(parse.urlparse(request.url).query)["q"][0]
                is_params_validate = query == "'Infrastructure Change ID'=\"CRQ000000059127\""
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )

                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "entries": [
                            {
                                "values": {
                                    "Request ID": "CRQ000000059127|CRQ000000059127",
                                    "Submitter": "pshah1",
                                    "Change Request Status": "Closed",
                                    "Actual Start Date": "2021-08-10T02:30:00.000+0000",
                                    "ASCHG": "Jack Zhan",
                                    "ASLOGID": "xizhan",
                                }
                            }
                        ]
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/CHG:ChangeInterface"),
                callback=request_get_cr_coordinator,
            )
            infrastructure_change_id = "CRQ000000059127"

            resp = self.smart_it.get_cr_coordinator(infrastructure_change_id=infrastructure_change_id)
            assert "pshah1" == resp[0]["values"]["Submitter"]
            assert "Jack Zhan" == resp[0]["values"]["ASCHG"]
            assert "xizhan" == resp[0]["values"]["ASLOGID"]

    def test_get_asset_details_by_passing_endpoint_name(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                is_headers_validate = request.headers["Content-Type"] == "application/x-www-form-urlencoded"
                body_json = {}
                for param in request.body.split("&"):
                    k, v = param.split("=")
                    body_json.update({k: v})
                is_username_validate = body_json["username"] is not None
                is_password_validate = body_json["password"] is not None
                if all([is_headers_validate, is_username_validate, is_password_validate]):
                    headers = {"Content-Type": "text/plain"}
                    return (200, headers, "111")

            rsps.add_callback(responses.POST, re.compile(".*/api/jwt/login"), callback=request_token)

            def request_get_instance_id_by_passing_endpoint_name(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_q_validate = (
                    querys["q"][0]
                    == '((\'DNS Host Name\' in ("aac-esxvx-003","sjc1-1-cd01")) AND (\'Data Set Id\' = "BMC.ASSET") AND (\'AssetLifecycleStatus\' = "Deployed"))'
                )
                is_fields_validate = querys["fields"][0] == "values(Name,Owner_contact,Primary Capability)"
                is_params_validate = all([is_q_validate, is_fields_validate])
                headers = request.headers
                is_headers_validate = (
                    headers["Content-Type"] == "application/json" and headers["Authorization"] == "AR-JWT 111"
                )

                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "entries": [
                            {
                                "values": {
                                    "Name": "aac-esxvx-003.corp.ebay.com",
                                    "Owner_contact": "xizhan@ebay.com",
                                    "Primary Capability": "Server",
                                },
                                "_links": {"self": [{"href": "xxx"}]},
                            },
                            {
                                "values": {
                                    "Name": "sjc1-1-cd01.corp.ebay.com",
                                    "Owner_contact": None,
                                    "Primary Capability": "Switch",
                                },
                                "_links": {"self": [{"href": "xxx"}]},
                            },
                        ],
                    }
                    return (201, headers, json.dumps(body_json))
                return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/arsys/v1/entry/AST:ComputerSystem"),
                callback=request_get_instance_id_by_passing_endpoint_name,
            )
            endpoint_name = '"aac-esxvx-003","sjc1-1-cd01"'

            resp = self.smart_it.get_asset_details_by_passing_endpoint_name(endpoint_names=endpoint_name)
            names = ",".join([f'"{i["values"]["Name"].split(".")[0]}"' for i in resp])
            assert endpoint_name == names
            assert "xizhan@ebay.com" == resp[0]["values"]["Owner_contact"]
            assert None == resp[1]["values"]["Owner_contact"]

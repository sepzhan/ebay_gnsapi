import json
import re
from urllib import parse

import responses

from gns_api.clear_pass import ClearPass, is_redis_keep_token

if is_redis_keep_token:
    from gns_api.const import (
        DEFAULT_CLEAR_PASS_TOKEN_KEY,
        DEFAULT_CLEAR_PASS_TOKEN_PREFIX,
    )
    from gns_api.redis_handler import RedisHandler


class TestClearPass:
    summary: str
    description: str
    note: str
    clear_pass: ClearPass

    if is_redis_keep_token:
        CLEAR_PASS_TOKEN_KEY = f"{DEFAULT_CLEAR_PASS_TOKEN_PREFIX}:" f"{DEFAULT_CLEAR_PASS_TOKEN_KEY}"

    @classmethod
    def setup_class(cls) -> None:
        cls.summary = "summary"
        cls.description = "description"
        cls.note = "note"
        cls.clear_pass = ClearPass(client_secret="xxx", client_id="xxx")
        if is_redis_keep_token:
            RedisHandler.delete(cls.CLEAR_PASS_TOKEN_KEY)

    @classmethod
    def teardown_class(cls):
        if is_redis_keep_token:
            RedisHandler.delete(cls.CLEAR_PASS_TOKEN_KEY)

    def test_check_endpoint_in_allowlist(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_get_change_request(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_filter_validate = querys["filter"][0] == '{"mac_address":["147ddac0c3cf"],"Vault-Allowlist":"true"}'
                is_limit_validate = querys["limit"][0] == "1000"
                is_offset_validate = querys["offset"][0] == "0"
                is_calculate_count_validate = querys["calculate_count"][0] == "true"
                is_params_validate = all(
                    [is_filter_validate, is_limit_validate, is_offset_validate, is_calculate_count_validate]
                )
                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "_embedded": {
                            "items": [
                                {
                                    "id": 18726,
                                    "mac_address": "147dda289a83",
                                    "status": "Known  ",
                                    "attributes": {
                                        "Vault-Allowlist": "true",
                                        "Vault-Allowlist-Ticket": "CRQ00000044834",
                                        "Vault-Allowlist-ContactDL": "DL-eBay-itss-gns-devauth@ebay.com",
                                    },
                                }
                            ]
                        }
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(responses.GET, re.compile(".*/api/endpoint"), callback=request_get_change_request)
            mac_address_list, offset, vault_allowlist = ["147ddac0c3cf"], 0, "true"

            resp = self.clear_pass.check_endpoint_in_allowlist(
                mac_address_list=mac_address_list, offset=offset, vault_allowlist=vault_allowlist
            )
            assert ["147dda289a83"] == resp["in_allowlist"]

    def test_check_endpoint_allow_list_info(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_get_change_request(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_filter_validate = querys["filter"][0] == '{"mac_address":["147ddac0c3cf"]}'
                is_limit_validate = querys["limit"][0] == "1000"
                is_offset_validate = querys["offset"][0] == "0"
                is_calculate_count_validate = querys["calculate_count"][0] == "true"
                is_params_validate = all(
                    [is_filter_validate, is_limit_validate, is_offset_validate, is_calculate_count_validate]
                )
                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "_embedded": {
                            "items": [
                                {
                                    "id": 18726,
                                    "mac_address": "147dda289a83",
                                    "status": "Known  ",
                                    "attributes": {
                                        "Vault-Allowlist": "true",
                                        "Vault-Allowlist-Ticket": "CRQ00000044834",
                                        "Vault-Allowlist-ContactDL": "DL-eBay-itss-gns-devauth@ebay.com",
                                    },
                                }
                            ]
                        }
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, "")

            rsps.add_callback(responses.GET, re.compile(".*/api/endpoint"), callback=request_get_change_request)
            mac_address_list, offset = ["147ddac0c3cf"], 0

            resp = self.clear_pass.check_endpoint_allow_list_info(mac_address_list=mac_address_list, offset=offset)
            allow_list_info = """147dda289a83
'Vault-Allowlist': 'true',
'Vault-Allowlist-Ticket': 'CRQ00000044834',
'Vault-Allowlist-ContactDL': 'DL-eBay-itss-gns-devauth@ebay.com',

"""
            assert allow_list_info == resp["allow_list_info"]

    def test_create_endpoint_in_allowlist(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_create_endpoint_in_allowlist(request):
                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"mac_address", "status", "attributes"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "mac_address": "3c22fb53b701",
                        "status": "Known",
                        "attributes": {
                            "Vault-Allowlist-ContactDL": "DL-eBay-itss-gns-devauth@ebay.com",
                            "Vault-Allowlist": "true",
                            "Vault-Allowlist-Ticket": "CRQ000000448344",
                        },
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.POST, re.compile(".*/api/endpoint"), callback=request_create_endpoint_in_allowlist
            )
            mac_address, vault_allowlist_ticket, vault_allowlist_contactdl = (
                "3c22fb53b701",
                "CRQ000000448344",
                "DL-eBay-itss-gns-devauth@ebay.com",
            )
            resp = self.clear_pass.create_endpoint_in_allowlist(
                mac_address=mac_address,
                vault_allowlist_ticket=vault_allowlist_ticket,
                vault_allowlist_contactdl=vault_allowlist_contactdl,
            )
            assert "true" == resp["attributes"]["Vault-Allowlist"]

    def test_update_endpoint_in_allowlist(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_update_endpoint_in_allowlist(request):

                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"status", "attributes"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "mac_address": "3c22fb53b701",
                        "status": "Known",
                        "attributes": {
                            "Vault-Allowlist-ContactDL": "DL-eBay-itss-gns-devauth@ebay.com",
                            "Vault-Allowlist": "true",
                            "Vault-Allowlist-Ticket": "CRQ000000448344",
                        },
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.PATCH,
                re.compile(".*/api/endpoint/mac-address"),
                callback=request_update_endpoint_in_allowlist,
            )
            mac_address, vault_allowlist_ticket, vault_allowlist_contactdl = (
                "3c22fb53b701",
                "CRQ000000448344",
                "DL-eBay-itss-gns-devauth@ebay.com",
            )
            resp = self.clear_pass.update_endpoint_in_allowlist(
                mac_address=mac_address,
                vault_allowlist_ticket=vault_allowlist_ticket,
                vault_allowlist_contactdl=vault_allowlist_contactdl,
            )
            assert "true" == resp["attributes"]["Vault-Allowlist"]

    def test_remove_endpoint_in_allowlist(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_remove_endpoint_in_allowlist(request):

                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json["attributes"].keys()) == {
                        "Vault-Allowlist",
                        "Vault-Allowlist-Ticket",
                        "Vault-Allowlist-ContactDL",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "mac_address": "3c22fb53b701",
                        "status": "Known",
                        "attributes": {
                            "Vault-Allowlist-ContactDL": "DL-eBay-itss-gns-devauth@ebay.com",
                            "Vault-Allowlist": "false",
                            "Vault-Allowlist-Ticket": "CRQ000000448344",
                        },
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.PATCH,
                re.compile(".*/api/endpoint/mac-address"),
                callback=request_remove_endpoint_in_allowlist,
            )
            mac_address, vault_allowlist_ticket, vault_allowlist_contactdl = (
                "3c22fb53b701",
                "CRQ000000448344",
                "DL-eBay-itss-gns-devauth@ebay.com",
            )
            resp = self.clear_pass.remove_endpoint_in_allowlist(
                mac_address=mac_address,
                vault_allowlist_ticket=vault_allowlist_ticket,
                vault_allowlist_contactdl=vault_allowlist_contactdl,
            )
            assert "false" == resp["attributes"]["Vault-Allowlist"]

    def test_trigger_coa_enforce_reauthentication(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_trigger_coa_enforce_reauthentication(request):
                headers = request.headers
                is_headers_validate = headers["Content-Type"] == "application/json"
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"content", "id", "name"}
                except Exception:
                    is_body_validate = False
                if all([is_headers_validate, is_body_validate]):
                    body_json = {
                        "content": {
                            "enf_profile_name": "Force Reauthentication",
                            "status_message": "Radius Force Reauthentication successful for client 3c22fb53b701.",
                            "mac_address": "3c22fb53b701",
                        },
                        "id": "1",
                        "name": "enfprofile_response",
                    }

                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(
                responses.POST,
                re.compile(".*/async_netd/cmdctrl/radenfprofile"),
                callback=request_trigger_coa_enforce_reauthentication,
            )
            mac_address = "3c22fb53b701"
            resp = self.clear_pass.trigger_coa_enforce_reauthentication(mac_address=mac_address)
            assert "3c22fb53b701" == resp["content"]["mac_address"]

    def test_get_sessions_by_switch_ip(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_get_session_request(request):
                querys = parse.parse_qs(parse.urlparse(request.url).query)
                is_filter_validate = querys["filter"][0] == (
                    f'{{"$and":[{{"nasipaddress":"10.249.221.12"}},'
                    f'{{"updated_at":{{"$gte":"{self.clear_pass._date_format()}"}}}}]}}'
                )
                is_limit_validate = querys["limit"][0] == "200"
                is_offset_validate = querys["offset"][0] == "0"
                is_calculate_count_validate = querys["calculate_count"][0] == "true"
                is_sort_validate = querys["sort"][0] == "-id"
                is_params_validate = all(
                    [
                        is_filter_validate,
                        is_limit_validate,
                        is_offset_validate,
                        is_calculate_count_validate,
                        is_sort_validate,
                    ]
                )
                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                if all([is_headers_validate, is_params_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "count": 139,
                        "_links": {"self": {"href": "self link"}},
                        "_embedded": {
                            "items": [
                                {
                                    "id": "006C630D",
                                    "username": "b04f131acdff",
                                    "nasipaddress": "10.249.221.12",
                                    "updated_at": "2022-12-06 08:35:59+00",
                                    "framedipaddress": "10.249.217.17",
                                    "mac_address": "B0-4F-13-1A-CD-FF",
                                    "state": "active",
                                },
                                {
                                    "id": "006C630E",
                                    "username": "b04f131acdfd",
                                    "nasipaddress": "10.249.221.12",
                                    "updated_at": "2022-12-06 08:35:59+00",
                                    "framedipaddress": "10.249.217.17",
                                    "mac_address": "B0-4F-13-1A-CD-EE",
                                    "state": "closed",
                                },
                            ]
                        },
                    }
                    return (201, headers, json.dumps(body_json))
                return (400, headers, "")

            rsps.add_callback(responses.GET, re.compile(".*/api/session"), callback=request_get_session_request)
            nasipaddress = "10.249.221.12"

            resp = self.clear_pass.get_sessions_by_switch_ip(nasipaddress=nasipaddress)
            expect_data = [
                {
                    "id": "006C630D",
                    "username": "b04f131acdff",
                    "nasipaddress": "10.249.221.12",
                    "updated_at": "2022-12-06 08:35:59+00",
                    "framedipaddress": "10.249.217.17",
                    "mac_address": "B0-4F-13-1A-CD-FF",
                    "state": "active",
                }
            ]
            assert expect_data == resp

    def test_get_endpoint_group_by_mac(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_get_endpoint_group_name_by_mac(request):

                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                if all([is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "id": 18743,
                        "mac_address": "001b4f6fd6ee",
                        "description": "",
                        "status": "Known",
                        "attributes": {"WiredDeviceType": "eBay-IPPhone"},
                        "_links": {"self": {"href": "https://lvs-clras-003.corp.ebay.com/api/endpoint/18743"}},
                    }
                    return (201, headers, json.dumps(body_json))
                return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/endpoint/mac-address"),
                callback=request_get_endpoint_group_name_by_mac,
            )
            mac_address = "001b4f6fd6ee"
            resp = self.clear_pass.get_endpoint_group_by_mac(mac_address=mac_address)
            assert "eBay-IPPhone" == resp["attributes"]["WiredDeviceType"]

    def test_get_guest_access_code(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_get_guest_access_code(request):

                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                if all([is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "count": 3,
                        "_links": {"self": {"href": "https://lvs-clras-003.corp.ebay.com/api/guest/"}},
                        "_embedded": {
                            "items": [
                                {"id": "1", "username": "900000001"},
                                {"id": "2", "username": "900000002"},
                                {"id": "3", "username": "900000003"},
                            ]
                        },
                    }
                    return (201, headers, json.dumps(body_json))
                return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/guest"),
                callback=request_get_guest_access_code,
            )
            access_code_list = self.clear_pass.get_guest_access_code()
            assert ["900000001", "900000002", "900000003"] == access_code_list

    def test_create_guest_access_code(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_token(request):
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {"grant_type", "client_secret", "client_id"}
                except Exception:
                    is_body_validate = False
                if all([is_body_validate]):
                    body_json = {"access_token": "111", "expires_in": 28800, "token_type": "Bearer", "scope": ""}
                    headers = {"Content-Type": "application/json"}
                    return (200, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/oauth"), callback=request_token)

            def request_create_guest_access_code(request):
                headers = request.headers
                is_headers_validate = headers["Authorization"] == "Bearer 111"
                body_json = json.loads(request.body)
                try:
                    is_body_validate = set(body_json.keys()) == {
                        "username",
                        "password",
                        "start_time",
                        "expire_time",
                        "enabled",
                        "notes",
                        "role_id",
                        "do_expire",
                        "expire_usage",
                        "username_auth",
                        "expire_postlogin",
                        "simultaneous_use",
                        "expired_notify_status",
                    }
                except Exception:
                    is_body_validate = False
                if all([is_body_validate, is_headers_validate]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {
                        "username": "900000005",
                        "password": "password",
                        "start_time": 1715907420,
                        "expire_time": 1716878138,
                        "enabled": True,
                        "notes": "test:Guest access code for xxx. Valid from xxx to xxx",
                        "role_id": 2,
                        "do_expire": "2",
                        "expire_usage": "0",
                        "username_auth": "1",
                        "expire_postlogin": "0",
                        "simultaneous_use": "0",
                        "expired_notify_status": "1",
                    }
                    return (201, headers, json.dumps(body_json))
                else:
                    return (400, headers, json.dumps(body_json))

            rsps.add_callback(responses.POST, re.compile(".*/api/guest"), callback=request_create_guest_access_code)
            username, password, start_time, expire_time, notes = (
                "900000005",
                "password",
                1715907420,
                1716878138,
                "test:Guest access code for xxx. Valid from xxx to xxx",
            )
            resp = self.clear_pass.create_guest_access_code(
                username=username, password=password, start_time=start_time, expire_time=expire_time, notes=notes
            )
            assert "900000005" == resp

import json
import re
import uuid
from unittest import mock

import mongomock
import responses
from gns_api.default_settings import api_settings as settings
NET_BRAIN_MONGODB = settings.NET_BRAIN_MONGODB

from gns_api.netbrain import NetBrain
from gns_api.redis_handler import RedisHandler


class TestNetbrain:
    stub_name: str
    netbrain: NetBrain

    @classmethod
    def setup_class(cls) -> None:
        cls.stub_name = "stub_name"
        cls.netbrain = NetBrain()

    def test_trigger_stub(self):
        RedisHandler.delete("token:netbrain_token")
        with responses.RequestsMock() as rsps:

            def request_token_callback(request):
                request_body = json.loads(request.body)
                has_user_name = request_body["username"] is not None
                has_password = request_body["password"] is not None
                if has_password and has_user_name:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {"token": "*" * 80, "statusCode": 790200, "statusDescription": "Success."}
                    return (200, headers, json.dumps(resp_body))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.POST, re.compile(".*/ServicesAPI/API/V1/Session"), callback=request_token_callback
            )

            def request_tenant_id_callback(request):
                token = request.headers["Token"]
                is_token_validate = token == "*" * 80
                if is_token_validate:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {
                        "tenants": [
                            {"tenantId": "60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9", "tenantName": "Initial Tenant"}
                        ],
                        "statusCode": 790200,
                        "statusDescription": "Success.",
                    }
                    return (200, headers, json.dumps(resp_body))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.GET, re.compile(".*/ServicesAPI/API/V1/CMDB/Tenants"), callback=request_tenant_id_callback
            )

            def request_domain_id_callback(request):
                token = request.headers["Token"]
                is_token_validate = token == "*" * 80
                params_list = request.url.split("?")[-1].split("&")
                params = {}
                for i in params_list:
                    k, v = i.split("=")
                    params.update({k: v})
                is_tenant_id_validate = params["tenantId"] == "60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9"
                if is_token_validate and is_tenant_id_validate:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {
                        "domains": [{"domainId": "215a7d4f-ae47-495b-a715-0b378db760bd", "domainName": "ebay"}],
                        "statusCode": 790200,
                        "statusDescription": "Success.",
                    }
                    return (200, headers, json.dumps(resp_body))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.GET, re.compile(".*/ServicesAPI/API/V1/CMDB/Domains"), callback=request_domain_id_callback
            )

            def request_submit_callback(request):
                token = request.headers["Token"]
                is_token_validate = token == "*" * 80
                request_body = json.loads(request.body)
                is_domain_id_validate = (
                    request_body["domain_setting"]["domain_id"] == "215a7d4f-ae47-495b-a715-0b378db760bd"
                )
                is_tenant_id_validate = (
                    request_body["domain_setting"]["tenant_id"] == "60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9"
                )
                is_flow_idvalidate = (
                    request_body["qapp_settings"][0]["inputVariableParameters"][0]["name"] == "flow_id"
                ) and (request_body["qapp_settings"][0]["inputVariableParameters"][0]["value"] == 1)
                if is_token_validate and is_tenant_id_validate and is_domain_id_validate and is_flow_idvalidate:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {
                        "mapId": "036a5bd6-0fcd-f3aa-6cfd-a8a6b0e6d2ac",
                        "mapName": "for-dynamic",
                        "mapType": 1,
                        "mapUrl": (
                            "map.html?t=60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9&d=21"
                            "5a7d4f-ae47-495b-a715-0b378db760bd&id=036a5bd6-0fcd-"
                            "f3aa-6cfd-a8a6b0e6d2ac&maptype=1&rba=90cb5148-8979-4"
                            "1bd-accf-5d28a374de3e"
                        ),
                        "taskId": "78d1c188-a286-42cd-a46f-b267c918450a",
                    }
                    return (200, headers, json.dumps(resp_body))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.POST, re.compile(".*/ServicesAPI/API/V1/Triggers/Run"), callback=request_submit_callback
            )

            body = self.netbrain.get_body(
                stub_name=self.stub_name, device=str(uuid.uuid4()), triggered_by="Netbrain", params={"flow_id": 1}
            )
            task_num = self.netbrain.trigger_stub(body)
            assert "78d1c188-a286-42cd-a46f-b267c918450a" == task_num

    @staticmethod
    def before_test_reset_token():
        netbrain = NetBrain()
        netbrain.domain_id = None
        netbrain.tenant_id = None
        netbrain._token = None

    def test_reset_token(self):
        RedisHandler.delete("token:netbrain_token")
        self.before_test_reset_token()
        with responses.RequestsMock() as rsps:
            resp_body = {"token": "*" * 80, "statusCode": 790200, "statusDescription": "Success."}
            rsps.add(
                responses.POST, re.compile(".*/ServicesAPI/API/V1/Session"), body=json.dumps(resp_body), status=200
            )

            resp_body = {"token": "#" * 80, "statusCode": 790200, "statusDescription": "Success."}
            rsps.add(
                responses.POST, re.compile(".*/ServicesAPI/API/V1/Session"), body=json.dumps(resp_body), status=200
            )

            def request_tenant_id_callback(request):
                token = request.headers["Token"]
                is_token_validate = token == "*" * 80
                if is_token_validate:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {
                        "tenants": [
                            {"tenantId": "60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9", "tenantName": "Initial Tenant"}
                        ],
                        "statusCode": 790200,
                        "statusDescription": "Success.",
                    }
                    return (200, headers, json.dumps(resp_body))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.GET, re.compile(".*/ServicesAPI/API/V1/CMDB/Tenants"), callback=request_tenant_id_callback
            )

            def request_domain_id_callback(request):
                token = request.headers["Token"]
                is_token_validate = token == "*" * 80
                params_list = request.url.split("?")[-1].split("&")
                params = {}
                for i in params_list:
                    k, v = i.split("=")
                    params.update({k: v})
                is_tenant_id_validate = params["tenantId"] == "60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9"
                if is_token_validate and is_tenant_id_validate:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {
                        "domains": [{"domainId": "215a7d4f-ae47-495b-a715-0b378db760bd", "domainName": "ebay"}],
                        "statusCode": 790200,
                        "statusDescription": "Success.",
                    }
                    return (200, headers, json.dumps(resp_body))
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.GET, re.compile(".*/ServicesAPI/API/V1/CMDB/Domains"), callback=request_domain_id_callback
            )

            def request_submit_callback(request):
                token = request.headers["Token"]
                is_token_validate = token == "#" * 80
                request_body = json.loads(request.body)
                is_domain_id_validate = (
                    request_body["domain_setting"]["domain_id"] == "215a7d4f-ae47-495b-a715-0b378db760bd"
                )
                is_tenant_id_validate = (
                    request_body["domain_setting"]["tenant_id"] == "60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9"
                )
                is_flow_idvalidate = (
                    request_body["qapp_settings"][0]["inputVariableParameters"][0]["name"] == "flow_id"
                ) and (request_body["qapp_settings"][0]["inputVariableParameters"][0]["value"] == 1)
                if is_token_validate and is_tenant_id_validate and is_domain_id_validate and is_flow_idvalidate:
                    headers = {"Content-Type": "application/json;charset=UTF-8"}
                    resp_body = {
                        "mapId": "036a5bd6-0fcd-f3aa-6cfd-a8a6b0e6d2ac",
                        "mapName": "for-dynamic",
                        "mapType": 1,
                        "mapUrl": (
                            "map.html?t=60af3b7c-e022-25bd-9aff-b0f9d9a0d1e9&d=21"
                            "5a7d4f-ae47-495b-a715-0b378db760bd&id=036a5bd6-0fcd-"
                            "f3aa-6cfd-a8a6b0e6d2ac&maptype=1&rba=90cb5148-8979-4"
                            "1bd-accf-5d28a374de3e"
                        ),
                        "taskId": "78d1c188-a286-42cd-a46f-b267c918450a",
                    }
                    return (200, headers, json.dumps(resp_body))
                elif not is_token_validate:
                    return (401, {}, "")
                else:
                    return (400, {}, "")

            rsps.add_callback(
                responses.POST, re.compile(".*/ServicesAPI/API/V1/Triggers/Run"), callback=request_submit_callback
            )
            body = self.netbrain.get_body(
                stub_name=self.stub_name, device=str(uuid.uuid4()), triggered_by="Netbrain", params={"flow_id": 1}
            )
            task_num = self.netbrain.trigger_stub(body)
            assert "78d1c188-a286-42cd-a46f-b267c918450a" == task_num


class TestNetBrainMongoDB:

    @classmethod
    def setup_class(cls) -> None:
        # Mock the MongoDB connection and database
        cls.mocked_mongo_client = mongomock.MongoClient()
        cls.db = cls.mocked_mongo_client[NET_BRAIN_MONGODB['db_name']]

        # Mock your collections
        cls.device_collection = cls.db['Device']
        cls.topo_collection = cls.db['L2_Topo_Type_1']

    def test_get_neighbor_interface_valid_case(self):
        # Populate mocked collections with test data
        device_id = "1"
        neighbor_device_id = "2"

        self.device_collection.insert_one({"_id": device_id, "name": "device1"})
        self.device_collection.insert_one({"_id": neighbor_device_id, "name": "device2"})

        self.topo_collection.insert_one({
            "localDevId": device_id,
            "localIntfName": "eth0",
            "nbrDevId": neighbor_device_id,
            "nbrIntfName": "eth1"
        })

        return_value = getattr(self.mocked_mongo_client, NET_BRAIN_MONGODB['db_name'])
        with mock.patch('gns_api.netbrain.get_mongodb_handle', return_value=return_value):
            result = NetBrain.get_neighbor_interface("device1", "eth0")

        assert result == ("device2", "eth1")

    def test_get_neighbor_interface_device_not_found(self):
        return_value = getattr(self.mocked_mongo_client, NET_BRAIN_MONGODB['db_name'])
        with mock.patch('gns_api.netbrain.get_mongodb_handle', return_value=return_value):
            result = NetBrain.get_neighbor_interface("device3", "eth0")

        assert result == (None, None)

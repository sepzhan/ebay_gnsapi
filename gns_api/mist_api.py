import logging
import requests
from typing import Callable, Union, Any

from gns_api.default_settings import api_settings as settings
from gns_api.singleton import SingletonMetaclass
from gns_api.structure import DictStrAny

logger = logging.getLogger(__name__)

MIST_SETTINGS = settings.MIST
LIST_SITE_PSKS = "list_site_psks"
CREATE_SITE_PSK = "create_site_psk"
UPDATE_SITE_PSK = "update_site_psk"
LIST_ORG_PSKS = "list_org_psks"
CREATE_ORG_PSK = "create_org_psk"
UPDATE_ORG_PSK = "update_org_psk"

request_body_mapping: dict[str, Callable[[dict[str, str]], dict[str, str]]] = {
    CREATE_SITE_PSK: lambda x: {
        "name": x["psk_name"],
        "passphrase": x["access_code"],
        "ssid": "eBayInet",
        "usage": "multi",
        "expire_time": x["expire_time"],
        "notify_expiry": False,
        "role": "code",
    },
    UPDATE_SITE_PSK: lambda x: {
        "name": x["psk_name"],
        "passphrase": x["access_code"],
        "ssid": "eBayInet",
        "usage": "multi",
        "expire_time": x["expire_time"],
        "notify_expiry": False,
    },
    CREATE_ORG_PSK: lambda x: {
        "max_usage": 0,
        "usage": "multi",
        "vlan_id": 3,
        "name": x["psk_name"],
        "ssid": "eBayInet",
        "passphrase": x["access_code"],
        "role": "code",
        "expire_time": x["expire_time"],
        "notify_expiry": False,
    },
    UPDATE_ORG_PSK: lambda x: {
        "max_usage": 0,
        "usage": "multi",
        "vlan_id": 3,
        "name": x["psk_name"],
        "ssid": "eBayInet",
        "passphrase": x["access_code"],
        "role": "code",
        "expire_time": x["expire_time"],
        "notify_expiry": False,
    },
}
request_params_mapping: dict[str, Callable[[dict[str, str]], dict[str, str]]] = {}


class Mist(metaclass=SingletonMetaclass):
    root = {
        LIST_SITE_PSKS: "/api/v1/sites/{}/psks",
        CREATE_SITE_PSK: "/api/v1/sites/{}/psks",
        UPDATE_SITE_PSK: "/api/v1/sites/{}/psks/{}",
        LIST_ORG_PSKS: "/api/v1/orgs/{}/psks?role=code",
        CREATE_ORG_PSK: "/api/v1/orgs/{}/psks",
        UPDATE_ORG_PSK: "/api/v1/orgs/{}/psks/{}",
    }

    def __init__(self, host: Union[str, None] = None, token: Union[str, None] = None):
        self.host: str = host or MIST_SETTINGS["host"]
        self._token: Union[str, None] = token or MIST_SETTINGS["token"]

    @property
    def headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Authorization": f"Token {self._token}"}
        return headers

    def _get_url(self, request_name: str) -> str:
        url = self.host + self.root[request_name]
        return url

    @staticmethod
    def _get_body(request_name: str, **kwargs: Any) -> dict[str, str]:
        body = request_body_mapping[request_name](kwargs)
        return body

    @staticmethod
    def _get_params(request_name: str, **kwargs: Any) -> dict[str, str]:
        params = request_params_mapping[request_name](kwargs)
        return params

    def list_site_psks(self, site_id: str) -> list[DictStrAny]:
        try:
            uri = self._get_url(LIST_SITE_PSKS).format(site_id)
            response = requests.request(
                method="GET",
                url=uri,
                headers=self.headers,
                verify=False,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            response.raise_for_status()
        return response.json()

    def create_site_psk(
            self,
            site_id: str,
            psk_name: str,
            access_code: str,
            expire_time: int
    ) -> list[DictStrAny]:
        try:
            uri = self._get_url(CREATE_SITE_PSK).format(site_id)
            response = requests.request(
                method="POST",
                url=uri,
                headers=self.headers,
                json=self._get_body(
                    CREATE_SITE_PSK,
                    psk_name=psk_name,
                    access_code=access_code,
                    expire_time=expire_time,
                ),
                verify=False,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            response.raise_for_status()
        return response.json()

    def update_site_psk(
            self,
            site_id: str,
            psk_id: str,
            psk_name: str,
            access_code: str,
            expire_time: int
    ) -> list[DictStrAny]:
        try:
            uri = self._get_url(UPDATE_SITE_PSK).format(site_id, psk_id)
            response = requests.request(
                method="PUT",
                url=uri,
                headers=self.headers,
                json=self._get_body(
                    UPDATE_SITE_PSK,
                    psk_name=psk_name,
                    access_code=access_code,
                    expire_time=expire_time,
                ),
                verify=False,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            response.raise_for_status()
        return response.json()

    def list_org_psks(self, org_id: str) -> list[DictStrAny]:
        try:
            uri = self._get_url(LIST_ORG_PSKS).format(org_id)
            response = requests.request(
                method="GET",
                url=uri,
                headers=self.headers,
                verify=False,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            response.raise_for_status()
        return response.json()

    def create_org_psk(
            self,
            org_id: str,
            psk_name: str,
            access_code: str,
            expire_time: int
    ) -> list[DictStrAny]:
        try:
            uri = self._get_url(CREATE_ORG_PSK).format(org_id)
            response = requests.request(
                method="POST",
                url=uri,
                headers=self.headers,
                json=self._get_body(
                    CREATE_ORG_PSK,
                    psk_name=psk_name,
                    access_code=access_code,
                    expire_time=expire_time,
                ),
                verify=False,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            response.raise_for_status()
        return response.json()

    def update_org_psk(
            self,
            org_id: str,
            psk_id: str,
            psk_name: str,
            access_code: str,
            expire_time: int
    ) -> list[DictStrAny]:
        try:
            uri = self._get_url(UPDATE_ORG_PSK).format(org_id, psk_id)
            response = requests.request(
                method="PUT",
                url=uri,
                headers=self.headers,
                json=self._get_body(
                    UPDATE_ORG_PSK,
                    psk_name=psk_name,
                    access_code=access_code,
                    expire_time=expire_time,
                ),
                verify=False,
            )
        except Exception as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if not response.ok:
            response.raise_for_status()
        return response.json()

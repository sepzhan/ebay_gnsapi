import logging
from typing import Any

import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning

from gns_api.default_settings import api_settings as settings
from gns_api.singleton import SingletonMetaclass
from gns_api.utils import generate_response_detail_info

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)

MMI_SETTINGS = settings.MMI
TIMEOUT = MMI_SETTINGS.get("timeout", 5) or 5

IS_ALLOWED = "is_allowed"


class MMI(metaclass=SingletonMetaclass):
    root = {
        IS_ALLOWED: "/api/change/check/{}",
    }

    def __init__(self, host: str | None = None):
        self.host = host or MMI_SETTINGS["host"]

    def _get_url(self, request_name: str) -> str:
        url = self.host + self.root[request_name]
        return url

    def _validate(self, resp: requests.Response) -> requests.Response:
        if resp.status_code == 400:
            kwargs: Any = {"method": resp.request.method, "url": resp.request.url, "headers": resp.request.headers}
            if resp.request.method == "GET":
                response = requests.request(timeout=TIMEOUT, verify=False, **kwargs)
            else:
                kwargs.update({"data": resp.request.body})
                response = requests.request(timeout=TIMEOUT, verify=False, **kwargs)
            return response
        return resp

    def is_allowed(self, cr_number: str) -> bool | None:
        response = requests.get(
            url=self._get_url(request_name=IS_ALLOWED).format(cr_number),
            timeout=TIMEOUT,
            verify=False,
        )
        response = self._validate(response)

        if not response.ok:
            logger.error(generate_response_detail_info("get MMI info by CR number", response))
            if response.status_code == 404:
                return None
            response.raise_for_status()
        current_status = response.json().get("currentStatus")
        if current_status == "CHANGE ALLOWED":
            return True
        return False

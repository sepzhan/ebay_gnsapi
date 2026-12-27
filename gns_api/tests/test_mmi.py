import json
import re
from urllib import parse

import responses

from gns_api.mmi import MMI


class TestMMI:
    summary: str
    description: str
    note: str
    mmi: MMI

    @classmethod
    def setup_class(cls) -> None:
        cls.summary = "summary"
        cls.description = "description"
        cls.note = "note"
        cls.mmi = MMI()

    def test_is_allowed(self):
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:

            def request_is_allowed(request):
                headers = request.headers
                if all([headers]):
                    headers = {"Content-Type": "application/json"}
                    body_json = {"currentStatus": "CHANGE ALLOWED", "message": "Change is allowed"}
                    return (200, headers, json.dumps(body_json))
                return (400, headers, "")

            rsps.add_callback(
                responses.GET,
                re.compile(".*/api/change/check"),
                callback=request_is_allowed,
            )
            cr_number = "CHG25387956"
            resp = self.mmi.is_allowed(cr_number=cr_number)
            assert resp is True

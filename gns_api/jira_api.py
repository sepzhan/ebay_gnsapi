import json
import logging
from ssl import SSLCertVerificationError
from typing import Callable, Union, Any

from retry import retry

from gns_api.default_settings import api_settings as settings
from gns_api.singleton import SingletonMetaclass

import base64
from tlslite.utils import keyfactory
import oauth2 as oauth
import importlib.resources

logger = logging.getLogger(__name__)

JIRA_SETTINGS = settings.JIRA
CREATE_ISSUE = "create_issue"
ADD_WATCHERS = "add_watchers"
ACCESS_JIRA_API_RETRY_TIMES = 3
ACCESS_JIRA_API_DELAY_SECONDS = 1

request_body_mapping: dict[str, Callable[[dict[str, str]], dict[str, str]]] = {
    CREATE_ISSUE: lambda x: {
        "fields": {
            "project": {
                "id": x["project_id"]
            },
            "summary": x["summary"],
            "issuetype": {
                "id": x["issuetype_id"]
            },
            "assignee": {
                "name": x["assignee"]
            },
            "priority": {
                "id": x["priority_id"]
            },
            "description": x["description"],
            "components": [
                {
                    "id": x["components_id"]
                }
            ]
        }
    },
    ADD_WATCHERS: lambda x: x["watcher"],
}


class SignatureMethodRSASHA1(oauth.SignatureMethod):
    name = "RSA-SHA1"

    def signing_base(self, request, consumer, token):
        if not hasattr(request, "normalized_url") or request.normalized_url is None:
            raise ValueError("Base URL for request is not set.")

        sig = (
            oauth.escape(request.method),
            oauth.escape(request.normalized_url),
            oauth.escape(request.get_normalized_parameters()),
        )

        key = f"{oauth.escape(consumer.secret)}&"
        if token:
            key += oauth.escape(token.secret)
        raw = "&".join(sig)
        return key, raw

    def sign(self, request, consumer, token):
        """Builds the base signature string."""
        key, raw = self.signing_base(request, consumer, token)

        # with importlib.resources.path("gns_api.keys", "jira_privatekey.pcks8") as key_path:
        #     with open(key_path, "rb") as f:
        #         data = f.read().decode("utf-8").strip()
        data = JIRA_SETTINGS["oauth_private_key"].strip()
        private_key = keyfactory.parsePrivateKey(data)
        signature = private_key.hashAndSign(raw.encode("utf-8"))

        return base64.b64encode(signature).decode("utf-8")


class Jira(metaclass=SingletonMetaclass):
    root = {
        CREATE_ISSUE: "/rest/api/2/issue",
        ADD_WATCHERS: "/rest/api/2/issue/{}/watchers",
    }

    def __init__(
            self,
            host: Union[str, None] = None,
            oauth_token: Union[str, None] = None,
            oauth_token_secret: Union[str, None] = None,
            consumer_key: Union[str, None] = None,
            consumer_secret: Union[str, None] = None,
    ) -> None:
        self.host: str = host or JIRA_SETTINGS["host"]
        self._oauth_token: Union[str, None] = oauth_token or JIRA_SETTINGS["oauth_token"]
        self._oauth_token_secret: Union[str, None] = oauth_token_secret or JIRA_SETTINGS["oauth_token_secret"]
        self._consumer = oauth.Consumer(
            consumer_key or JIRA_SETTINGS["consumer_key"],
            consumer_secret or JIRA_SETTINGS["consumer_secret"]
        )

    @property
    def headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        return headers

    def _get_url(self, request_name: str) -> str:
        url = self.host + self.root[request_name]
        return url

    @staticmethod
    def _get_body(request_name: str, **kwargs: Any) -> bytes:
        body = request_body_mapping[request_name](kwargs)
        json_string = json.dumps(body)
        byte_body = json_string.encode("utf-8")
        return byte_body

    @property
    def generate_client(self) -> oauth.Client:
        access_token = oauth.Token(self._oauth_token, self._oauth_token_secret)
        client = oauth.Client(self._consumer, access_token)
        client.set_signature_method(SignatureMethodRSASHA1())
        return client

    @retry(
        exceptions=(SSLCertVerificationError, Exception),
        tries=ACCESS_JIRA_API_RETRY_TIMES,
        delay=ACCESS_JIRA_API_DELAY_SECONDS,
    )
    def create_issue(
            self,
            project_id: str,
            summary: str,
            issuetype_id: str,
            assignee: str,
            priority_id: str,
            description: str,
            components_id: str,
    ) -> str:
        try:
            uri = self._get_url(CREATE_ISSUE)
            response, content = self.generate_client.request(
                uri=uri,
                method="POST",
                body=self._get_body(
                    CREATE_ISSUE,
                    project_id=project_id,
                    summary=summary,
                    issuetype_id=issuetype_id,
                    assignee=assignee,
                    priority_id=priority_id,
                    description=description,
                    components_id=components_id,
                ),
                headers=self.headers,
            )
        except (SSLCertVerificationError, Exception) as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if response["status"] != "201":
            raise Exception(f"Should have access! Status: {response['status']}")
        return json.loads(content.decode("utf-8"))["key"]

    @retry(
        exceptions=(SSLCertVerificationError, Exception),
        tries=ACCESS_JIRA_API_RETRY_TIMES,
        delay=ACCESS_JIRA_API_DELAY_SECONDS,
    )
    def add_watchers(
            self,
            issue_id: str,
            watcher: str,
    ) -> None:
        try:
            uri = self._get_url(ADD_WATCHERS).format(issue_id)
            response, content = self.generate_client.request(
                uri=uri,
                method="POST",
                body=self._get_body(
                    ADD_WATCHERS,
                    watcher=watcher,
                ),
                headers=self.headers,
            )
        except (SSLCertVerificationError, Exception) as exc:
            import traceback

            logger.error(traceback.format_exc())
            raise exc
        if response["status"] != "204":
            raise Exception(f"Should have access! Status: {response['status']}")
        return response

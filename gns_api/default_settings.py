"""
Settings for GNS_API are all namespaced in the GNS_API_SETTINGS setting.
For example your project's `settings.py` file might look like this:

GNS_API_SETTINGS = {
    "TOKEN_REDIS": {
        "host": "127.0.0.1",
        ...
        "ssl": False,
    },
    "NET_BRAIN": {
        "host": "https://lvs-nbweq-001.corp.ebay.com",
        ...
        "token_cache": "redis",
    },
}

This module provides the `api_setting` object, that is used to access
REST framework settings, checking for user settings first, then falling
back to the defaults.
"""
from django.conf import settings

# Import from `django.core.signals` instead of the official location
# `django.test.signals` to avoid importing the test module unnecessarily.
from django.core.signals import setting_changed
from django.utils.module_loading import import_string

GNS_API_SETTINGS = {
    "TOKEN_REDIS": {
        "host": "127.0.0.1",
        "port": 6379,
        "db": 0,
        "password": None,
        "ssl": False,
    },
    "NET_BRAIN": {
        "host": "https://lvs-nbweq-001.corp.ebay.com",
        "user_name": "ansible_netbrain",
        "password": "",
        "timeout": None,
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
    },
    "NET_BRAIN_MONGODB": {
        "db_name": "ebay",
        "host": "127.0.0.1",
        "port": 27017,
        "username": "xx",
        "password": "xx",
        "authsource": "ebay",
    },
    "SMART_IT": {
        "host": "https://ebay-qa-restapi.onbmc.com",
        "search_cr_url": "https://ebay-qa-smartit.onbmc.com/smartit/app/#/search/",
        "user_name": "lighthouse_qa",
        "password": "",
        "timeout": None,
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
        "templates": {
            "create_work_order": {
                "Template Name": "Lighthouse- Self Healing",
                "RequesterLoginID": "lighthouse_qa",
                "TemplateID": "IDGA49C8ECKI9AQH21H8QG46TUGHC9",
            },
            "create_incident_ticket": {
                "HPD_TemplateName": "Lighthouse - DevOps",
                "Login_ID": "lighthouse_qa",
                "First_Name": "Lighthouse",
                "Last_Name": "ITSM",
                "TemplateID": "AGGAQJAYF09TKAQ3UARPQ2VTUO5Y0T",
                "Status": "In Progress",
            },
            "create_incident_ticket_for_self_healing": {
                "HPD_TemplateName": "Lighthouse - DevOps",
                "Login_ID": "lighthouse_qa",
                "First_Name": "Lighthouse",
                "Last_Name": "ITSM",
                "TemplateID": "AGGAQJAYF09TKAQ3UARPQ2VTUO5Y0T",
                "Status": "In Progress",
            },
            "create_change_request_for_quick_allow_list": {
                "Requestor ID": "lighthouseitsm",
            },
        },
    },
    "SNow": {
        "vip_host": "https://ebaysnowestest.ebaysnq.svc.130.tess.io",
        "host": "https://ebayinctest.service-now.com",
        "user_name": "u_sa_ebay_lighthouse",
        "password": "xxx",
        "grant_type": "xxx",
        "client_id": "xxx",
        "client_secret": "xxx",
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
        "timeout": None,
        "request_body_mapping": {
            "create_change_request": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_change_mgmt_import_change_api_data",
                "payload": {
                    "short_description": x["short_description"],
                    "category": "GNS DevTooling",
                    "type": "Maintenance",
                    "subtype": "Lighthouse",
                    "cis": "lvs-clras-003.corp.ebay.com",
                    "implementation_plan": x["implementation_plan"],
                    "verification_plan": x["verification_plan"],
                    "rollback_plan": x["rollback_plan"],
                    "business_justification": x["business_justification"],
                    "environment": "Production",
                    "assigned_group": "GNS_DevTooling",
                    "requested_by": x["requested_by"],
                    "human_trigger": "true",
                    "status": x["status"],
                },
            },
            "create_change_request_general": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_change_mgmt_import_change_api_data",
                "payload": {
                    "short_description": x["short_description"],
                    "category": x["category"],
                    "type": x["type"],
                    "subtype": x["subtype"],
                    "cis": x["cis"],
                    "implementation_plan": x["implementation_plan"],
                    "verification_plan": x["verification_plan"],
                    "rollback_plan": x["rollback_plan"],
                    "business_justification": x["business_justification"],
                    "environment": x["environment"],
                    "assigned_group": x["assigned_group"],
                    "human_trigger": x["human_trigger"],
                    "status": x["status"],
                },
            },
            "update_change_request": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_change_mgmt_import_change_api_data",
                "payload": {"status": x["status"], "transactionid": x["transactionid"]},
            },
            "create_incident_ticket": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident",
                "payload": {
                    "short_description": x["short_description"],
                    "description": x["description"],
                    "state": x["state"],
                    "requester": x["requester"],
                    "reported_by": x["reported_by"],
                    "assignment_group": x["assignment_group"],
                    "assigned_to": x["assigned_to"],
                    "incident_class": x["incident_class"],
                    "category": x["category"],
                    "cat": x["cat"],
                    "type": x["type"],
                    "subtype": x["subtype"],
                    "cis": x["cis"],
                    "workstream": x["workstream"],
                },
            },
            "update_incident_ticket": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident",
                "payload": {
                    "state": x["state"],
                    "close_code": x["close_code"],
                    "close_notes": x["close_notes"],
                    "transactionid": x["transactionid"],
                },
            },
            "create_incident_task": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident_task",
                "payload": {
                    "incident": x["incident"],
                    "short_description": x["short_description"],
                    "description": x["description"],
                    "state": x["state"],
                    "notes": x["notes"],
                    "cis": x["cis"],
                    "itask_type": x["itask_type"],
                    "assignment_group": x["assignment_group"],
                    "category": x["category"],
                    "type": x["type"],
                    "subtype": x["subtype"],
                },
            },
            "update_incident_task": lambda x: {
                "source": "lighthouse",
                "table": "u_import_incident_task",
                "payload": {
                    "state": x["state"],
                    "notes": x["notes"],
                    "transactionid": x["transactionid"],
                },
            },
            "create_standard_request": lambda x: {
                "source": "lighthouse",
                "table": "x_ebay_service_por_import_standard_request",
                "payload": x["payload"],
            },
        },
    },
    "MMI": {
        "host": "http://mmiapi.vip.qa.ebay.com",
        "timeout": None,
    },
    "slack": {
        "host": "https://slack.com",
        "post_slack_message": "/api/chat.postMessage",
        "token": "xxxxxxxxxx",
        "channels": {"netsec_console": "G013ES3E9EK"},
    },
    "CLEAR_PASS": {
        "master_host": "https://lvs-clras-003.corp.ebay.com",
        "standby_host": "xxx",
        "client_secret_for_qal": "",
        "client_secret_for_tempdb": "",
        "grant_type": "client_credentials",
        "timeout": None,
        "client_id_for_qal": "lh_endpoint",
        "client_id_for_tempdb": "tempdb",
        "redis_lock_prefix": None,
        "redis_lock_key": None,
        "redis_token_prefix": None,
        "redis_token_key": None,
        "token_cache": "redis",
        "trigger_coa_username": "lh_endpoint_api",
        "trigger_coa_password": "",
        "allow_list": "Vault-Allowlist",
        "allow_list_ticket": "Vault-Allowlist-Ticket",
        "allow_list_contact_dl": "Vault-Allowlist-ContactDL",
        "sync_endpoint_retry_times": None,
        "sync_endpoint_delay_seconds": None,
    },
    "ATOM": {
        "email_host": "atom.corp.ebay.com",
        "email_sender": "Lighthouse_NO_REPLY@ebay.com",
        "gcma_devops_email": "mailto:DL-eBay-itss-gcma-devops@ebay.com",
    },
    "LDAP": {
        "host": "ldaps://ldaps.corp.ebay.com",
        "port": 636,
        "username": "",
        "password": "",
        "search_scope": "",
        "search_filter": lambda x: f'(&(objectClass=user)(sAMAccountName={x["user"]}))',
        "base_dn": "ou=Accounts_User,dc=corp,dc=ebay,dc=com",
    },
    "IPAM": {
        "host": "https://gns-ipam.corp.ebay.com",
        "username": "_Ansible_READONLY",
        "password": "xxx",
    },
    "MIST": {
        "host": "https://api.ac2.mist.com",
        "token": "xxx",
    },
    "JIRA": {
        "host": "https://jirap.corp.ebay.com",
        "oauth_token": "xxxx",
        "oauth_token_secret": "xxxx",
        "consumer_key": "xxxx",
        "consumer_secret": "dont_care",
        "oauth_private_key": "xxx",
    },
}

# List of settings that may be in string import notation.
IMPORT_STRINGS = [
    "TOKEN_REDIS",
    "NET_BRAIN",
    "NET_BRAIN_MONGODB",
    "SMART_IT",
    "SNow",
    "MMI",
    "slack",
    "CLEAR_PASS",
    "ATOM",
    "LDAP",
    "IPAM",
    "MIST",
    "JIRA",
]

# List of settings that have been removed
REMOVED_SETTINGS = []


def perform_import(val, setting_name):
    """
    If the given setting is a string import notation,
    then perform the necessary import or imports.
    """
    if val is None:
        return None
    if isinstance(val, str):
        return import_from_string(val, setting_name)
    if isinstance(val, (list, tuple)):
        return [import_from_string(item, setting_name) for item in val]
    return val


def import_from_string(val, setting_name):
    """
    Attempt to import a class from a string representation.
    """
    try:
        return import_string(val)
    except ImportError as exc:
        msg = f"Could not import '{val}' for API setting '{setting_name}'. {exc.__class__.__name__}: {exc}."
        raise ImportError(msg) from exc


class APISettings:
    """
    A settings object that allows REST Framework settings to be accessed as
    properties. For example:

        from gns_api.settings import api_settings
        print(api_settings.DEFAULT_RENDERER_CLASSES)

    Any setting with string import paths will be automatically resolved
    and return the class, rather than the string literal.

    Note:
    This is an internal class that is only compatible with settings namespaced
    under the GNS_API_SETTINGS name. It is not intended to be used by 3rd-party
    apps, and test helpers like `override_settings` may not work as expected.
    """

    def __init__(self, user_settings=None, defaults=None, import_strings=None):
        if user_settings:
            self._user_settings = self.__check_user_settings(user_settings)
        self.defaults = defaults or GNS_API_SETTINGS
        self.import_strings = import_strings or IMPORT_STRINGS
        self._cached_attrs = set()

    @property
    def user_settings(self):
        if not hasattr(self, "_user_settings"):
            self._user_settings = getattr(settings, "GNS_API_SETTINGS", {})
        return self._user_settings

    def __getattr__(self, attr):
        if attr not in self.defaults:
            raise AttributeError(f"Invalid API setting: '{attr}'")

        try:
            # Check if present in user settings
            val = self.user_settings[attr]
        except KeyError:
            # Fall back to defaults
            val = self.defaults[attr]

        # Coerce import strings into classes
        if attr in self.import_strings:
            val = perform_import(val, attr)

        # Cache the result
        self._cached_attrs.add(attr)
        setattr(self, attr, val)
        return val

    def __check_user_settings(self, user_settings):
        SETTINGS_DOC = "https://www.django-rest-framework.org/api-guide/settings/"  # pylint: disable=invalid-name
        for setting in REMOVED_SETTINGS:
            if setting in user_settings:
                raise RuntimeError(
                    f"The '{setting}' setting has been removed.Please refer to '{SETTINGS_DOC}' for available settings."
                )
        return user_settings

    def reload(self):
        for attr in self._cached_attrs:
            delattr(self, attr)
        self._cached_attrs.clear()
        if hasattr(self, "_user_settings"):
            delattr(self, "_user_settings")


api_settings = APISettings(None, GNS_API_SETTINGS, IMPORT_STRINGS)


def reload_api_settings(*args, **kwargs):
    setting = kwargs["setting"]
    if setting == "GNS_API_SETTINGS":
        api_settings.reload()


setting_changed.connect(reload_api_settings)

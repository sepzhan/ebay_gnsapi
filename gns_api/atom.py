import logging
import smtplib
from email.header import Header
from email.mime.text import MIMEText
from typing import Any, Callable

import urllib3
from urllib3.exceptions import InsecureRequestWarning

from gns_api.default_settings import api_settings as settings
from gns_api.singleton import SingletonMetaclass

from .structure import ListStr

logger = logging.getLogger(__name__)
urllib3.disable_warnings(InsecureRequestWarning)
ATOM_SETTINGS = settings.ATOM
SMART_IT_SETTINGS = settings.SMART_IT

GCMA_DEVOPS_EMAIL = ATOM_SETTINGS.get("gcma_devops_email")
SEARCH_CR_URL = SMART_IT_SETTINGS.get("search_cr_url")

QUICK_ALLOW_LIST_SUCCESS_EMAIL = "quick_allow_list_success_email"
QUICK_ALLOW_LIST_ERROR_EMAIL = "quick_allow_list_error_email"
QUICK_ALLOW_LIST_USER_GUIDE = (
    "https://ebayinc.sharepoint.com/:p:/s/ocio-gns/ESVaJKk-VO5Pprg3RZZHMlABJFKEyfkKphVO0O14K-4MDw?e=ITXfEz"
)
NOTE_ROOT_CAUSE_SET_MAINTAIN_REMINDER_EMAIL = "note_root_cause_set_maintain_reminder_email"
CREATE_GUEST_ACCESS_CODE_SUCCESS_EMAIL = "create_guest_access_code_success_email"
CREATE_GUEST_ACCESS_CODE_ERROR_EMAIL = "create_guest_access_code_error_email"
CREATE_OR_UPDATE_MIST_WIFI_ACCESS_CODE_SUCCESS_EMAIL = "create_or_update_mist_wifi_access_code_success_email"
CREATE_OR_UPDATE_MIST_WIFI_ACCESS_CODE_ERROR_EMAIL = "create_or_update_mist_wifi_access_code_error_email"

email_message_mapping: dict[str, Callable[[Any], str]] = {
    QUICK_ALLOW_LIST_SUCCESS_EMAIL: lambda x: f"""
    <h3>Your request has been submitted!</h3>
    <p style="text-indent: 2em;"><strong>Allowlist Name:</strong> {x["allowlist_name"]}</p>
    <p style="text-indent: 2em;"><strong>MAC Address:</strong> {x["mac_address"]}</p>
    <p style="text-indent: 2em;"><strong>Request Type:</strong> {x["request_type"]}</p>
    <p style="text-indent: 2em;"><strong>Team Email:</strong> {x["team_email"]}</p>
    <p style="text-indent: 2em;"><strong>Business Justifications:</strong> {x["business_justification"]}</p>
    <p><a href="{SEARCH_CR_URL}{x["cr_number"]}"><strong>{x["cr_number"]}</strong></a> is waiting for your manager's approval.</p>
    <p>Go to Quick Allow List portal to check the <a href="{x["share_link"]}"><strong>latest status</strong></a>.</p>
    <p>Get Quick Allow List <a href="{QUICK_ALLOW_LIST_USER_GUIDE}"><strong>User Guide</strong></a>.</p>
    <p>Find an issue? Report to <a href="{GCMA_DEVOPS_EMAIL}"><strong>GNS DevTooling Team</strong></a>.</p>
    """,
    QUICK_ALLOW_LIST_ERROR_EMAIL: lambda x: f"""
    <h3>Your request has been submitted!</h3>
    <p style="text-indent: 2em;"><strong>Allowlist Name:</strong> {x["allowlist_name"]}</p>
    <p style="text-indent: 2em;"><strong>MAC Address:</strong> {x["mac_address"]}</p>
    <p style="text-indent: 2em;"><strong>Request Type:</strong> {x["request_type"]}</p>
    <p style="text-indent: 2em;"><strong>Team Email:</strong> {x["team_email"]}</p>
    <p style="text-indent: 2em;"><strong>Business Justifications:</strong> {x["business_justification"]}</p>
    <p>Error to create CRQ. Pls report this issue to <a href="{GCMA_DEVOPS_EMAIL}"><strong>GNS DevTooling Team</strong></a>.</p>
    <p>Go to Quick Allow List portal to check the <a href="{x["share_link"]}"><strong>latest status</strong></a>.</p>
    <p>Get Quick Allow List <a href="{QUICK_ALLOW_LIST_USER_GUIDE}"><strong>User Guide</strong></a>.</p>
    <p>Find an issue? Report to <a href="{GCMA_DEVOPS_EMAIL}"><strong>GNS DevTooling Team</strong></a>.</p>
    """,
    NOTE_ROOT_CAUSE_SET_MAINTAIN_REMINDER_EMAIL: lambda x: f"""
    <html>
      <body>
        <p>For {x["cr_number"]}, you might forget to set 'Maintain' for the impacted devices and interfaces which has
        triggered the below false alerts. Please go to
        <a href="https://lighthouse.corp.ebay.com/inventory/device/all">Lighthouse</a> to set 'Maintain' for the
        relevant devices or interfaces immediately.</p>
        <p>If any issue, please report to
        <a href="mailto:dl-ebay-cns-devtooling@ebay.com">DL-ebay-CNS-DevTooling@ebay.com</a>.</p>
        <table border="1">
           {x["event_table_content"]}
        </table>
      </body>
    </html>
    """,
    CREATE_GUEST_ACCESS_CODE_SUCCESS_EMAIL: lambda x: f"""
    <html>
        <head>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                }}
                .container {{
                    margin: 20px;
                }}
                .code {{
                    color: #007bff;
                    font-weight: bold;
                }}
                table {{
                    border-collapse: collapse;
                    width: 100%;
                    margin-bottom: 20px;
                }}
                th, td {{
                    border: 1px solid #ccc;
                    padding: 8px;
                    text-align: left;
                }}
                th {{
                    background-color: #007bff;
                    color: white;
                    font-weight: bold;
                    text-align: center;
                }}
                .center-text {{
                    text-align: center;
                }}
                hr {{
                    border-color: #ccc;
                    margin-bottom: 20px;
                }}
                .footer {{
                    font-size: smaller;
                    color: #666;
                }}
                .footer a {{
                    color: #666;
                    text-decoration: none;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <p>Hello,</p>
                <p>Please find the Guest WiFi access code for week <span class="code">{x["account_activation"]}</span>. eBay guests can go to the <a href="https://ebayguestwifi.corp.ebay.com/guest/accesscode.php">guest access code login page</a> to log in the Guest WiFi.</p>
                <p>Access Code: <span class="code">{x["access_code"]}</span></p>
                <table>
                    <tr><th colspan="2" class="center-text">Account Details</th></tr>
                    <tr><td>Access Code</td><td class="code">{x["access_code"]}</td></tr>
                    <tr><td>Role</td><td>[Guest]</td></tr>
                    <tr><td>Current State</td><td>Pending</td></tr>
                    <tr><td>Account Activation</td><td>Monday, {x["account_activation"]}, 3:00 AM</td></tr>
                    <tr><td>Account Expiration</td><td>Monday, {x["account_expiration"]}, 3:00 AM</td></tr>
                </table>
                <hr>
                <div class="footer">Generated from Lighthouse automation workflow<br>Contact support team: <a href="mailto:dl-ebay-cns-devtooling@ebay.com">dl-ebay-cns-devtooling@ebay.com</a></div>
            </div>
        </body>
    </html>
    """,
    CREATE_GUEST_ACCESS_CODE_ERROR_EMAIL: lambda x: """
    <html>
        <head>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                }}
                .container {{
                    margin: 20px;
                }}
                hr {{
                    border-color: #ccc;
                    margin-bottom: 20px;
                }}
                .footer {{
                    font-size: smaller;
                    color: #666;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <p>Hello,</p>
                <p>Please be aware the automation task of Guest Access Code generation is failed. <a href="mailto:netops@ebay.com" style="color: red; font-weight: bold;">IRT team</a> <span style="color: red; font-weight: bold;">will create the codes manually.</span></p>
                <hr>
                <div class="footer">Generated from Lighthouse automation workflow<br>Contact support team: <a href="mailto:dl-ebay-cns-devtooling@ebay.com">dl-ebay-cns-devtooling@ebay.com</a></div>
            </div>
        </body>
    </html>
    """,
    CREATE_OR_UPDATE_MIST_WIFI_ACCESS_CODE_SUCCESS_EMAIL: lambda x: f"""
<html lang="en">
<head>
    <style>
        body {{
            font-family: Arial, sans-serif;
            line-height: 1.6;
            padding: 20px;
            background-color: #f4f4f4;
        }}

        .container {{
            background: white;
            padding: 20px;
            border-radius: 5px;
            box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
        }}

        .code {{
            color: #007bff;
            font-weight: bold;
        }}
        
        .footer {{
            margin-top: 20px;
            font-size: 0.9em;
            color: #777;
        }}
    </style>
</head>
<body>
<div class="container">
    <p>Hello,</p>
    <p>Please find the guest eBayInet WiFi access code activated <strong class="code">from {x["account_activation"]}
        to {x["account_expiration"]}</strong> (local time).</p>
    <p>Access Code: <strong class="code">{x["access_code"]}</strong></p>
    <p><img src="data:image/png;base64,{x['qr_code_base64']}" alt="eBayInet WiFi access code" /></p>
    <p><strong>Instructions to connect:</strong></p>
    <ul>
        <li>For phones, scan the QR code and it should automatically connect.</li>
        <li>For laptops or desktops:
            <ol>
                <li>Open the WiFi settings on your device, and choose "eBayInet" from the list of available networks.
                </li>
                <li>It will prompt for a key. Enter the Access Code.</li>
                <li>Now that you've connected to the eBayInet WiFi.</li>
            </ol>
        </li>
    </ul>
    <hr>
    <div class="footer">
        <p>Generated from Lighthouse automation workflow</p>
        <p>Contact support team: <a href="mailto:dl-ebay-nse@ebay.com">dl-ebay-nse@ebay.com</a>
        </p>
    </div>
</div>
</body>
</html>
""",
    CREATE_OR_UPDATE_MIST_WIFI_ACCESS_CODE_ERROR_EMAIL: lambda x: f"""
<html lang="en">
<head>
    <style>
        body {{
            font-family: Arial, sans-serif;
            line-height: 1.6;
            padding: 20px;
            background-color: #f4f4f4;
        }}

        .container {{
            background: white;
            padding: 20px;
            border-radius: 5px;
            box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
        }}

        .footer {{
            margin-top: 20px;
            font-size: 0.9em;
            color: #555;
        }}
    </style>
</head>
<body>
<div class="container">
    <p>Hello,</p>
    <p>Please be aware the automation task of guest eBayInet WiFi access code generation is failed.
        <a href="mailto:dl-ebay-irt@ebay.com" style="font-weight: bold;">@IRT team</a><span
                style="font-weight: bold;">&lt;dl-ebay-irt@ebay.com&gt;</span>
        will create the code manually as soon as possible.
    </p>
    <p>KB link: <a
            href="https://ebayinc.service-now.com/now/nav/ui/classic/params/target/kb_template_how_to.do%3Fsys_id%3D5ad1744287995e50d9b423f9fdbb3502%26sysparm_record_target%3Dkb_knowledge%26sysparm_record_row%3D2%26sysparm_record_rows%3D12%26sysparm_record_list%3DauthorDYNAMIC90d1921e5f510100a9ad2572f2b477fe%255Eworkflow_state%2521%253Dretired%255Ekb_knowledge_base%2521%253D05b7cac1ff133100158bffffffffffc4%255Ekb_knowledge_base%2521%253D11dfcebe13f1abc8c20457963244b0d7%255EORDERBYDESCnumber">How
        to Manually Create Limited Time Access Code for eBayInet in Internet-Only Office</a></p>
    <hr>
    <div class="footer">
        <p>Generated from Lighthouse automation workflow</p>
        <p>Contact support team: <a href="mailto:dl-ebay-nse@ebay.com">dl-ebay-nse@ebay.com</a>
        </p>
    </div>
</div>
</body>
</html>
""",
}


class Atom(metaclass=SingletonMetaclass):
    def __init__(self, mail_host: str | None = None, mail_sender: str | None = None):
        self.email_host = mail_host or ATOM_SETTINGS["email_host"]
        self.email_sender = mail_sender or ATOM_SETTINGS["email_sender"]

    def get_message(self, email_type: str, **kwargs: Any) -> str:
        message = email_message_mapping[email_type](kwargs)
        return message

    def send_email_by_atom(
        self,
        email_receivers: ListStr,
        message: str,
        subject_content: str,
        email_bcc: ListStr | None = None,
        email_cc: ListStr | None = None,
    ) -> None:
        message_html = MIMEText(message, "html", "utf-8")
        message_html["From"] = f"Lighthouse<{self.email_sender}>"
        message_html["To"] = "".join(i + "," for i in email_receivers)
        message_html["Subject"] = Header(subject_content, "utf-8")

        stp = smtplib.SMTP()
        stp.connect(self.email_host, 25)
        try:
            if email_bcc:
                message_html["Bcc"] = "".join(i + "," for i in email_bcc)
                stp.sendmail(self.email_sender, email_receivers + email_bcc, message_html.as_string())
            elif email_cc:
                message_html["Cc"] = "".join(i + "," for i in email_cc)
                stp.sendmail(self.email_sender, email_receivers + email_cc, message_html.as_string())
            else:
                stp.sendmail(self.email_sender, email_receivers, message_html.as_string())
        except Exception as exc:
            logger.error(f"Email sending failed with exception: {exc.args}")
        finally:
            stp.quit()

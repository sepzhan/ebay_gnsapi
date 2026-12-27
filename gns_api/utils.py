import requests


def generate_response_detail_info(action_description: str, response: requests.Response) -> str:
    error_info = f"""[Action]: {action_description}
                  Request info as follow:
                  [URL]:{response.request.url}
                  [BODY]:{response.request.body!r}
                  [HEADERS]:{response.request.headers}
                  Response info as follow:
                  [URL]:{response.url}
                  [BODY]:{response.text}
                  [HEADERS]:{response.headers}"""
    return error_info

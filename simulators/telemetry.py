"""Send synthetic sensor samples through the same authenticated API as the web client."""
import argparse
import getpass
import json
import urllib.request
from http.cookiejar import CookieJar
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", type=int)
    parser.add_argument("--username", default="quality")
    parser.add_argument("--url", default="http://127.0.0.1:8090/api")
    parser.add_argument("--excursion", action="store_true")
    args = parser.parse_args()
    jar = CookieJar()
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar))

    def request(path, data=None):
        csrf = next((cookie.value for cookie in jar if cookie.name == "csrftoken"), "")
        return json.load(client.open(urllib.request.Request(args.url + path,
            data=json.dumps(data).encode() if data is not None else None,
            headers={"Content-Type": "application/json", "X-CSRFToken": csrf}), timeout=10))

    request("/csrf")
    request("/login", {"username": args.username, "password": getpass.getpass()})
    print(request("/telemetry", {"device": args.device, "sample": str(uuid4()),
                                  "value": 90 if args.excursion else 50, "humidity": 42}))


if __name__ == "__main__":
    main()

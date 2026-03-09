import requests
import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

# Payloads for testing
PAYLOADS = [
    "'", "\"", "'--", "\"--",
    "' OR '1'='1",
    "\" OR \"1\"=\"1",
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    "`", "${7*7}", "{{7*7}}"
]

# Read requests exported from Burp
def read_requests(file):
    with open(file, "r") as f:
        data = f.read()

    requests_raw = data.split("\n\n\n")
    return requests_raw


def parse_request(raw):
    lines = raw.splitlines()
    if len(lines) < 1:
        return None

    first = lines[0].split()
    if len(first) < 2:
        return None

    method = first[0]
    path = first[1]

    headers = {}
    body = ""

    body_index = None

    for i, line in enumerate(lines[1:], 1):
        if line == "":
            body_index = i + 1
            break
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip()] = v.strip()

    if body_index:
        body = "\n".join(lines[body_index:])

    host = headers.get("Host", "")
    url = "http://" + host + path

    return method, url, headers, body


def inject_get(url):
    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    mutated_urls = []

    for key in params:
        for payload in PAYLOADS:
            new_params = params.copy()
            new_params[key] = payload

            query = urlencode(new_params, doseq=True)

            new_url = urlunparse((
                parsed.scheme,
                parsed.netloc,
                parsed.path,
                parsed.params,
                query,
                parsed.fragment
            ))

            mutated_urls.append(new_url)

    return mutated_urls


def inject_post(body):
    params = {}

    for part in body.split("&"):
        if "=" in part:
            k, v = part.split("=", 1)
            params[k] = v

    mutated = []

    for key in params:
        for payload in PAYLOADS:
            new = params.copy()
            new[key] = payload
            mutated.append(urlencode(new))

    return mutated


def test_request(method, url, headers, body):
    try:
        if method == "GET":
            r = requests.get(url, headers=headers, timeout=10)

        elif method == "POST":
            r = requests.post(url, headers=headers, data=body, timeout=10)

        else:
            return None

        if 500 <= r.status_code <= 599:
            return r.status_code

    except Exception:
        pass

    return None


def main():
    reqs = read_requests("requests.txt")

    for raw in reqs:

        parsed = parse_request(raw)

        if not parsed:
            continue

        method, url, headers, body = parsed

        print(f"\nTesting {url}")

        if method == "GET":
            mutated_urls = inject_get(url)

            for u in mutated_urls:
                code = test_request("GET", u, headers, None)

                if code:
                    print(f"[500 ERROR] {u}")

        elif method == "POST":

            mutated_bodies = inject_post(body)

            for b in mutated_bodies:
                code = test_request("POST", url, headers, b)

                if code:
                    print(f"[500 ERROR] POST {url} | Payload Body: {b}")


if __name__ == "__main__":
    main()

"""Shared configuration for post-install integration checks."""

import base64
import csv
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import psycopg
import pytest


def pytest_addoption(parser):
    ## PostgreSQL options
    parser.addoption("--db_name", help="Name of database to create or overwrite")
    parser.addoption("--db_user", help="Name of database admin user")
    parser.addoption("--db_host", help="Name or IP address of host running the database")
    parser.addoption("--db_port", help="Port of host running the database")
    parser.addoption("--db_password", help="Password of database admin user")

    ## Users file option
    parser.addoption("--dashboard_users_file", help="Dashboard users CSV path")

    ## Grafana options
    parser.addoption("--admin_password", help='Grafana admin password')
    parser.addoption("--admin_login", help="Grafana admin login")
    parser.addoption("--url", help="Grafana URL")
    parser.addoption("--name", help="Grafana PostgreSQL data-source name")
    parser.addoption("--dashboard_folder_name", help="Grafana dashboard folder name")
    parser.addoption("--input_dir", help="Dashboard JSON directory")


@pytest.fixture(scope="session")
def installation_config(request):
    option_names = (
        "db_name",
        "db_user",
        "db_host",
        "db_port",
        "db_password",
        "dashboard_users_file",
        "admin_password",
        "admin_login",
        "url",
        "name",
        "dashboard_folder_name",
        "input_dir",
    )
    config = {name: request.config.getoption(name) for name in option_names}
    missing_config = [key for key, value in config.items() if not value]
    if missing_config:
        pytest.fail(f"Installation config is missing values: {', '.join(missing_config)}")

    for key in ("dashboard_users_file", "input_dir"):
        config[key] = Path(config[key])

    return config

@pytest.fixture(scope="session")
def database_connection(installation_config):
    if not installation_config["db_password"]:
        pytest.fail("No db_password found for PostgreSQL integration checks")

    try:
        connection = psycopg.connect(
            dbname=installation_config["db_name"],
            user=installation_config["db_user"],
            password=installation_config["db_password"],
            host=installation_config["db_host"],
            port=installation_config["db_port"],
        )
    except psycopg.Error as exc:
        pytest.fail(f"Could not connect to the configured PostgreSQL database: {exc}")

    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture(scope="session")
def grafana_api(installation_config):
    if not installation_config["admin_password"]:
        pytest.fail("admin_password not found for Grafana integration checks")

    configured_url = installation_config["url"].strip()
    if "://" not in configured_url:
        configured_url = f"http://{configured_url}"
    parsed_url = urlsplit(configured_url)
    if parsed_url.username or parsed_url.password:
        pytest.fail("Do not include credentials in the configured Grafana URL")

    base_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path.rstrip('/')}"
    credentials = (
        f"{installation_config['admin_login']}:"
        f"{installation_config['admin_password']}"
    ).encode()
    authorization = "Basic " + base64.b64encode(credentials).decode("ascii")

    def get(endpoint, query=None):
        from urllib.parse import urlencode

        url = f"{base_url}{endpoint}"
        if query:
            url = f"{url}?{urlencode(query)}"
        request = Request(
            url,
            headers={"Authorization": authorization, "Accept": "application/json"},
        )
        try:
            with urlopen(request, timeout=10) as response:
                return json.load(response)
        except HTTPError as exc:
            pytest.fail(f"Grafana GET {endpoint} returned HTTP {exc.code}")
        except (URLError, TimeoutError) as exc:
            pytest.fail(f"Could not reach Grafana at the configured URL: {exc}")

    return get


@pytest.fixture(scope="session")
def configured_users(installation_config):
    with installation_config["dashboard_users_file"].open(
        newline="", encoding="utf-8-sig"
    ) as user_file:
        reader = csv.DictReader(user_file)
        required_fields = {"User", "Email", "Group"}
        if reader.fieldnames is None or not required_fields.issubset(reader.fieldnames):
            pytest.fail(
                f"User file must contain columns: {', '.join(sorted(required_fields))}"
            )
        return list(reader)


@pytest.fixture(scope="session")
def grafana_folder(grafana_api, installation_config):
    folders = grafana_api("/api/folders")
    expected_name = installation_config["dashboard_folder_name"]
    matches = [folder for folder in folders if folder.get("title") == expected_name]
    assert len(matches) == 1, f"Expected one Grafana folder named {expected_name!r}"
    return matches[0]

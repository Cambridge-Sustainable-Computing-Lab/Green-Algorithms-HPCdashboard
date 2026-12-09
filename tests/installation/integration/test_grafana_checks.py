import json
from urllib.parse import quote

import pytest

pytestmark = pytest.mark.integration


def test_grafana_health(grafana_api):
    """
    :param grafana_api: Fixture that provides access to the Grafana API
    
    Scenario: Check if Grafana is active and reachable.
    """
    health = grafana_api("/api/health")
    assert health.get("database") == "ok"


def test_grafana_datasource_health(grafana_api, installation_config):
    """
    :param grafana_api: Fixture that provides access to the Grafana API
    :param installation_config: Fixture that provides access to the installation configuration i.e. config file

    Scenario: Check if the PostgreSQL data source is correctly configured in Grafana and is active and reachable.
    """
    datasource_name = installation_config["name"]
    datasource = grafana_api(
        f"/api/datasources/name/{quote(datasource_name, safe='')}"
    )

    assert datasource["type"] == "grafana-postgresql-datasource"
    assert datasource["user"] == installation_config["db_user"]
    assert datasource["jsonData"]["database"] == installation_config["db_name"]

    health = grafana_api(
        f"/api/datasources/uid/{quote(datasource['uid'], safe='')}/health"
    )
    assert health.get("status") == "OK", health.get("message", "Data source is unhealthy")


def test_correct_dashboards_are_installed(grafana_api, grafana_folder, installation_config):
    """
    :param grafana_api: Fixture that provides access to the Grafana API
    :param grafana_folder: Fixture that provides access to the Grafana folder where dashboards are installed
    :param installation_config: Fixture that provides access to the installation configuration i.e. config file

    Scenario: Check if the expected dashboard is installed in the correct Grafana folder.
    """
    dashboard_files = sorted(installation_config["input_dir"].glob("*.json"))
    assert dashboard_files, "No dashboard JSON files found in the configured input_dir"

    expected_titles = set()
    for dashboard_file in dashboard_files:
        with dashboard_file.open(encoding="utf-8") as file:
            expected_titles.add(json.load(file)["title"])

    installed_dashboards = grafana_api(
        "/api/search",
        query={"folderUIDs": grafana_folder["uid"], "type": "dash-db"},
    )
    installed_titles = {dashboard["title"] for dashboard in installed_dashboards}
    assert expected_titles <= installed_titles, (
        f"Dashboards missing from Grafana folder: "
        f"{sorted(expected_titles - installed_titles)}"
    )


def test_user_configuration(grafana_api, configured_users):
    """
    :param grafana_api: Fixture that provides access to the Grafana API
    :param configured_users: Fixture that provides access to the configured users from the dashboard_users_file config

    Scenario: Check if the users from dashboard_users_file are correctly configured in Grafana and have the expected team memberships.
    """
    for user in configured_users:
        matching_users = grafana_api(
            "/api/users/lookup", query={"loginOrEmail": user["User"]}
        )
        assert matching_users.get("login") == user["User"], (
            f"Grafana user {user['User']!r} was not found"
        )

        user_teams = grafana_api(f"/api/users/{matching_users['id']}/teams")
        installed_team_names = {team["name"] for team in user_teams}
        expected_team_names = {
            team.strip() for team in user["Group"].split(",") if team.strip()
        }
        assert expected_team_names <= installed_team_names, (
            f"Grafana user {user['User']!r} is missing team membership(s): "
            f"{sorted(expected_team_names - installed_team_names)}"
        )
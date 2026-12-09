import csv

import pytest

from ga_dashboard.database import table_col_definitions

pytestmark = pytest.mark.integration

EXPECTED_TABLE_COLUMNS = {
    "ga_data_aggregate": table_col_definitions.GA_DATA_AGGREGATE_COLUMNS,
    "ga_user": table_col_definitions.GA_USER_COLUMNS,
    "carbon_intensity_data": table_col_definitions.CARBON_INTENSITY_DATA_COLUMNS
}

def test_postgres_connection(database_connection):
    """
    :param database_connection: Fixture that provides a connection to the PostgreSQL database
    
    Scenario: Check if the PostgreSQL database is reachable and the connection is valid.
    """
    with database_connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        assert cursor.fetchone()[0]


def test_table_columns(database_connection):
    """
    :param database_connection: Fixture that provides a connection to the PostgreSQL database

    Scenario: Check if the tables in the database have the expected columns.
    """
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = ANY(%s)
            """,
            (list(EXPECTED_TABLE_COLUMNS),),
        )
        actual_columns = {}
        for table_name, column_name in cursor.fetchall():
            actual_columns.setdefault(table_name, set()).add(column_name)

    for table_name, expected_columns in EXPECTED_TABLE_COLUMNS.items():
        assert table_name in actual_columns, f"Missing table: {table_name}"
        assert actual_columns[table_name] == set(expected_columns), (
            f"Unexpected columns in {table_name}: "
            f"expected {sorted(expected_columns)}, got {sorted(actual_columns[table_name])}"
        )

def test_users_match_user_file(database_connection, installation_config):
    #TODO: Remove explicit mention of Group and Department cols - these levels might be named differently in different institutions.
    """
    :param database_connection: Fixture that provides a connection to the PostgreSQL database
    :param installation_config: Fixture that provides access to the installation configuration i.e. config file

    Scenario: Check if the the users are correctly stored in the database and match the users defined in the dashboard_users_file.
    """
    with installation_config["dashboard_users_file"].open(newline="", encoding="utf-8-sig") as user_file:
        reader = csv.DictReader(user_file)
        required_fields = {"User", "UID", "Name", "Group", "Department"}
        assert reader.fieldnames is not None
        assert required_fields.issubset(reader.fieldnames), (
            f"User file is missing required columns: "
            f"{sorted(required_fields - set(reader.fieldnames))}"
        )
        expected_users = {
            row["User"]: (row["UID"], row["Name"], row["Group"], row["Department"])
            for row in reader
        }

    with database_connection.cursor() as cursor:
        cursor.execute("SELECT user_name, uid, name, group_name, department FROM ga_user")
        actual_users = {row[0]: tuple(row[1:]) for row in cursor.fetchall()}

    assert actual_users == expected_users

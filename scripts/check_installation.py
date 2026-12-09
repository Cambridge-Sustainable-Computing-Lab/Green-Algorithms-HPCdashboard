"""Run the read-only post-installation integration checks."""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    default_dashboard_users_file = 'configuration/examples/user_list__demo.csv'
    repository_root = Path(__file__).resolve().parent.parent

    argparser = argparse.ArgumentParser(
        description="Check the PostgreSQL and Grafana installation."
    )
    ## PostgreSQL options
    argparser.add_argument("--db_name",help='Name of database to create or overwrite', required=False, metavar='DB_NAME', default="ga_db", dest='db_name')
    argparser.add_argument("--db_host", help='Name or IP address of host running the database', required=False, metavar='HOST', default='localhost', dest='db_host')
    argparser.add_argument("--db_port", help='Port of host running the database', required=False, metavar='PORT', default='5432', dest='db_port')
    argparser.add_argument("--db_user", help='Name of database admin user', required=False, metavar='DB_USER', default='postgres', dest='db_user')
    argparser.add_argument("--db_password", help='Password of database admin user', required=True, metavar='DB_PASS', dest='db_password')

    ## Users file option
    argparser.add_argument("--dashboard_users_file", "-i", help='User list in CSV format', required=False, default=default_dashboard_users_file, metavar='INPUT_FILE', dest='dashboard_users_file')

    ## Grafana options
    argparser.add_argument("--name", "-n", help='Data source name', required=False, metavar='DS_NAME', default='grafana-postgresql-ga_db', dest='name')
    argparser.add_argument("--admin_login", "-l", help='Grafana admin name', required=False, metavar='ADMIN_NAME', default='admin', dest='admin_login')
    argparser.add_argument("--admin_password", "-a", help='Grafana admin password', required=True, metavar='ADMIN_PASS', dest='admin_password')
    argparser.add_argument("--dashboard_folder_name", "-f", help='Name of the dashboard folder on Grafana', required=False, dest='dashboard_folder_name', default='Green Algorithms')
    argparser.add_argument("--input_dir", "-r", help='Dashboard JSON files directory, on disk', required=False, default = 'ga_dashboard/dashboards', metavar='INPUT_DIR', dest='input_dir')
    argparser.add_argument("--url", help='Grafana URL', required=False, metavar='URL', default='localhost:3000')
        
    args = argparser.parse_args()

    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/installation/integration",
            "-m",
            "integration",
            *[
                argument
                for name, value in vars(args).items()
                for argument in (f"--{name}", value)
            ],
        ],
        cwd=repository_root,
        env=os.environ.copy(),
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())

# ------------------------------------------------------------------
# This script uses ga_core.SacctClient to query SLURM directly using sacct.
# It also stores the received SLURM logs data in a binary data file to be used for upstream tasks.
#
# This script can be used when the backend of the dashboard cannot be run on 
# the same system that allows SLURM logs to be pulled from.
# In such a case, this script must be used to store the logs in a shared location (somewhere the backend can access it)
# using 'input_log_file_path=<path_to_binary_data_file>' in config.yaml, these can be processed by the backend.
# ------------------------------------------------------------------

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import logging
import os
import re
import sys

from ga_core import SacctClient

from ga_dashboard.backend.helpers.utils import parse_day

logger = logging.getLogger(__name__)


def parse_batch_size(value: str) -> tuple[int, str]:
    """
    :param value: str value for batch-size. Examples of accepted values: 24, 2d, 14D, 20h, 6H
    """
    match = re.fullmatch(r"(\d+)([dh]?)", value, re.IGNORECASE)
    if match is None or int(match.group(1)) <= 0:
        raise argparse.ArgumentTypeError(
            "Batch size must be a positive integer optionally followed by 'd' (days) or 'h' (hours)."
        )
    amount = int(match.group(1))
    unit = "hours" if match.group(2).lower() == "h" else "days"
    return amount, unit

def parse_directory_path(value: str) -> str:
    if not os.path.isdir(value):
        raise argparse.ArgumentTypeError(f"Path '{value}' is not a valid directory.")
    return os.path.abspath(value)


def generate_batches_by_size(start: datetime.date, end: datetime.date, batch_size: tuple[int, str]) -> list[tuple[str, str]]:
    amount, unit = batch_size
    duration = datetime.timedelta(**{unit: amount})
    current_start = datetime.datetime.combine(start, datetime.time.min)
    range_end = datetime.datetime.combine(end, datetime.time(23, 59, 59))
    batches = []

    while current_start <= range_end:
        current_end = min(current_start + duration - datetime.timedelta(seconds=1), range_end)
        batches.append((current_start.isoformat(), current_end.isoformat()))
        current_start = current_end + datetime.timedelta(seconds=1)

    return batches


def write_metadata(metadata_path: str, metadata: dict[str, str | int]) -> None:
    """Atomically write metadata for one CSV; row counts exclude the CSV header."""
    with open(metadata_path, "w", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, indent=2)
        metadata_file.write("\n")

def batch_filename(start_date: datetime.date | str, end_date: datetime.date | str) -> str:
    start = datetime.date.fromisoformat(str(start_date)[:10]).strftime("%Y%m%d")
    end = datetime.date.fromisoformat(str(end_date)[:10]).strftime("%Y%m%d")
    return f"sacct_{start}_{end}.csv"


def create_arguments():
    """
    Command line arguments for the script.
    :return: argparse object
    """
    parser = argparse.ArgumentParser(description='Run sacct command and save its output to a file.')

    default_day = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()

    # Timeframe (1 day by default)
    parser.add_argument('-S', '--startDay', type=parse_day,
                         help='The first day to take into account, as YYYY-MM-DD (default: yesterday).',
                         default=default_day)
    parser.add_argument('-E', '--endDay', type=parse_day,
                         help='The last day to take into account, as YYYY-MM-DD (default: yesterday).',
                         default=default_day)
    # Output directory
    parser.add_argument('-o', '--outDir', type=parse_directory_path, default='', required=True,
                         help='The name of the directory to be used for storing the output of sacct.')

    # (Optional) Batch size
    parser.add_argument('-b', '--batch-size', '--batch_size', type=parse_batch_size, required=False,
                        default=None,
                        # TODO: change 'help' to include batch-size in either days or hours. e.g. 15d, 6h when support for hours is added
                        help="Batch size in number of calendar days. By default, batching is disabled.")

    # (Optional) run sacct for all users - usually permitted with admin access
    parser.add_argument("-a", "--allUsers", help='Run sacct for all users (probably requires admin rights).',
                         required=False, dest='for_all_users', action='store_true')

    # (Optional) run as debug
    parser.add_argument("-d", "--debug", help='Debug mode', required=False, dest='debug', action='store_true')

    args = parser.parse_args()
    if args.startDay > args.endDay:
        parser.error('--startDay must be on or before --endDay.')
    return args


def capture_sacct_output(args):
    """
    Pull logs in date batches and save each batch with its own CSV and JSON metadata file.
    JSON metadata is created to establish a contract between this script and the backend.

    One csv file is created for each batch and a corresponding JSON metadata file is created for each CSV file. 
    These are stored in the specified output directory.
    """
    batching_enabled = args.batch_size is not None
    output_dir = args.outDir
    all_users = args.for_all_users  

    if batching_enabled:
        amount, unit = args.batch_size
        # TODO: add support for batch-size in hours
        if unit == "hours":
            logger.error("Invalid Batch size: batch-size in hours is not supported currently, please specify batch-size in days")
            sys.exit(1)
        
        batches = generate_batches_by_size(args.startDay, args.endDay, args.batch_size)
        logger.info(f"Batching is enabled: {len(batches)} batch(es) of up to {amount} {unit}")
    else:
        batches = [(args.startDay, args.endDay)] # Single batch for entire range

    logger.info(f"Pulling sacct logs for {args.startDay} to {args.endDay} (all users: {all_users})...")

    header = None

    try:
        for batch_number, (start_date, end_date) in enumerate(batches, start=1):
            if batching_enabled:
                logger.info(f"Batch {batch_number}/{len(batches)}: {start_date} to {end_date}")
                data = SacctClient.pull_logs_by_time(
                    startDay=start_date,
                    endDay=end_date,
                    all_users=all_users,
                )

            logger.debug(f"Output captured: {len(data)} bytes")
            if data:
                # Check that the header is consistent across batches
                current_header = data.partition(b"\n")[0].rstrip(b"\r")
                if header is None:
                    header = current_header
                elif current_header != header:
                    logger.error(f"Inconsistent sacct output header for {start_date} to {end_date}: expected {header!r}, got {current_header!r}")
                    sys.exit(1)

            filename = os.path.join(output_dir, batch_filename(start_date, end_date))
            part_filename = f"{filename}.part"
            with open(part_filename, "wb") as output_file:
                output_file.write(data)

            checksum = hashlib.sha256(data).hexdigest()
            row_count = max(len(data.splitlines()) - 1, 0) if data else 0
            os.replace(part_filename, filename)

            metadata_path = f"{os.path.splitext(filename)[0]}.meta"
            write_metadata(
                metadata_path,
                {
                    "filename": os.path.basename(filename),
                    "sha256": checksum,
                    "row_count": row_count,
                },
            )

    except OSError as e:
        logger.error(f"Failed to write batch output or metadata in '{output_dir}': {e}")
        sys.exit(1)

    logger.info(f"Done. Logs and metadata saved to {output_dir}")


def main():
    args = create_arguments()

    logging_level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(format='%(levelname)s: %(message)s', level=logging_level)

    capture_sacct_output(args)


if __name__ == "__main__":
    main()
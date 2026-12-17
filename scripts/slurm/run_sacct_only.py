# ------------------------------------------------------------------
# This script uses ga_core.SacctClient to query SLURM directly using sacct.
# It also stores the received SLURM logs data in a binary data file to be used for upstream tasks.
#
# This script is intended to be used when the backend of the dashboard cannot be run on the same system
# that allows SLURM logs to be pulled from.
# In such a case, this script must be used to store the logs in a shared location (somewhere the backend can access it)
# using 'input_log_file_path=<path_to_binary_data_file>' in config.yaml, these can be processed by the backend.
# ------------------------------------------------------------------

import argparse
import datetime
import logging
import os
import sys

from ga_core import SacctClient

from ga_dashboard.backend.helpers.utils import (
    generate_batches_by_dates,
    parse_day,
    positive_int,
)

logger = logging.getLogger(__name__)

def create_arguments():
    """
    Command line arguments for the script.
    :return: argparse object
    """
    parser = argparse.ArgumentParser(description='Run sacct command and save its output to a file.')

    default_endDay = datetime.date.today().isoformat()

    # Timeframe
    parser.add_argument('-S', '--startDay', type=parse_day, required=True,
                         help='The first day to take into account, as YYYY-MM-DD.')
    parser.add_argument('-E', '--endDay', type=parse_day,
                         help='The last day to take into account, as YYYY-MM-DD (default: today).',
                         default=default_endDay)
    # Output file
    parser.add_argument('-o', '--outFile', type=str, default='', required=True,
                         help='The name of the file to be written, for storing the output of sacct.')

    # (Optional) Batch size
    parser.add_argument('-b', '--batch-size', '--batch_size', type=positive_int, required=False,
                        default=0, # implies no batching used
                        help='Number of calendar days per sacct request. By default, batching is disabled.')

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
    Pull logs in date batches and store their combined output in one binary data file.
    :param args: command line arguments containing startDay, endDay etc.
    """
    batching_enabled = args.batch_size > 0
    filename = os.path.abspath(args.outFile)
    all_users = args.for_all_users  
    logger.info(f"Pulling sacct logs for {args.startDay} to {args.endDay} (all users: {all_users})...")

    if batching_enabled > 0:
        batches = generate_batches_by_dates(args.startDay, args.endDay, args.batch_size)
        logger.info(f"Batching is enabled: {len(batches)} batch(es) of up to {args.batch_size} day(s)")
    else:
        batches = [(args.startDay, args.endDay)]
        
    try:
        with open(filename, 'wb') as output_file:
            header = None
            has_output = False
            output_ends_with_newline = True

            for batch_number, (start_time, end_time) in enumerate(batches, start=1):
                if batching_enabled:
                    logger.info(f"Batch {batch_number}/{len(batches)}: {start_time} to {end_time}")
                try:
                    data = SacctClient.pull_logs_by_time(
                        startDay=start_time,
                        endDay=end_time,
                        all_users=all_users,
                    )
                except RuntimeError as e:
                    logger.error(f"Failed to pull sacct logs for {start_time} to {end_time}: {e}")
                    sys.exit(1)

                logger.debug(f"Output captured: {len(data)} bytes")
                if not data:
                    continue

                first_line, separator, remaining_lines = data.partition(b'\n')
                current_header = first_line.rstrip(b'\r')
                if header is None: # Pick the header from the first batch that has output
                    header = current_header
                    batch_data = data
                elif current_header != header:
                    logger.error(f"Inconsistent sacct output header for {start_time} to {end_time}: expected {header!r}, got {current_header!r}")
                    sys.exit(1)
                else:
                    batch_data = remaining_lines if separator else b''

                if batch_data:
                    if has_output and not output_ends_with_newline:
                        output_file.write(b'\n')
                    output_file.write(batch_data)
                    has_output = True
                    output_ends_with_newline = batch_data.endswith((b'\n', b'\r'))
                    output_file.flush()
    except OSError as e:
        logger.error(f"Failed to write output file '{filename}': {e}")
        sys.exit(1)

    logger.info(f"Done. Logs saved to {filename}")


def main():
    args = create_arguments()

    logging_level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(format='%(levelname)s: %(message)s', level=logging_level)

    capture_sacct_output(args)


if __name__ == "__main__":
    main()
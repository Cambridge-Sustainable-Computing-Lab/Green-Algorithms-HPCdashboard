import datetime
from argparse import Namespace

import pytest

from scripts.slurm import run_sacct_only


def test_generate_date_batches():
    """
    Scenario: To check that the batches generated are inclusive of the start and end dates and 
    that days are grouped correctly based on the batch size.
    """
    batches = run_sacct_only.generate_batches_by_dates(
        datetime.date(2024, 1, 1),
        datetime.date(2024, 1, 5),
        batch_size=2,
    )

    assert batches == [
        ("2024-01-01T00:00:00", "2024-01-02T23:59:59"),
        ("2024-01-03T00:00:00", "2024-01-04T23:59:59"),
        ("2024-01-05T00:00:00", "2024-01-05T23:59:59"),
    ]


def test_capture_sacct_output_correctness(tmp_path, monkeypatch):
    """
    Scenario: To check that the output from multiple batches are merged correctly into a single output file
    i.e. header is written only once and data from all batches is appended correctly.

    'tmp_path' is a pytest fixture providing a temporary directory for file output
    """
    output_file = tmp_path / "sacct.txt"
    calls = []
    responses = iter([
        b"JobID|User\n1|peter\n",
        b"JobID|User\n2|parker\n",
    ])

    # Mock sacct call
    def pull_logs_by_time(**kwargs): 
        calls.append(kwargs)
        return next(responses)
    monkeypatch.setattr(run_sacct_only.SacctClient, "pull_logs_by_time", pull_logs_by_time)

    args = Namespace(
        startDay=datetime.date(2024, 1, 1),
        endDay=datetime.date(2024, 1, 3),
        batch_size=2,
        outFile=str(output_file),
        for_all_users=False,
    )

    run_sacct_only.capture_sacct_output(args)

    assert calls == [
        {
            "startDay": "2024-01-01T00:00:00",
            "endDay": "2024-01-02T23:59:59",
            "all_users": False,
        },
        {
            "startDay": "2024-01-03T00:00:00",
            "endDay": "2024-01-03T23:59:59",
            "all_users": False,
        },
    ]
    assert output_file.read_bytes() == b"JobID|User\n1|peter\n2|parker\n"

def test_header_mismatch_stops_batch_processing(tmp_path, monkeypatch):
    """
    Scenario: To check that if the header of the sacct outputs of different batches do not match, an error is raised.

    'tmp_path' is a pytest fixture providing a temporary directory for file output
    """
    output_file = tmp_path / "sacct.txt"

    # Mock sacct call to return different headers for different batches
    responses = iter([
        b"JobID|User\n1|peter\n",
        b"JobID|Account\n2|acc1\n",
    ])
    monkeypatch.setattr(run_sacct_only.SacctClient, "pull_logs_by_time", lambda **kwargs: next(responses))

    args = Namespace(
        startDay=datetime.date(2024, 1, 1),
        endDay=datetime.date(2024, 1, 2),
        batch_size=1,
        outFile=str(output_file),
        for_all_users=False,
    )

    with pytest.raises(SystemExit) as error:
        run_sacct_only.capture_sacct_output(args)

    assert error.value.code == 1
    assert output_file.read_bytes() == b"JobID|User\n1|peter\n"

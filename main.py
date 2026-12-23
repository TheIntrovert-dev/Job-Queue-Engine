"""Command-line interface for Job Queue Engine."""

import argparse
import json
import sys

from src.engine import JobQueueEngine
from src.handlers import HANDLERS


def print_job(job):
    print(f"ID:          {job.id}")
    print(f"Type:        {job.job_type}")
    print(f"Status:      {job.status.upper()}")
    print(f"Priority:    {job.priority}")
    print(f"Attempts:    {job.attempts}/{job.max_attempts}")
    print(f"Payload:     {json.dumps(job.payload, ensure_ascii=False)}")
    if job.result is not None:
        print(f"Result:      {json.dumps(job.result, ensure_ascii=False)}")
    if job.error:
        print(f"Last error:  {job.error}")
    print(f"Created:     {job.created_at}")


def build_parser():
    parser = argparse.ArgumentParser(
        description="Persistent Python background job queue."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    submit = commands.add_parser("submit", help="Submit a new job.")
    submit.add_argument("--type", required=True, choices=sorted(HANDLERS))
    submit.add_argument("--payload", required=True)
    submit.add_argument("--priority", type=int, default=0)
    submit.add_argument("--max-attempts", type=int, default=3)
    submit.add_argument("--delay", type=float, default=0)

    worker = commands.add_parser("worker", help="Start background workers.")
    worker.add_argument("--workers", type=int, default=1)

    listing = commands.add_parser("list", help="List jobs.")
    listing.add_argument(
        "--status", choices=["queued", "running", "completed", "failed"]
    )
    listing.add_argument("--limit", type=int, default=100)

    show = commands.add_parser("show", help="Show one job.")
    show.add_argument("job_id")

    retry = commands.add_parser("retry", help="Manually retry a failed job.")
    retry.add_argument("job_id")

    commands.add_parser("stats", help="Show queue statistics.")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    engine = JobQueueEngine()

    try:
        if args.command == "submit":
            try:
                payload = json.loads(args.payload)
            except json.JSONDecodeError:
                payload = args.payload

            job = engine.submit(
                args.type, payload, args.priority,
                args.max_attempts, args.delay
            )
            print("Job submitted successfully.")
            print_job(job)

        elif args.command == "worker":
            engine.run_workers(args.workers)

        elif args.command == "list":
            jobs = engine.database.list_jobs(args.status, args.limit)
            if not jobs:
                print("No jobs found.")
            for job in jobs:
                print(
                    f"{job.id} | {job.status.upper():10} | "
                    f"{job.job_type:12} | priority={job.priority} | "
                    f"{job.attempts}/{job.max_attempts}"
                )

        elif args.command == "show":
            job = engine.database.get(args.job_id)
            if job is None:
                print("Job not found.")
                return 1
            print_job(job)

        elif args.command == "retry":
            if engine.database.retry_failed(args.job_id):
                print(f"{args.job_id} queued for retry.")
            else:
                print("Retry not performed. Check that the job exists and is FAILED.")
                return 1

        elif args.command == "stats":
            stats = engine.database.stats()
            print("QUEUE STATISTICS")
            for key, value in stats.items():
                print(f"{key.capitalize():12}: {value}")

    except (ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

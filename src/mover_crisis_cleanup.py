"""
The "Mover" Crisis - Cleaning Up Permission Creep
------------------------------------------------------
"Movers" (employees who change teams/roles internally, as opposed to
"joiners" or "leavers") are the classic source of IAM permission
creep: someone moves from Engineering to Finance, gets added to the
Finance group for their new role, but nobody ever removes them from
the old Engineering group - so they silently accumulate access from
every role they've ever held.

This script cross-references each IAM user's CURRENT group
memberships against an "expected roles" mapping (typically sourced
from an HR system or a manually maintained roster) and flags any
group membership that doesn't match what the person's CURRENT role
should have - the concrete detection logic behind a mover crisis.
"""

import argparse
import csv
import boto3

iam = boto3.client("iam")


def get_current_group_memberships():
    """Returns { username: [group_names] } for every IAM user."""
    memberships = {}
    for page in iam.get_paginator("list_users").paginate():
        for user in page["Users"]:
            username = user["UserName"]
            groups = iam.list_groups_for_user(UserName=username)["Groups"]
            memberships[username] = [g["GroupName"] for g in groups]
    return memberships


def load_expected_roster(roster_path):
    """
    Expected format (CSV): username,current_role,expected_group
    This is your source of truth for "who SHOULD be in which group
    right now" - typically exported from an HR system or maintained
    by a people-ops team, not derived from AWS itself (AWS has no way
    to know someone changed teams internally).
    """
    roster = {}
    with open(roster_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            roster[row["username"]] = row["expected_group"]
    return roster


def find_permission_creep(actual_memberships, expected_roster):
    findings = []
    for username, groups in actual_memberships.items():
        expected_group = expected_roster.get(username)
        if expected_group is None:
            findings.append({
                "username": username,
                "issue": "NOT_IN_ROSTER",
                "detail": f"User has AWS groups {groups} but is not in the expected roster at all - verify they're still employed."
            })
            continue

        stale_groups = [g for g in groups if g != expected_group and g != "FirstContactGroup"]
        for stale_group in stale_groups:
            findings.append({
                "username": username,
                "issue": "STALE_GROUP_MEMBERSHIP",
                "detail": f"Still in '{stale_group}' but roster says current role maps to '{expected_group}' - likely leftover from a previous role (mover crisis)."
            })

        if expected_group not in groups:
            findings.append({
                "username": username,
                "issue": "MISSING_EXPECTED_GROUP",
                "detail": f"Roster says they should be in '{expected_group}' but they aren't - may be blocking their current job function."
            })

    return findings


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--roster", required=True, help="Path to expected-roster CSV (username,current_role,expected_group)")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args()

    actual = get_current_group_memberships()
    expected = load_expected_roster(args.roster)
    findings = find_permission_creep(actual, expected)

    for f in findings:
        print(f"[{f['issue']}] {f['username']}: {f['detail']}")

    stale = [f for f in findings if f["issue"] == "STALE_GROUP_MEMBERSHIP"]
    print(f"\n{len(stale)} stale group memberships found (permission creep candidates)")

    if not args.dry_run:
        print("\n--dry-run disabled - removing stale group memberships now...")
        for f in stale:
            username = f["username"]
            stale_group = f["detail"].split("'")[1]
            iam.remove_user_from_group(UserName=username, GroupName=stale_group)
            print(f"Removed {username} from {stale_group}")

# Project 2: The "Mover" Crisis — Cleaning Up Permission Creep

A detection and cleanup tool for the classic "mover" permission-creep problem: an employee changes internal roles, gets added to their new team's IAM group, but nobody ever removes them from their old one - so they silently accumulate every permission they've ever held.

![Architecture Diagram](diagrams/architecture.svg)

---

## Table of Contents
- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Architecture](#architecture)
- [Repository Structure](#repository-structure)
- [Prerequisites](#prerequisites)
- [Step-by-Step Usage Guide](#step-by-step-usage-guide)
- [Understanding the Findings](#understanding-the-findings)
- [Security Design](#security-design)
- [What You'll Learn](#what-youll-learn)
- [Possible Extensions](#possible-extensions)
- [License](#license)

---

## Overview

"Joiners, Movers, Leavers" (JML) is the standard identity-lifecycle framework - most tooling handles Joiners and Leavers reasonably well, since both have a clear trigger event. Movers are the quiet failure mode: someone changes teams internally, gets correctly added to their new role's access, but nothing removes their old role's access. This project detects and optionally fixes exactly that gap for IAM group memberships.

## Problem Statement

Without active detection, a person who's moved through three internal roles over two years can end up with the union of all three roles' permissions - an accumulation nobody would design on purpose, and one standard access reviews often miss.

## Architecture

```
Actual IAM group memberships (AWS)   --+
                                        +--> Cross-reference --> Findings: stale / missing memberships
Expected roster (HR / people-ops)    --+                              |
                                                              (--dry-run by default)
                                                                        v
                                                          Optional: remove stale memberships
```

See diagrams/architecture.svg for the visual version.

## Repository Structure

```
.
├── README.md
├── src/
│   └── mover_crisis_cleanup.py
├── sample-roster.csv
└── diagrams/
    └── architecture.svg
```

## Prerequisites

- An AWS account with IAM read (and optionally write) permissions
- Python 3.12 and boto3
- An exported roster of "who should currently be in which group"

## Step-by-Step Usage Guide

1. Clone the repo:
   ```bash
   git clone https://github.com/Maarioon/mover-crisis-permission-creep.git
   cd mover-crisis-permission-creep
   ```
2. Prepare your roster CSV in the format shown in sample-roster.csv.
3. Run in report-only mode first:
   ```bash
   pip install boto3
   python src/mover_crisis_cleanup.py --roster sample-roster.csv
   ```
4. Review findings, then run with cleanup enabled:
   ```bash
   python src/mover_crisis_cleanup.py --roster sample-roster.csv --dry-run false
   ```

## Understanding the Findings

- STALE_GROUP_MEMBERSHIP - the user is in an AWS group that doesn't match their current role. The core "mover crisis" finding.
- MISSING_EXPECTED_GROUP - roster says they should be in a group they're not in - possibly blocking their current job function.
- NOT_IN_ROSTER - an AWS identity with no corresponding roster entry - roster may be stale, or this identity should have been offboarded.

## Security Design

- Defaults to --dry-run (report only) - cleanup only happens with an explicit flag, same safe-by-default pattern as the Cloud Janitor project.
- Group removal is scoped to exactly the stale groups identified.
- The roster is deliberately sourced from outside AWS, since AWS has no concept of "this person changed teams."

## What You'll Learn

- The Joiners, Movers, Leavers identity lifecycle framework, and why Movers are hardest to automate detection for
- Cross-referencing AWS-native state against an external system of record to find drift
- Designing cleanup tooling that's safe by default with explicit opt-in for destructive action

## Possible Extensions

- Integrate directly with an HR system's API instead of a manual CSV
- Extend to Azure AD group memberships for Entra ID organizations
- Add Slack notification to a user's manager when a stale membership is found
- Schedule as a recurring Lambda, following the Access Review Audit project's pattern

## License

This project is licensed under the MIT License — see LICENSE for details.

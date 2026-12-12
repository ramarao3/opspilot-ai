"""Local-only OpsPilot AI v2 demo reset utility.

Run directly in a trusted local PowerShell terminal. Never expose as a web
route, Gemini tool, or remotely callable process. Local OS access is the trust
boundary; this is not a production administrator authentication system.
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

from admin_reset_v2 import reset_all, reset_incidents
from shared_incident_coordination_v2 import DB_PATH


def main():
    parser = argparse.ArgumentParser(description='Local-only reset of simulated OpsPilot AI v2 incidents')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--incident', choices=['INC-001', 'INC-002', 'INC-003'], help='Reset one incident')
    group.add_argument('--all', action='store_true', help='Reset all three incidents')
    parser.add_argument('--yes', action='store_true', help='Confirm reset non-interactively (local terminal only)')
    args = parser.parse_args()

    # Prevent accidentally targeting a configured external database.
    db_path = Path(DB_PATH).resolve()
    if db_path.parent != Path(__file__).resolve().parent:
        parser.error('Unexpected database location. Refusing reset.')
    target = 'all three incidents' if args.all else args.incident
    if not args.yes:
        try:
            confirmation = input(f'Type RESET to reset {target}: ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\nCancelled.')
            return 1
        if confirmation != 'RESET':
            print('Cancelled. No changes made.')
            return 1

    # Local console execution is the only trust assumption. Do not copy this
    # callback into a public API or treat a browser-supplied user as verified.
    local_actor = 'local-cli:' + getpass.getuser()
    local_admin_check = lambda actor: actor == local_actor
    if args.all:
        result = reset_all(verified_actor=local_actor, is_admin=local_admin_check, db_path=db_path)
    else:
        result = reset_incidents([args.incident], verified_actor=local_actor,
                                 is_admin=local_admin_check, db_path=db_path)
    if result['status'] != 'RESET':
        print('Reset failed:', result)
        return 1
    for item in result['results']:
        print(f"{item['incident_id']}: {item['old_status']} -> DEGRADED; "
              f"invalidated approvals: {item['invalidated_approvals']}")
    print('Done. Connected dashboards will reflect shared state on their next refresh.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

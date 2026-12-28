"""Sets a person's password for the browser panel ON THE CONTROLLER - the
first password of an installation, when nobody can sign in yet to set
one through the panel's Accounts page.

    cd runtime
    python tools/epw_web_password.py JAN            # asks for the password twice, hidden
    python tools/epw_web_password.py --list         # who exists, who has a password
    python tools/epw_web_password.py --clear JAN    # takes the password away

The person must exist in the project's user list (Studio: alarm system
users) and the project must be installed on this controller - a password
with nobody behind it could never be audited to a person. The password
is hashed (PBKDF2-SHA256) into epw_os/config/web_accounts.local.json,
which is gitignored; it is never printed and never stored in clear. Run
it as the user EPW OS runs as, so the file stays readable to it.
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

RUNTIME_ROOT = Path(__file__).resolve().parents[1]
if str(RUNTIME_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNTIME_ROOT))

os.environ.setdefault("EPW_TESTING", "1")   # no GUI, no database side effects beyond reading the project


def _accounts():
    from epw_os.core.access_manager import AccessManager
    from epw_os.core.events import EventBus
    from epw_os.core.project_manager import ProjectManager
    from epw_os.core.web_accounts import WebAccounts
    bus = EventBus()
    project = ProjectManager()
    try:
        project.load_project()
    except Exception as e:  # noqa: BLE001 - say what happened, do not crash with a trace
        print(f"Cannot read the project: {e}", file=sys.stderr)
    access = AccessManager(bus)
    access.set_users(project.get_intrusion_users())
    return WebAccounts(access)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("user", nargs="?", help="the user's id from the project (Studio: alarm system users)")
    parser.add_argument("--list", action="store_true", help="list the accounts and which have a password")
    parser.add_argument("--clear", action="store_true", help="remove the user's password instead of setting one")
    args = parser.parse_args(argv)
    accounts = _accounts()
    if args.list or not args.user:
        for account in accounts.accounts():
            flags = ", ".join(name for name, on in (("PIN", account["has_pin"]), ("token", account["has_remote_token"]),
                                                     ("password", account["has_password"])) if on) or "no credentials"
            print(f"{account['id']:<16} {account['name']:<28} {account['level']:<9} "
                  f"{'enabled' if account['enabled'] else 'DISABLED':<9} {flags}")
        if not accounts.accounts():
            print("No users in the project - add them in Studio (alarm system users) and install the project first.")
        return 0
    if args.clear:
        print("Password removed." if accounts.clear_password(args.user) else "That user had no password.")
        return 0
    first = getpass.getpass(f"New password for {args.user}: ")
    second = getpass.getpass("Repeat: ")
    if first != second:
        print("The two entries differ - nothing changed.", file=sys.stderr)
        return 1
    ok, reason = accounts.set_password(args.user, first, actor="tools/epw_web_password.py")
    if not ok:
        print(f"Refused: {reason}", file=sys.stderr)
        return 1
    print(f"Password set for {args.user}. Stored hashed in {accounts.config_path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

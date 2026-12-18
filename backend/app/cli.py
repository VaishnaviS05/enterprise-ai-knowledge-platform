import argparse
import logging
import sys

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.models.user import User


logger = logging.getLogger(__name__)


def promote_user_to_admin(db: Session, email: str) -> bool:
    user = (
        db.query(User)
        .filter(User.email == email)
        .with_for_update()
        .one_or_none()
    )
    if user is None:
        raise ValueError("No account exists with that email address.")
    if not user.is_active:
        raise ValueError("The account is inactive; activate it before promotion.")
    if user.role == "admin":
        return False

    user.role = "admin"
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Local maintenance commands for the knowledge platform."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    promote = commands.add_parser(
        "promote-admin",
        help="Promote an existing active account to administrator.",
    )
    promote.add_argument("email", help="Exact email address used to register.")
    args = parser.parse_args(argv)

    confirmation = input(
        f"Promote {args.email} to administrator? Type 'yes' to continue: "
    )
    if confirmation != "yes":
        print("Cancelled; no changes were made.")
        return 1

    try:
        with SessionLocal.begin() as db:
            changed = promote_user_to_admin(db, args.email)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    except SQLAlchemyError:
        logger.exception("Administrator promotion failed because of a database error.")
        print(
            "Could not update the database. Check backend/.env and PostgreSQL.",
            file=sys.stderr,
        )
        return 1

    if changed:
        print(f"{args.email} is now an administrator.")
    else:
        print(f"{args.email} is already an administrator; no changes were made.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())

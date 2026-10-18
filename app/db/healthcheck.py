from sqlalchemy import text

from app.db.session import engine


def main() -> None:
    with engine.connect() as connection:
        database, user = connection.execute(
            text("SELECT current_database(), current_user")
        ).one()
    print(f"Connected to {database} as {user}")


if __name__ == "__main__":
    main()

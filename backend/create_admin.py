import getpass

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.app.core.security import hash_password
from backend.app.db.session import SessionLocal
from backend.app.models.user import User


def create_admin():
    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip().lower()

    if not full_name or len(full_name) > 150:
        print("Invalid full name.")
        return

    if not email or len(email) > 255 or "@" not in email:
        print("Invalid email address.")
        return

    password = getpass.getpass("Admin password: ")
    confirm_password = getpass.getpass("Confirm password: ")

    if password != confirm_password:
        print("Passwords do not match.")
        return

    if len(password) < 12 or len(password) > 128:
        print("Password must be between 12 and 128 characters.")
        return

    db = SessionLocal()

    try:
        existing_user = (
            db.query(User)
            .filter(func.lower(User.email) == email)
            .first()
        )

        if existing_user:
            print("A user with this email already exists.")
            return

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully.")
        print("User ID:", admin.id)
        print("Email:", admin.email)
        print("Role:", admin.role)

    except IntegrityError:
        db.rollback()
        print("Could not create account. The email may already exist.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()

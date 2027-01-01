import asyncio
import sys
import json

from getpass import getpass

from config.database import init_db, close_db

from authentication.users import (
    create_user,
    VALID_ROLES,
    VALID_DEPARTMENTS
)


async def main():

    print("\n--- Create Employee Account ---\n")
    employee_id = input("Employee ID: ").strip()
    full_name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()


    print("\nAvailable departments:")

    for department in sorted(VALID_DEPARTMENTS):
        print(f"- {department}")

    department = input(
        "\nEnter department name: "
    ).strip().lower()

    if department not in VALID_DEPARTMENTS:

        print("Error: Invalid department.")
        return

    print("\nAvailable roles:")

    print("1. employee")
    print("2. manager")
    print("3. admin")

    role = input(
        "\nEnter role name: "
    ).strip().lower()

    if role not in VALID_ROLES:

        print("Error: Invalid role.")
        return


    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")
    if password != confirm_password:

        print("Error: Passwords do not match.")
        return

    if len(password) < 15:

        print("Error: Password must contain at least 15 characters.")
        return


    await init_db()

    try:

        result = await create_user(
            employee_id=employee_id,
            full_name=full_name,
            email=email,
            password=password,
            department=department,
            role=role
        )

        print("\nAccount created successfully!\n")

        print(
            json.dumps(
                result,
                indent=4
            )
        )

    except ValueError as error:

        print(f"Error: {error}")

    finally:

        await close_db()


if __name__ == "__main__":

    if sys.platform == "win32":

        asyncio.set_event_loop_policy(
            asyncio.WindowsSelectorEventLoopPolicy()
        )

    asyncio.run(main())
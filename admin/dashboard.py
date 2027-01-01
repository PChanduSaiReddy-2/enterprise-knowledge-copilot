import sys
from pathlib import Path
sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent)
)
import streamlit as st
from bluepeak_mode import claim_mode
claim_mode("maintenance")
from admin.services import (
    run_async,
    admin_login,
    require_admin,
    list_documents,
    document_history,
    admin_add_document,
    admin_update_document,
    admin_delete_document,
    change_document_access,
    list_users,
    admin_create_user,
    admin_update_user,
    VALID_DEPARTMENTS,
    VALID_ROLES,
    ACCESS_LEVELS
)


st.set_page_config(
    page_title="BluePeak Admin",
    layout="wide"
)


def execute(coroutine):

    try:

        return run_async(coroutine)

    except PermissionError as error:

        st.session_state.clear()

        st.error(str(error))

        st.stop()

    except ValueError as error:

        st.error(str(error))

        st.stop()

    except Exception:

        st.error(
            "Operation failed. Check the database "
            "and backend configuration."
        )

        st.stop()


def show_result(result):

    message = result.get(
        "message",
        "Operation completed successfully."
    )

    if result.get("document_id"):

        message += (
            f" Document ID: {result['document_id']}"
        )

    st.session_state.notice = {
        "message": message,
        "warning": result.get(
            "cleanup_pending",
            False
        )
    }

    st.rerun()


def logout():

    st.session_state.clear()

    st.rerun()


if "admin_token" not in st.session_state:

    st.title("BluePeak Admin Login")

    with st.form("admin_login", clear_on_submit=True):

        email = st.text_input("Email")

        password = st.text_input(
            "Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Login"
        )

        if submitted:

            if not email.strip() or not password:

                st.error(
                    "Email and password are required."
                )

            else:

                token = execute(
                    admin_login(
                        email,
                        password
                    )
                )

                st.session_state.admin_token = token

                st.rerun()

    st.stop()


token = st.session_state.admin_token

current_admin = execute(
    require_admin(token)
)



st.sidebar.title("Admin Dashboard")

st.sidebar.write(
    f"Logged in as: {current_admin['full_name']}"
)

page = st.sidebar.radio(
    "Select operation",
    [
        "View Documents",
        "Add Document",
        "Update Document",
        "Delete Document",
        "Change Access Level",
        "Version History",
        "View Employees",
        "Add Employee",
        "Update Employee"
    ]
)

st.sidebar.divider()

if st.sidebar.button("Logout"):
    logout()


st.title("BluePeak Administration")

st.caption("Maintenance mode is active.")


if "notice" in st.session_state:

    notice = st.session_state.pop("notice")

    if notice["warning"]:

        st.warning(
            notice["message"]
            + " Embedding cleanup is pending."
        )

    else:

        st.success(notice["message"])



def select_document(include_inactive=False):

    documents = execute(
        list_documents(token)
    )

    if not include_inactive:

        documents = [
            doc
            for doc in documents
            if doc["is_active"]
        ]

    if not documents:

        st.info("No documents available.")

        st.stop()

    document_map = {
        doc["document_id"]: doc
        for doc in documents
    }

    selected_id = st.selectbox(
        "Select document",

        options=list(document_map),

        format_func=lambda doc_id: (
            f"{doc_id} - "
            f"{document_map[doc_id]['document_name']}"
        ),

        index=None
    )

    if selected_id is None:
        st.stop()

    return document_map[selected_id]



if page == "View Documents":

    documents = execute(
        list_documents(token)
    )

    st.subheader("Documents")

    st.write(
        "Total documents:",
        len(documents)
    )

    st.write(
        "Active documents:",
        sum(doc["is_active"] for doc in documents)
    )

    st.dataframe(
        documents,
        use_container_width=True,
        hide_index=True
    )


elif page == "Add Document":

    st.subheader("Add Document")

    st.info(
        "New documents receive admin_only access "
        "until you change their access level."
    )

    with st.form(
        "add_document",
        clear_on_submit=True
    ):

        document_id = st.text_input(
            "Document ID (optional)",
            placeholder="HR-501"
        )

        document_name = st.text_input(
            "Document name"
        )

        department = st.selectbox(
            "Department",
            sorted(VALID_DEPARTMENTS),
            index=None
        )

        uploaded_file = st.file_uploader(
            "Upload Markdown document",
            type=["md"]
        )

        submitted = st.form_submit_button(
            "Add Document"
        )

        if submitted:

            if (
                not uploaded_file
                or not department
                or not document_name.strip()
            ):

                st.error(
                    "Please provide all required fields."
                )

            else:

                with st.spinner("Adding document..."):

                    result = execute(
                        admin_add_document(
                            token=token,

                            content=uploaded_file.getvalue(),

                            file_name=uploaded_file.name,

                            document_name=document_name,

                            department=department,

                            document_id=(
                                document_id.strip().upper()
                                or None
                            )
                        )
                    )

                show_result(result)



elif page == "Update Document":

    st.subheader("Update Document")

    doc = select_document()

    st.write(
        "Current version:",
        doc["active_version"]
    )

    st.write(
        "Department:",
        doc["department"]
    )

    st.write(
        "Access level:",
        doc["access_level"]
    )

    with st.form(
        f"update_{doc['document_id']}_{doc['active_version']}",
        clear_on_submit=True
    ):

        uploaded_file = st.file_uploader(
            "Upload updated Markdown document",
            type=["md"]
        )

        submitted = st.form_submit_button(
            "Update Document"
        )

        if submitted:

            if uploaded_file is None:

                st.error("Upload a document.")

            else:

                with st.spinner("Updating document..."):

                    result = execute(
                        admin_update_document(
                            token=token,

                            document_id=doc["document_id"],

                            content=uploaded_file.getvalue(),

                            file_name=uploaded_file.name
                        )
                    )

                show_result(result)


elif page == "Delete Document":

    st.subheader("Delete Document")

    doc = select_document()

    st.warning(
        "This will deactivate the document "
        "and remove its embeddings."
    )

    st.write(
        "Document:",
        doc["document_name"]
    )

    st.write(
        "Document ID:",
        doc["document_id"]
    )

    confirmation = st.text_input(
        "Enter the document ID to confirm deletion",
        key=f"confirm_{doc['document_id']}"
    )

    if st.button("Delete Document"):

        with st.spinner("Deleting document..."):

            result = execute(
                admin_delete_document(
                    token=token,

                    document_id=doc["document_id"],

                    confirmation=confirmation.strip()
                )
            )

        show_result(result)



elif page == "Change Access Level":

    st.subheader("Change Access Level")

    doc = select_document()

    st.write(
        "Department:",
        doc["department"]
    )

    st.write(
        "Current access:",
        doc["access_level"]
    )

    access_level = st.selectbox(
        "New access level",
        ACCESS_LEVELS,

        index=ACCESS_LEVELS.index(
            doc["access_level"]
        ),

        key=f"access_{doc['document_id']}"
    )

    if st.button("Save Access Level"):

        result = execute(
            change_document_access(
                token=token,
                document_id=doc["document_id"],
                access_level=access_level
            )
        )

        show_result(result)



elif page == "Version History":

    st.subheader("Document Version History")

    doc = select_document(
        include_inactive=True
    )

    history = execute(
        document_history(
            token,
            doc["document_id"]
        )
    )

    st.write(
        "Latest registered version:",
        doc["active_version"]
    )

    st.dataframe(
        history,
        use_container_width=True,
        hide_index=True
    )



elif page == "View Employees":

    st.subheader("Employees")

    users = execute(
        list_users(token)
    )

    st.write("Total employees:", len(users))

    display_users = [
        {
            key: value
            for key, value in user.items()
            if key != "user_id"
        }
        for user in users
    ]

    st.dataframe(
        display_users,
        use_container_width=True,
        hide_index=True
    )



elif page == "Add Employee":

    st.subheader("Add Employee")

    with st.form(
        "add_employee",
        clear_on_submit=True
    ):

        employee_id = st.text_input("Employee ID")

        full_name = st.text_input("Full name")

        email = st.text_input("Email")

        department = st.selectbox(
            "Department",
            sorted(VALID_DEPARTMENTS),
            index=None
        )

        role = st.selectbox(
            "Role",
            ["employee", "manager", "admin"]
        )

        password = st.text_input(
            "Password",
            type="password"
        )

        confirm_password = st.text_input(
            "Confirm password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Create Employee"
        )

        if submitted:

            if password != confirm_password:

                st.error("Passwords do not match.")

            elif len(password) < 15:

                st.error(
                    "Password must contain at least 15 characters."
                )

            elif not department:

                st.error("Select a department.")

            else:

                result = execute(
                    admin_create_user(
                        token=token,
                        employee_id=employee_id,
                        full_name=full_name,
                        email=email,
                        password=password,
                        department=department,
                        role=role
                    )
                )

                show_result(result)



elif page == "Update Employee":

    st.subheader("Update Employee")

    users = execute(
        list_users(token)
    )

    user_map = {
        user["employee_id"]: user
        for user in users
        if user["user_id"] != current_admin["user_id"]
    }

    if not user_map:

        st.info("No other employees available.")

        st.stop()

    employee_id = st.selectbox(
        "Select employee",
        list(user_map),

        format_func=lambda emp_id: (
            f"{emp_id} - {user_map[emp_id]['full_name']}"
        ),

        index=None
    )

    if employee_id is None:
        st.stop()

    employee = user_map[employee_id]

    st.write("Email:", employee["email"])

    departments = sorted(VALID_DEPARTMENTS)

    roles = ["employee", "manager", "admin"]

    current_department = employee["department"].lower()

    current_role = employee["role"]

    with st.form(f"update_employee_{employee_id}"):

        department = st.selectbox(
            "Department",
            departments,

            index=(
                departments.index(current_department)
                if current_department in departments
                else None
            )
        )

        role = st.selectbox(
            "Role",
            roles,

            index=(
                roles.index(current_role)
                if current_role in roles
                else None
            )
        )

        is_active = st.checkbox(
            "Account active",
            value=employee["is_active"]
        )

        submitted = st.form_submit_button(
            "Update Employee"
        )

        if submitted:

            if not department or not role:

                st.error(
                    "Select a valid department and role."
                )

            else:

                result = execute(
                    admin_update_user(
                        token=token,

                        user_id=employee["user_id"],

                        department=department,

                        role=role,

                        is_active=is_active
                    )
                )

                show_result(result)
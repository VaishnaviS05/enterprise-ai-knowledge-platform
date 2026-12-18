import unittest
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from pathlib import Path

from fastapi import HTTPException

from app.api import documents as document_api
from app.api.documents import router as documents_router
from app.api.users import router as users_router
from app.auth.dependencies import get_current_user
from app.auth.permissions import require_admin, require_employee


class PermissionTests(unittest.TestCase):
    def test_admin_permission_allows_admin_and_rejects_employee(self):
        admin = SimpleNamespace(role="admin")
        employee = SimpleNamespace(role="employee")

        self.assertIs(require_admin(current_user=admin), admin)
        with self.assertRaises(HTTPException) as error:
            require_admin(current_user=employee)

        self.assertEqual(error.exception.status_code, 403)

    def test_sensitive_api_routes_declare_authentication_and_admin_checks(self):
        for route in documents_router.routes:
            dependencies = {
                dependency.call
                for dependency in route.dependant.dependencies
            }
            self.assertIn(get_current_user, dependencies, route.path)

        for route in users_router.routes:
            dependencies = {
                dependency.call
                for dependency in route.dependant.dependencies
            }
            if route.path == "/users/me":
                self.assertIn(get_current_user, dependencies)
            else:
                self.assertIn(require_admin, dependencies, route.path)

        me_route = next(
            route for route in users_router.routes if route.path == "/users/me"
        )
        me_dependencies = {
            dependency.call
            for dependency in me_route.dependant.dependencies
        }
        self.assertIn(get_current_user, me_dependencies)

    def test_employee_permission_allows_employee_and_admin(self):
        employee = SimpleNamespace(role="employee")
        admin = SimpleNamespace(role="admin")
        unknown = SimpleNamespace(role="guest")

        self.assertIs(require_employee(current_user=employee), employee)
        self.assertIs(require_employee(current_user=admin), admin)
        with self.assertRaises(HTTPException) as error:
            require_employee(current_user=unknown)

        self.assertEqual(error.exception.status_code, 403)


class DocumentRoleAccessTests(unittest.TestCase):
    def test_admin_lists_all_documents_and_employee_lists_only_their_own(self):
        admin = SimpleNamespace(id=uuid4(), role="admin")
        employee = SimpleNamespace(id=uuid4(), role="employee")
        documents = [SimpleNamespace(
            id=uuid4(),
            filename="policy.txt",
            original_filename="policy.txt",
            file_type="txt",
            file_size=20,
            file_path="uploads/policy.txt",
            uploaded_by=employee.id,
            created_at=None,
            processing_status="completed",
            processing_error=None,
            processed_at=None,
        )]

        with (
            patch.object(
                document_api,
                "get_all_documents",
                return_value=documents,
            ) as get_all,
            patch.object(
                document_api,
                "get_documents_by_user",
                return_value=documents,
            ) as get_owned,
        ):
            self.assertEqual(
                document_api.read_all_documents(db=None, current_user=admin),
                [unittest.mock.ANY],
            )
            get_all.assert_called_once_with(None)
            get_owned.assert_not_called()

            self.assertEqual(
                len(document_api.read_all_documents(
                    db=None,
                    current_user=employee,
                )),
                1,
            )
            get_owned.assert_called_once_with(
                db=None,
                user_id=employee.id,
            )
            self.assertEqual(get_all.call_count, 1)

    def test_employee_cannot_download_or_delete_another_users_document(self):
        employee = SimpleNamespace(id=uuid4(), role="employee")
        document = SimpleNamespace(id=uuid4(), uploaded_by=uuid4(), file_path="unused")

        with patch.object(
            document_api,
            "get_document_by_id",
            return_value=document,
        ):
            with self.assertRaises(HTTPException) as download_error:
                document_api.download_document(
                    document.id,
                    db=None,
                    current_user=employee,
                )
            with self.assertRaises(HTTPException) as delete_error:
                document_api.delete_document_api(
                    document.id,
                    db=None,
                    current_user=employee,
                )

        self.assertEqual(download_error.exception.status_code, 403)
        self.assertEqual(delete_error.exception.status_code, 403)

    def test_admin_can_download_and_delete_another_users_document(self):
        admin = SimpleNamespace(id=uuid4(), role="admin")
        document_owner_id = uuid4()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "document.txt"
            path.write_text("test document", encoding="utf-8")
            document = SimpleNamespace(
                id=uuid4(),
                uploaded_by=document_owner_id,
                file_path=str(path),
                original_filename="document.txt",
            )
            with (
                patch.object(
                    document_api,
                    "get_document_by_id",
                    return_value=document,
                ),
                patch.object(
                    document_api,
                    "delete_document_service",
                ) as delete_service,
            ):
                download = document_api.download_document(
                    document.id,
                    db=None,
                    current_user=admin,
                )
                delete_response = document_api.delete_document_api(
                    document.id,
                    db=None,
                    current_user=admin,
                )

        self.assertEqual(download.filename, "document.txt")
        self.assertEqual(delete_response["document_id"], document.id)
        delete_service.assert_called_once_with(db=None, document=document)


if __name__ == "__main__":
    unittest.main()

"""Isolated unit tests for configuration and the MongoDB repository adapter."""

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from bson import ObjectId
from pymongo.errors import PyMongoError

from app.core.config import Settings, load_backend_env
from app.interfaces import mongo_repository


class TestConfigAndMongoRepositoryAdapter(unittest.TestCase):
    """Test config loading, repository import, normalization, and lookups."""

    def tearDown(self) -> None:
        with mongo_repository._REPO_LOCK:
            mongo_repository._REPO_MODULE = None

    def test_load_backend_env_and_settings_redacts_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_file = Path(tmp_dir) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "MONGODB_URI=mongodb://user:supersecret@localhost:27017/",
                        "MONGODB_DATABASE=campus_test_db",
                        "UPLOAD_DIR=custom_uploads",
                        "BASE_URL=http://127.0.0.1:8000/",
                    ]
                ),
                encoding="utf-8",
            )

            cleaned_env = {
                k: v
                for k, v in os.environ.items()
                if k not in {"MONGODB_URI", "MONGODB_DATABASE", "UPLOAD_DIR", "BASE_URL"}
            }
            with patch.dict(os.environ, cleaned_env, clear=True):
                load_backend_env(env_file)
                cfg = Settings()

                self.assertEqual(
                    os.environ["MONGODB_URI"],
                    "mongodb://user:supersecret@localhost:27017/",
                )
                self.assertEqual(cfg.MONGODB_DATABASE, "campus_test_db")
                self.assertEqual(cfg.UPLOAD_DIR, "custom_uploads")
                self.assertEqual(cfg.BASE_URL, "http://127.0.0.1:8000")
                self.assertEqual(cfg.APP_NAME, "Smart Campus Hub API")
                self.assertEqual(cfg.API_PREFIX, "/api/v1")
                self.assertNotIn("supersecret", repr(cfg))
                self.assertIn("<redacted>", repr(cfg))

    def test_get_repository_module_loads_env_before_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_file = Path(tmp_dir) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "MONGODB_URI=mongodb://localhost:27017/",
                        "MONGODB_DATABASE=isolated_test_db",
                    ]
                ),
                encoding="utf-8",
            )

            cleaned_env = {
                k: v
                for k, v in os.environ.items()
                if k not in {"MONGODB_URI", "MONGODB_DATABASE"}
            }
            with patch.dict(os.environ, cleaned_env, clear=True):
                mod = mongo_repository.get_repository_module(
                    repo_path=mongo_repository.DEFAULT_REPOSITORY_PATH,
                    env_path=env_file,
                )
                try:
                    self.assertEqual(mod.MONGODB_URI, "mongodb://localhost:27017/")
                    self.assertEqual(mod.DATABASE_NAME, "isolated_test_db")
                    self.assertTrue(callable(mod.check_connection))
                finally:
                    mod.close_connection()

        with self.assertRaises(FileNotFoundError):
            mongo_repository.get_repository_module(repo_path=Path("nonexistent_repo.py"))

    def test_semester_and_unit_normalization(self) -> None:
        self.assertEqual(
            mongo_repository.normalize_semester_filter("Sem 4"), ("Sem 4", 4)
        )
        self.assertEqual(
            mongo_repository.normalize_semester_filter("4"), ("4", "Sem 4", 4)
        )
        self.assertEqual(mongo_repository.normalize_semester_filter(4), ("Sem 4", 4))
        self.assertEqual(mongo_repository.normalize_semester_filter("All"), ())
        self.assertEqual(mongo_repository.normalize_semester_filter(None), ())

        self.assertEqual(
            mongo_repository.normalize_unit_filter("Unit 1"), ("Unit 1", 1)
        )
        self.assertEqual(mongo_repository.normalize_unit_filter(2), ("Unit 2", 2))
        self.assertEqual(
            mongo_repository.normalize_unit_filter("All Units"), ("All Units",)
        )
        self.assertEqual(mongo_repository.normalize_unit_filter("All"), ())
        self.assertEqual(mongo_repository.normalize_unit_filter(None), ())

    def test_get_resource_by_object_id_and_cache_key_and_missing(self) -> None:
        oid = ObjectId()
        now = datetime(2026, 12, 13, 10, 30, tzinfo=timezone.utc)
        mock_repo = MagicMock()
        mock_repo.get_resource.side_effect = lambda key: (
            {
                "_id": str(oid),
                "id": str(oid),
                "cacheKey": str(oid),
                "title": "CN Notes",
                "semester": 4,
                "unit": 1,
                "uploadedAt": now,
                "type": "Notes",
            }
            if key == str(oid)
            else None
        )
        mock_repo.resources_collection.find_one.side_effect = lambda filt: (
            {
                "_id": oid,
                "cacheKey": "CN_UNIT1",
                "title": "CN Notes",
                "semester": "Sem 4",
                "unit": "All Units",
                "resource_type": "Notes",
            }
            if filt == {"cacheKey": "CN_UNIT1"}
            else None
        )
        mock_repo._normalize_resource.side_effect = lambda doc: (
            None
            if doc is None
            else {
                "_id": str(doc["_id"]),
                "id": str(doc["_id"]),
                "cacheKey": doc.get("cacheKey", str(doc["_id"])),
                "title": doc["title"],
                "semester": doc["semester"],
                "unit": doc["unit"],
                "type": doc.get("resource_type", ""),
            }
        )

        with patch.object(mongo_repository, "get_repository_module", return_value=mock_repo):
            by_oid = mongo_repository.get_resource(str(oid))
            self.assertIsNotNone(by_oid)
            self.assertEqual(by_oid["id"], str(oid))
            self.assertEqual(by_oid["semester"], "Sem 4")
            self.assertEqual(by_oid["unit"], "Unit 1")
            self.assertEqual(by_oid["uploadedAt"], now.isoformat())

            by_cache_key = mongo_repository.get_resource("CN_UNIT1")
            self.assertIsNotNone(by_cache_key)
            self.assertEqual(by_cache_key["cacheKey"], "CN_UNIT1")
            self.assertEqual(by_cache_key["semester"], "Sem 4")
            self.assertEqual(by_cache_key["unit"], "All Units")

            self.assertIsNone(mongo_repository.get_resource("MISSING_KEY"))
            self.assertIsNone(mongo_repository.get_resource("   "))
            self.assertIsNone(mongo_repository.get_resource(None))  # type: ignore[arg-type]

    def test_get_all_resources_normalizes_filters_and_delegates(self) -> None:
        mock_repo = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = [
            {
                "_id": ObjectId(),
                "title": "OS Unit 1",
                "semester": 4,
                "unit": 1,
                "resource_type": "Notes",
            }
        ]
        mock_repo.resources_collection.find.return_value = mock_cursor
        mock_repo._normalize_resource.side_effect = lambda doc: {
            "_id": str(doc["_id"]),
            "id": str(doc["_id"]),
            "cacheKey": str(doc["_id"]),
            "title": doc["title"],
            "semester": doc["semester"],
            "unit": doc["unit"],
            "type": doc["resource_type"],
        }
        mock_repo.get_all_resources.return_value = [
            {
                "_id": "abc",
                "id": "abc",
                "title": "Plain Doc",
                "semester": 5,
                "unit": 2,
            }
        ]

        with patch.object(mongo_repository, "get_repository_module", return_value=mock_repo):
            filtered = mongo_repository.get_all_resources(
                subject="All",
                semester="Sem 4",
                unit="Unit 1",
                resource_type="Notes",
                search_text="OS",
                sort="popular",
            )
            self.assertEqual(len(filtered), 1)
            self.assertEqual(filtered[0]["semester"], "Sem 4")
            self.assertEqual(filtered[0]["unit"], "Unit 1")
            query_arg = mock_repo.resources_collection.find.call_args[0][0]
            self.assertEqual(query_arg["semester"], {"$in": ["Sem 4", 4]})
            self.assertEqual(query_arg["unit"], {"$in": ["Unit 1", 1]})
            self.assertNotIn("$or", query_arg)

            unfiltered = mongo_repository.get_all_resources(subject="All")
            self.assertEqual(len(unfiltered), 1)
            self.assertEqual(unfiltered[0]["semester"], "Sem 5")
            self.assertEqual(unfiltered[0]["unit"], "Unit 2")
            mock_repo.get_all_resources.assert_called_once()

    def test_subjects_notices_timetable_and_connection_helpers(self) -> None:
        mock_repo = MagicMock()
        mock_repo.check_connection.return_value = True
        mock_repo.get_subjects.return_value = [{"id": "s1", "name": "CN"}]
        mock_repo.get_notices.return_value = [{"id": "n1", "title": "Exam"}]
        mock_repo.get_timetable.return_value = [{"id": "t1", "day": "Monday"}]
        mock_repo.add_subject.return_value = "s1"
        mock_repo.add_notice.return_value = "n1"
        mock_repo.add_timetable.return_value = "t1"

        with patch.object(mongo_repository, "get_repository_module", return_value=mock_repo):
            self.assertTrue(mongo_repository.check_connection())
            self.assertEqual(mongo_repository.get_subjects(), [{"id": "s1", "name": "CN"}])
            self.assertEqual(mongo_repository.get_notices(), [{"id": "n1", "title": "Exam"}])
            self.assertEqual(mongo_repository.get_timetable(), [{"id": "t1", "day": "Monday"}])
            self.assertEqual(mongo_repository.add_subject({"name": "CN"}), "s1")
            self.assertEqual(mongo_repository.add_notice({"title": "Exam"}), "n1")
            self.assertEqual(mongo_repository.add_timetable({"day": "Monday"}), "t1")

        mock_repo.check_connection.side_effect = PyMongoError("ping failed")
        with patch.object(mongo_repository, "get_repository_module", return_value=mock_repo):
            self.assertFalse(mongo_repository.check_connection())

        # close_connection safely closes loaded module and clears cached reference.
        mongo_repository._REPO_MODULE = mock_repo
        mongo_repository.close_connection()
        mock_repo.close_connection.assert_called_once()
        self.assertIsNone(mongo_repository._REPO_MODULE)

        # Calling close_connection again when unloaded is a safe no-op.
        mongo_repository.close_connection()


if __name__ == "__main__":
    unittest.main()

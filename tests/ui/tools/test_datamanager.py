from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from gui.engine.tools.data import datamanager


pytestmark = pytest.mark.ui


@pytest.fixture
def manager(ui, ff, monkeypatch):
    return ui


@pytest.fixture
def scan(manager, ff):
    path = Path(ff.constants.INPUT_DATA_PATH) / "scan.h5"
    path.write_bytes(b"x" * 2048)
    datamanager.open_datamanager()
    return path


def test_rename_dialog_submits_filename_and_refreshes_listing(manager, scan):
    manager.invoke(manager.find("scan.h5", "datamanager_window"))
    manager.invoke(manager.find("Rename", "file_summary_window"))
    assert dpg.get_value("new_data_filename") == "scan.h5"
    dpg.set_value("new_data_filename", "renamed")
    manager.invoke("new_data_filename", "renamed")
    assert not scan.exists()
    assert scan.with_name("renamed.h5").exists()
    manager.find("renamed.h5", "datamanager_window")
    assert not dpg.does_item_exist("rename_datafile")
    assert not dpg.does_item_exist("file_summary_window")


def test_blank_rename_keeps_dialog_and_original_file(manager, scan):
    manager.invoke(manager.find("scan.h5", "datamanager_window"))
    manager.invoke(manager.find("Rename", "file_summary_window"))
    dpg.set_value("new_data_filename", "")
    manager.invoke(manager.find("Enter", "rename_datafile"))
    assert scan.exists()
    assert dpg.does_item_exist("rename_datafile")


def test_delete_requires_confirmation_and_refreshes_empty_state(manager, scan):
    manager.invoke(manager.find("scan.h5", "datamanager_window"))
    manager.invoke(manager.find("Delete", "file_summary_window"))
    assert scan.exists()
    assert "WARNING: CAN NOT BE UNDONE" in manager.texts("delete_datafile")
    manager.invoke(manager.find("Delete", "delete_datafile"))
    assert not scan.exists()
    assert not dpg.does_item_exist("delete_datafile")
    assert not dpg.does_item_exist("file_summary_window")
    assert "No Data Files Detected ..." in manager.texts("datamanager_window")


def test_closing_datamanager_closes_related_dialogs(manager, scan):
    manager.invoke(manager.find("scan.h5", "datamanager_window"))
    manager.invoke(manager.find("Rename", "file_summary_window"))
    datamanager.close_datamanager()
    assert not dpg.does_item_exist("datamanager_window")
    assert not dpg.does_item_exist("file_summary_window")
    assert not dpg.does_item_exist("rename_datafile")

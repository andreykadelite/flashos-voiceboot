"""Native widget regressions; no disk writes and no desktop input injection."""
import importlib.util
import os
import unittest
from unittest.mock import patch, MagicMock

HAS_QT = importlib.util.find_spec('PySide6') is not None
if HAS_QT:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextCursor, QAccessible
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog
    from installer.accessibility import ReadOnlyText, ReadOnlyBrowser, KeyboardButton
    from installer.dialogs import InfoDialog, ConfirmErase


@unittest.skipUnless(HAS_QT, 'Install PySide6 for native Qt accessibility tests')
class AccessibleTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_arrows_move_caret_and_native_accessible_text_position(self):
        for cls in (ReadOnlyText, ReadOnlyBrowser):
            view = cls()
            view.setPlainText('Первая строка\nВторая строка\nПоследняя строка')
            view.show()
            view.setFocus()
            self.app.processEvents()
            view.moveCursor(QTextCursor.End)
            end = view.textCursor().position()
            QTest.keyClick(view, Qt.Key_Up)
            self.assertLess(view.textCursor().position(), end)
            interface = QAccessible.queryAccessibleInterface(view).textInterface()
            self.assertIsNotNone(interface)
            self.assertEqual(view.textCursor().position(), interface.cursorPosition())
            QTest.keyClick(view, Qt.Key_Home, Qt.ControlModifier)
            self.assertEqual(0, interface.cursorPosition())
            QTest.keyClick(view, Qt.Key_Down, Qt.ShiftModifier)
            self.assertIn('Первая', view.textCursor().selectedText())
            original = view.toPlainText()
            QTest.keyClicks(view, 'must not edit')
            QTest.keyClick(view, Qt.Key_Delete)
            self.assertEqual(original, view.toPlainText())
            view.close()

    def test_new_log_entry_does_not_move_reader_or_selection(self):
        view = ReadOnlyText()
        view.setPlainText('one\ntwo\nthree')
        view.show()
        view.setFocus()
        self.app.processEvents()
        view.moveCursor(QTextCursor.End)
        QTest.keyClick(view, Qt.Key_Up)
        before = view.textCursor().position()
        view.append_entry('four')
        self.assertEqual(before, view.textCursor().position())
        QTest.keyClick(view, Qt.Key_Home)
        QTest.keyClick(view, Qt.Key_End, Qt.ShiftModifier)
        selected = view.textCursor().selectedText()
        view.append_entry('five')
        self.assertEqual(selected, view.textCursor().selectedText())
        view.close()

    def test_initial_log_and_end_caret_never_select_new_output(self):
        view = ReadOnlyText()
        view.append_entry('first')
        self.assertFalse(view.textCursor().hasSelection())
        self.assertEqual(0, view.textCursor().position())
        view.moveCursor(QTextCursor.End)
        end = view.textCursor().position()
        view.append_entry('second')
        self.assertFalse(view.textCursor().hasSelection())
        self.assertEqual(end, view.textCursor().position())
        view.selectAll()
        selected = view.textCursor().selectedText()
        view.append_entry('third')
        self.assertEqual(selected, view.textCursor().selectedText())

    def test_bounded_log_tracks_line_when_old_blocks_are_removed(self):
        view = ReadOnlyText()
        view.setMaximumBlockCount(4)
        view.setPlainText('one\ntwo\nthree\nfour')
        cursor = view.textCursor()
        cursor.setPosition(4)
        cursor.select(QTextCursor.BlockUnderCursor)
        view.setTextCursor(cursor)
        view.append_entry('five')
        self.assertEqual('two', view.textCursor().selectedText())

    def test_focused_status_snapshot_is_not_replaced_until_requested(self):
        view = ReadOnlyText('old\nstatus')
        view.show()
        view.setFocus()
        self.app.processEvents()
        view.snapshot('new status')
        self.assertEqual('old\nstatus', view.toPlainText())
        view.snapshot('new status', force=True)
        self.assertEqual('new status', view.toPlainText())
        view.close()

    def test_button_accepts_enter_and_space_without_dialog_default(self):
        button = KeyboardButton('Action')
        calls = []
        button.clicked.connect(lambda: calls.append(True))
        QTest.keyClick(button, Qt.Key_Return)
        QTest.keyClick(button, Qt.Key_Space)
        self.assertEqual(2, len(calls))

    def test_help_contents_arrows_and_tab_to_readable_text(self):
        dialog = InfoDialog('Справка', None, text='# Start\nintro\n\n## Keys\nfirst\nsecond\n\n## USB\nports')
        dialog.show()
        dialog.contents.setFocus()
        self.app.processEvents()
        QTest.keyClick(dialog.contents, Qt.Key_Down)
        self.assertIn('Keys', dialog.view.toPlainText())
        QTest.keyClick(dialog.contents, Qt.Key_Tab)
        self.assertTrue(dialog.view.hasFocus())
        before = dialog.view.textCursor().position()
        QTest.keyClick(dialog.view, Qt.Key_Down)
        self.assertGreater(dialog.view.textCursor().position(), before)
        QTest.keyClick(dialog.view, Qt.Key_Escape)
        self.assertFalse(dialog.isVisible())


@unittest.skipUnless(HAS_QT and os.name == 'nt', 'Windows Qt installer')
class WindowStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        import installer.gui as gui
        from tests.test_installer import usb
        self.gui = gui
        self.disks = [usb(), usb(number=10, path='other', pnp='other')]
        self.patches = [patch.object(gui, 'inventory', return_value=self.disks),
                        patch.object(gui, 'Bundle'), patch.object(gui, 'high_contrast', return_value=False)]
        for item in self.patches:
            item.start()
        self.window = gui.MainWindow()
        self.window.scan_timer.stop()
        self.window.show()
        self.app.processEvents()
        if self.window.scan:
            self.window.scan.wait(5000)
        self.app.processEvents()
        self.window.drives.setCurrentIndex(1)

    def tearDown(self):
        self.window.busy = False
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        for item in reversed(self.patches):
            item.stop()

    def test_removed_target_is_never_replaced_by_remaining_device(self):
        self.window.scanned(self.disks[1:])
        self.assertIsNone(self.window.selected())
        self.assertFalse(self.window.install.isEnabled())

    def test_inventory_failure_clears_the_focused_snapshot_and_requires_reselection(self):
        self.window.details.setFocus()
        self.app.processEvents()
        with patch.object(self.window, 'announce') as announce:
            self.window.scan_failed('Ошибка опроса')
            self.window.scan_failed('Ошибка опроса')
            announce.assert_called_once()
            self.assertIn('F5', announce.call_args.args[0])
        self.assertNotIn(self.disks[0]['model'], self.window.details.toPlainText())
        self.assertIsNone(self.window.selected())
        for button in (self.window.install, self.window.format, self.window.verify, self.window.iso):
            self.assertFalse(button.isEnabled())
        self.window.scanned([])
        self.assertIn('не найдены', self.window.drives.currentText())
        self.window.scanned(self.disks[1:])
        self.assertIsNone(self.window.selected())
        self.window.drives.setCurrentIndex(1)
        self.assertEqual(self.window.selected(), self.disks[1])

    def test_failed_inventory_while_confirming_does_not_start_a_worker(self):
        def lose_target():
            self.window.scan_failed('Ошибка опроса')
            return QDialog.Accepted
        with patch.object(self.gui, 'is_admin', return_value=True), \
                patch.object(self.gui.ConfirmErase, 'exec', side_effect=lose_target), \
                patch.object(self.gui.QMessageBox, 'warning') as warning, \
                patch.object(self.gui, 'JobThread') as worker:
            self.window.start_action('format')
            warning.assert_called_once()
            worker.assert_not_called()
        self.assertFalse(self.window.busy)

    def test_narrow_window_stacks_actions_in_keyboard_order(self):
        self.window.resize(460, 420)
        self.app.processEvents()
        for index, button in enumerate(self.window.action_buttons):
            self.assertIs(self.window.actions_grid.itemAtPosition(index, 0).widget(), button)

    def test_completed_background_scan_cancels_open_erase_dialog_on_disconnect(self):
        dialog = ConfirmErase(self.disks[0], 'install', 'MBR', 'exFAT', self.window)
        dialog.open()
        self.app.processEvents()
        self.assertIs(self.app.activeModalWidget(), dialog)
        self.window.scanned(self.disks)
        self.assertTrue(dialog.isVisible())
        with patch.object(self.gui, 'inventory', return_value=self.disks[1:]) as inventory:
            self.window.start_scan()
            self.assertIsNotNone(self.window.scan)
            self.assertTrue(self.window.scan.wait(5000))
            self.app.processEvents()
            inventory.assert_called_once()
        self.assertFalse(dialog.isVisible())
        self.assertEqual(dialog.result(), QDialog.Rejected)
        self.assertIsNone(self.window.selected())

    def test_background_inventory_keeps_combo_and_text_focus(self):
        self.window.details.setFocus()
        self.app.processEvents()
        self.window.details.moveCursor(QTextCursor.End)
        before = self.window.details.textCursor().position()
        self.window.scanned(self.disks)
        self.assertTrue(self.window.details.hasFocus())
        self.assertEqual(before, self.window.details.textCursor().position())

    def test_error_and_finished_event_do_not_unlock_or_open_modal(self):
        self.window.busy = True
        self.window.log.setFocus()
        self.app.processEvents()
        with patch.object(self.gui.QMessageBox, 'warning') as warning:
            self.window.on_event(dict(kind='error', message='test failure'))
            self.window.on_event(dict(kind='finished', message='cleanup finished'))
            self.assertTrue(self.window.busy)
            self.assertTrue(self.window.log.hasFocus())
            warning.assert_not_called()
            self.window.job_finished()
            self.assertFalse(self.window.busy)

    def test_f6_exposes_remaining_percentage_current_file_and_usb_speed(self):
        self.window.on_event(dict(kind='phase', phase='copy', message='Запись системы'))
        self.window.on_event(dict(kind='progress', phase='copy', message='filesystem.squashfs', percent=37.5, bytes=1000000, total_bytes=2000000))
        self.window.read_status()
        text = self.window.status.toPlainText()
        self.assertIn('осталось 62.5%', text)
        self.assertIn('filesystem.squashfs', text)
        self.assertIn('Запись на USB', text)
        self.assertEqual(100, self.window.progress.maximum())
        self.assertIn('filesystem.squashfs', QAccessible.queryAccessibleInterface(self.window.stage_label).text(QAccessible.Name))
        self.assertIn('Запись на USB', QAccessible.queryAccessibleInterface(self.window.metrics).text(QAccessible.Name))

    def test_closing_window_cannot_relaunch_elevation(self):
        self.window.closing = True
        with patch.object(self.gui, 'elevate', create=True) as elevate:
            self.window.start_action('verify')
            elevate.assert_not_called()

    def test_action_cannot_replace_the_open_menu_with_another_process(self):
        self.window.drives.setCurrentIndex(2)
        self.window.style.setCurrentIndex(1)
        self.window.filesystem.setCurrentText('NTFS')
        selected = self.window.selected()
        with patch.object(self.gui, 'is_admin', return_value=False), \
             patch.object(self.gui, 'elevate', create=True) as elevate, \
             patch.object(self.gui.QMessageBox, 'warning') as warning, \
             patch.object(self.gui.QMessageBox, 'information'), \
             patch.object(self.window, 'close') as close, \
             patch.object(self.gui, 'JobThread') as job:
            self.window.start_action('install')
            elevate.assert_not_called()
            close.assert_not_called()
            job.assert_not_called()
            warning.assert_called_once()
            self.assertIn('администратора', warning.call_args.args[2])
        self.assertIs(selected, self.window.selected())
        self.assertEqual(1, self.window.style.currentIndex())
        self.assertEqual('NTFS', self.window.filesystem.currentText())
        self.assertFalse(self.window.busy)

    def test_first_enter_uses_selected_usb_and_options_and_starts_only_one_job(self):
        from installer.model import identity
        self.window.drives.setCurrentIndex(2)
        self.window.style.setCurrentIndex(1)
        self.window.filesystem.setCurrentText('NTFS')
        self.window.install.setFocus()
        self.app.processEvents()
        with patch.object(self.gui, 'is_admin', return_value=True), \
             patch.object(self.gui.ConfirmErase, 'exec', return_value=QDialog.Accepted) as confirm, \
             patch.object(self.gui, 'JobThread') as job:
            QTest.keyClick(self.window.install, Qt.Key_Return)
            self.assertTrue(self.window.busy)
            self.assertTrue(self.window.status.hasFocus())
            self.assertFalse(self.window.install.isEnabled())
            job.assert_called_once_with(dict(action='install', target=identity(self.disks[1]),
                                            style='GPT', filesystem='NTFS', erase_confirmed=True), self.window)
            job.return_value.start.assert_called_once_with()
            confirm.assert_called_once_with()
            self.window.start_action('install')
            job.assert_called_once()

    def test_cancelled_erase_keeps_selection_options_and_install_focus(self):
        self.window.drives.setCurrentIndex(2)
        self.window.style.setCurrentIndex(1)
        self.window.install.setFocus()
        self.app.processEvents()
        with patch.object(self.gui, 'is_admin', return_value=True), \
             patch.object(self.gui.ConfirmErase, 'exec', return_value=QDialog.Rejected), \
             patch.object(self.gui, 'JobThread') as job:
            QTest.keyClick(self.window.install, Qt.Key_Space)
            job.assert_not_called()
        self.assertIs(self.disks[1], self.window.selected())
        self.assertEqual(1, self.window.style.currentIndex())
        self.assertTrue(self.window.install.hasFocus())
        self.assertFalse(self.window.busy)

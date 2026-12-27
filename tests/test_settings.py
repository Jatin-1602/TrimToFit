"""The settings file: remembers values, survives damage, never blocks the app."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from trimtofit.utils import settings


class SettingsTest(unittest.TestCase):
    def test_round_trip_and_damage(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'sub' / 'settings.json'
            with patch.dict(os.environ, {'TRIMTOFIT_SETTINGS': str(file)}):
                self.assertIsNone(settings.get('tour_done'))
                settings.set('tour_done', True)
                settings.set('last_folder', 'D:/Music')
                self.assertTrue(settings.get('tour_done'))
                self.assertEqual(settings.get('last_folder'), 'D:/Music')
                file.write_text('{ not json')            # damaged file is ignored
                self.assertEqual(settings.get('tour_done', 'default'), 'default')
                settings.set('tour_done', True)          # and repaired on the next save
                self.assertTrue(settings.get('tour_done'))

    def test_unwritable_location_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / 'file'
            blocker.write_text('x')
            with patch.dict(os.environ, {'TRIMTOFIT_SETTINGS': str(blocker / 'settings.json')}):
                settings.set('tour_done', True)          # no exception
                self.assertIsNone(settings.get('tour_done'))


if __name__ == '__main__':
    unittest.main()

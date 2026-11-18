import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import t0pic as app_module


class T0PicUpgradeTests(unittest.TestCase):
    def test_python_311_or_newer_runtime(self):
        self.assertGreaterEqual(sys.version_info[:2], (3, 11))

    def setUp(self):
        self.client = app_module.app.test_client()

    def test_generated_ids_are_four_uppercase_letters(self):
        for _ in range(20):
            self.assertRegex(app_module.new_id(), r'^[A-Z]{4}$')

    def test_upload_form_and_missing_file_validation(self):
        self.assertIn(b't0pic', self.client.get('/').data)
        self.assertEqual(self.client.post('/').status_code, 400)

    def test_image_upload_resizes_and_saves_without_network_notification(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            app_module.DATA_FOLDER = data_dir
            image_stream = io.BytesIO()
            Image.new('RGB', (2400, 1200), 'red').save(image_stream, format='PNG')
            image_stream.seek(0)

            with patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'large.png')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            saved = list(data_dir.glob('*.png'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.size, (1920, 960))
            notify.assert_called_once()


if __name__ == '__main__':
    unittest.main()

import io
import sys
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import AvifImagePlugin, Image, WebPImagePlugin, features

import t0pic as app_module


class T0PicUpgradeTests(unittest.TestCase):
    def test_python_311_or_newer_runtime(self):
        self.assertGreaterEqual(sys.version_info[:2], (3, 11))

    def test_pillow_avif_support_is_required(self):
        self.assertTrue(
            features.check('avif'),
            'Pillow must be built with AVIF support for AVIF uploads',
        )

    def setUp(self):
        self.client = app_module.app.test_client()

    def test_generated_ids_are_four_uppercase_letters(self):
        for _ in range(20):
            self.assertRegex(app_module.new_id(), r'^[A-Z]{4}$')

    def test_upload_form_and_missing_file_validation(self):
        self.assertIn(b't0pic', self.client.get('/').data)
        self.assertEqual(self.client.post('/').status_code, 400)

    def test_999_square_image_is_rejected_with_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            image_stream = io.BytesIO()
            Image.new('RGB', (999, 999), 'red').save(image_stream, format='PNG')
            image_stream.seek(0)

            with patch.object(app_module, 'DATA_FOLDER', data_dir), \
                    patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'screenshot.png')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 400)
            self.assertEqual(
                response.get_data(as_text=True),
                'Please stop uploading these screenshots',
            )
            self.assertEqual(list(data_dir.iterdir()), [])
            notify.assert_not_called()

    def test_animated_gif_upload_preserves_frames_and_timing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            image_stream = io.BytesIO()
            frames = [
                Image.new('RGB', (2400, 1200), color)
                for color in ('red', 'blue')
            ]
            frames[0].save(
                image_stream,
                format='GIF',
                save_all=True,
                append_images=frames[1:],
                duration=[80, 120],
                loop=2,
                disposal=2,
            )
            image_stream.seek(0)

            with patch.object(app_module, 'DATA_FOLDER', data_dir), \
                    patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'animated.gif')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            saved = list(data_dir.glob('*.gif'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.n_frames, 2)
                self.assertEqual(uploaded.size, (1920, 960))
                self.assertEqual(uploaded.info['loop'], 2)
                durations = []
                for frame_number in range(uploaded.n_frames):
                    uploaded.seek(frame_number)
                    durations.append(uploaded.info['duration'])
                self.assertEqual(durations, [80, 120])
            notify.assert_called_once()

    @unittest.skipUnless(features.check('avif'), 'Pillow AVIF support is unavailable')
    def test_avif_upload_resizes_and_saves_as_avif(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            image_stream = io.BytesIO()
            Image.new('RGB', (2000, 1000), 'red').save(image_stream, format='AVIF')
            image_stream.seek(0)

            with patch.object(app_module, 'DATA_FOLDER', data_dir), \
                    patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'large.avif')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            saved = list(data_dir.glob('*.avif'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.format, 'AVIF')
                self.assertEqual(uploaded.size, (1920, 960))
            notify.assert_called_once()

    @unittest.skipUnless(
        features.check('avif') and hasattr(AvifImagePlugin._avif, 'AvifEncoder'),
        'Pillow animated AVIF support is unavailable',
    )
    def test_animated_avif_upload_preserves_frames_and_timing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            image_stream = io.BytesIO()
            frames = [
                Image.new('RGB', (2000, 1000), color)
                for color in ('red', 'blue')
            ]
            frames[0].save(
                image_stream,
                format='AVIF',
                save_all=True,
                append_images=frames[1:],
                duration=[80, 120],
                quality=80,
            )
            image_stream.seek(0)

            with patch.object(app_module, 'DATA_FOLDER', data_dir), \
                    patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'animated.avif')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            saved = list(data_dir.glob('*.avif'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.n_frames, 2)
                self.assertEqual(uploaded.size, (1920, 960))
                durations = []
                for frame_number in range(uploaded.n_frames):
                    uploaded.seek(frame_number)
                    uploaded.load()
                    durations.append(uploaded.info['duration'])
                self.assertEqual(durations, [80, 120])
            notify.assert_called_once()

    @unittest.skipUnless(features.check('webp'), 'Pillow WebP support is unavailable')
    def test_webp_upload_resizes_and_saves_as_webp(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            image_stream = io.BytesIO()
            Image.new('RGB', (2400, 1200), 'red').save(image_stream, format='WEBP')
            image_stream.seek(0)

            with patch.object(app_module, 'DATA_FOLDER', data_dir), \
                    patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'large.webp')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            saved = list(data_dir.glob('*.webp'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.format, 'WEBP')
                self.assertEqual(uploaded.size, (1920, 960))
            notify.assert_called_once()

    @unittest.skipUnless(
        features.check('webp') and hasattr(WebPImagePlugin._webp, 'WebPAnimEncoder'),
        'Pillow animated WebP support is unavailable',
    )
    def test_animated_webp_upload_preserves_frames_and_timing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            image_stream = io.BytesIO()
            frames = [
                Image.new('RGB', (2400, 1200), color)
                for color in ('red', 'blue')
            ]
            frames[0].save(
                image_stream,
                format='WEBP',
                save_all=True,
                append_images=frames[1:],
                duration=[80, 120],
                loop=3,
                lossless=True,
            )
            image_stream.seek(0)

            with patch.object(app_module, 'DATA_FOLDER', data_dir), \
                    patch.object(app_module, 'controller_message') as notify:
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'animated.webp')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            saved = list(data_dir.glob('*.webp'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.n_frames, 2)
                self.assertEqual(uploaded.size, (1920, 960))
                self.assertEqual(uploaded.info['loop'], 3)
                durations = []
                for frame_number in range(uploaded.n_frames):
                    uploaded.seek(frame_number)
                    uploaded.load()
                    durations.append(uploaded.info['duration'])
                self.assertEqual(durations, [80, 120])
            notify.assert_called_once()

    def test_image_upload_resizes_and_saves_without_network_notification(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            app_module.DATA_FOLDER = data_dir
            image_stream = io.BytesIO()
            Image.new('RGB', (2400, 1200), 'red').save(image_stream, format='PNG')
            image_stream.seek(0)

            output = io.StringIO()
            with patch.object(app_module, 'controller_message') as notify, \
                    redirect_stdout(output):
                response = self.client.post(
                    '/',
                    data={'pic': (image_stream, 'large.png')},
                    content_type='multipart/form-data',
                )

            self.assertEqual(response.status_code, 200)
            self.assertIn('Image dimensions before resize: 2400x1200', output.getvalue())
            saved = list(data_dir.glob('*.png'))
            self.assertEqual(len(saved), 1)
            with Image.open(saved[0]) as uploaded:
                self.assertEqual(uploaded.size, (1920, 960))
            notify.assert_called_once()


if __name__ == '__main__':
    unittest.main()

import numpy as np
import pytest

from ai_inspect.camera import Camera, CameraError, Frame, MockCamera, OpenCVCamera


def test_mock_frames_differ_and_typed():
    cam = MockCamera("m1")
    cam.open()
    a, b = cam.grab(), cam.grab()
    assert isinstance(a, Frame) and a.camera_id == "m1"
    assert a.image.dtype == np.uint8 and a.image.shape[2] == 3
    assert not np.array_equal(a.image, b.image)


def test_mock_requires_open_and_counts_flush():
    cam = MockCamera()
    with pytest.raises(CameraError):
        cam.grab()
    cam.open()
    cam.flush()
    assert cam.flush_count == 1


def test_opencv_is_camera_and_unopened_errors():
    cam = OpenCVCamera(index=0)
    assert isinstance(cam, Camera)
    with pytest.raises(CameraError):
        cam.grab()
    with pytest.raises(CameraError):
        cam.flush()
    cam.close()  # safe when never opened


def test_opencv_flush_drops_buffered_frames():
    class FakeCap:
        def __init__(self):
            self.n = 0

        def grab(self):
            self.n += 1
            return True

        def read(self):
            self.n += 1
            return True, np.full((2, 2, 3), self.n, np.uint8)

        def release(self):
            pass

    cam = OpenCVCamera(flush_reads=5)
    cam._cap = FakeCap()
    cam.flush()
    assert cam._cap.n == 5
    assert cam.grab().image[0, 0, 0] == 6


def test_opencv_read_failure_raises():
    class Bad:
        def read(self):
            return False, None

    cam = OpenCVCamera()
    cam._cap = Bad()
    with pytest.raises(CameraError):
        cam.grab()

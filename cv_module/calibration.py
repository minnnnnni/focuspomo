# 세션 시작 시 화면 응시로 ear_baseline을 구한다.

from __future__ import annotations

import statistics

from config.aggregation import (
    CALIBRATION_MAX_PITCH_DEG,
    CALIBRATION_MAX_YAW_DEG,
    CALIBRATION_MIN_FRONTAL_RATIO,
    CALIBRATION_SEC,
)
from cv_module.head_pose import is_frontal
from schemas import Calibration


class Calibrator:
    """프레임마다 add_frame()을 호출하고, done이 되면 finish()로 결과를 받는다.

    고개 각도(pitch, yaw)를 주면 정면을 본 프레임만 ear_baseline과 평소 고개 각도에 쓴다.
    아래를 보며 측정하면 기준값이 낮게 잡혀 세션 중 진짜 졸음을 놓치고,
    옆을 보며 측정하면 눈 모양이 달라져 기준값이 틀어지기 때문이다.
    정면 프레임이 CALIBRATION_MIN_FRONTAL_RATIO 미만이면 ear_baseline=0.0을 돌려주어
    core/calibration.py가 실패(재측정 → 직전 기준값 → 거부)로 판정하게 한다. 각도를 주지 않으면 모든 프레임이 정면이다.
    """

    def __init__(self, started_at: float) -> None:
        self.started_at = started_at
        self.ended_at: float | None = None
        self._ears: list[float] = []            # 얼굴이 잡힌 프레임의 EAR
        self._frontal_ears: list[float] = []    # 그중 정면을 본 프레임의 EAR
        self._frontal_pitches: list[float] = []
        self._total_frames = 0

    @property
    def done(self) -> bool:
        return self.ended_at is not None

    def add_frame(self, timestamp: float, ear: float | None, pitch: float | None = None,
                  yaw: float | None = None) -> None:
        # ear=None은 얼굴 미검출 프레임. pitch·yaw는 고개 각도 (웹캠에서만 들어옴, 없으면 정면으로 본다).
        if self.done:
            return
        if timestamp - self.started_at >= CALIBRATION_SEC:
            self.ended_at = timestamp
            return
        self._total_frames += 1
        if ear is None:
            return
        self._ears.append(ear)
        if is_frontal(pitch, yaw, CALIBRATION_MAX_PITCH_DEG, CALIBRATION_MAX_YAW_DEG):
            self._frontal_ears.append(ear)
            if pitch is not None:
                self._frontal_pitches.append(pitch)

    @property
    def face_detected_ratio(self) -> float:
        return len(self._ears) / self._total_frames if self._total_frames else 0.0

    @property
    def frontal_ratio(self) -> float:
        """얼굴이 잡힌 프레임 중 정면을 본 프레임 비율."""
        return len(self._frontal_ears) / len(self._ears) if self._ears else 0.0

    @property
    def pitch_baseline(self) -> float | None:
        """정면 프레임의 고개 각도 중앙값 = 평소 각도 (CV-06). Calibration에는 넣지 않고 CV 스레드가 들고 있는다."""
        return float(statistics.median(self._frontal_pitches)) if self._frontal_pitches else None

    def finish(self) -> Calibration:
        """측정 원본만 돌려준다. 성공·실패 판정은 core/calibration.py에서 한다."""
        if not self.done:
            raise RuntimeError("캘리브레이션이 아직 끝나지 않았다")
        if self._frontal_ears and self.frontal_ratio >= CALIBRATION_MIN_FRONTAL_RATIO:
            baseline = statistics.median(self._frontal_ears)
        else:
            baseline = 0.0  # 정면을 거의 보지 않음 → 측정 실패로 넘긴다
        return Calibration(
            ear_baseline=float(baseline),
            valid_frames=len(self._ears),
            face_detected_ratio=self.face_detected_ratio,
            started_at=self.started_at,
            ended_at=self.ended_at,
            fallback_used=False,
        )

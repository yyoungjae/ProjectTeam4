# Formfit 기본 기준값 변경 — 문헌 검토 메모

## 설계 결정

- 고정 CSV의 샘플 사용자 평균값을 기본 프로필에서 제거한다.
- 기본 프로필은 `min_knee_angle`(내각, 완전 신전 약 180°)만 문헌 참고 깊이 구간과 비교한다.
- 기본 참고 구간은 60~90° 내각으로 설정한다. 문헌의 평행/중간 깊이 정의가 완전히 일치하지 않으므로 넓은 범위의 프로토타입용 참조로 사용한다.
- 상체 기울기·운동 시간·가동 범위에는 모집단 기준값을 부여하지 않는다. 이 항목들은 개인 기준을 생성한 사용자에게만 비교 지표로 제공한다.
- 기본 프로필은 개인 수행 변화 점수를 산출하지 않는다(`change_score=None`). 휴식 시간은 데이터 품질과 통증 조건을 통과한 경우에 한해 사용자가 입력한 RPE로만 임시 계산한다.

## 참고 문헌

1. Straub RK, Powers CM. A Biomechanical Review of the Squat Exercise: Implications for Clinical Practice. *Int J Sports Phys Ther.* 2024;19(4):490–501. https://doi.org/10.26603/001c.94600
2. Rojas-Jaramillo A, et al. Impact of the deep squat on articular knee joint structures, friend or enemy? A scoping review. *Front Sports Act Living.* 2024;6:1477796. https://doi.org/10.3389/fspor.2024.1477796
3. Haberkamp LD, Garcia MC, Bazett-Jones DM. Validity of an artificial intelligence, human pose estimation model for measuring single-leg squat kinematics. *J Biomech.* 2022;144:111333. https://doi.org/10.1016/j.jbiomech.2022.111333
4. Straub RK, Barrack AJ, Cannon J, Powers CM. Targeting the hip and/or knee extensors during the back squat in males and females: A repeated measures decision tree analysis using the relative difference in trunk and tibia inclination and knee flexion angle. *Phys Ther Sport.* 2025;73:94–99. https://doi.org/10.1016/j.ptsp.2025.03.008

## 해석상 제한

- 연구마다 무릎 굴곡각(신전 0°)과 관절 내각(완전 신전 180°)을 혼용하므로 변환이 필요하다.
- 위 문헌은 Formfit의 카메라·모델·촬영조건과 완전히 동일하지 않다. 특히 2D pose validation 논문은 청소년의 single-leg squat를 대상으로 했다.
- 문헌 범위는 자세의 합격/불합격 또는 부상 위험 판정으로 사용하지 않는다.

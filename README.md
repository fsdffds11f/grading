# 성적 조회 시스템

Pandas로 CSV/Excel 성적 파일을 검증하고 계산한 뒤 SQLite에 저장하며, Streamlit에서 학번과 이름으로 개별 성적을 조회하는 앱입니다.

## 파일 구성

- `app.py`: Streamlit 대시보드와 조회 화면
- `gradebook.py`: 입력 검증, 성적 계산, SQLite 저장
- `import_data.py`: 성적 파일 가져오기 명령
- `data/scr.csv`: 기본 입력 파일 위치 (사용자 제공 파일; 저장소에 포함하지 않음)
- `data/stat2030.db`: SQLite 데이터베이스 (가져오기 시 생성)
- `tests/`: 별도 가상 데이터 기반 테스트

## 환경 설치

프로젝트 루트(`/home/kilroy/prj/grading`)에서 실행합니다. 아래 설정은 프로젝트 내부 `grading/` 디렉터리를 uv 가상환경으로 사용합니다.

```bash
cd /home/kilroy/prj/grading
uv venv grading
UV_PROJECT_ENVIRONMENT=grading uv sync
```

의존성은 `pyproject.toml`과 `uv.lock`으로 고정합니다. `sqlite3`는 Python 표준 라이브러리이므로 별도 패키지로 설치하지 않습니다.

## 입력 데이터와 가져오기

기본 경로는 `data/scr.csv`이며, CSV, `.xls`, `.xlsx`를 지원합니다. 필수 열은 다음과 같습니다.

`sid, name, dept, mid, fin, absent, hw`

점수 범위: mid/fin 0~40, hw 0~10. absent는 0 이상의 정수여야 합니다. 학번 중복, 결측값, 필수 열 누락, 잘못된 자료형과 범위 초과는 가져오기 오류가 됩니다. 학번과 이름은 문자열로 취급합니다. `name` 열이 필수이며, 이름 자료가 없으면 임의 생성하지 말고 파일에 이름 열을 포함해야 합니다.

```bash
UV_PROJECT_ENVIRONMENT=grading uv run python import_data.py
```

다른 입력 파일을 지정할 수 있습니다.

```bash
UV_PROJECT_ENVIRONMENT=grading uv run python import_data.py --input /path/to/scr.xlsx
```

DB는 `data/stat2030.db`입니다. 재가져오기는 테이블의 기존 행을 교체하며, 기존 DB가 있으면 기본적으로 타임스탬프가 포함된 `.bak` 백업 파일을 먼저 만듭니다. 백업을 생략하는 `--no-backup` 옵션은 기존 자료를 복구할 수 없으므로 주의해서 사용하세요.

## 산정 기준

- 출석점수: 결석 0~1회 10점, 2~3회 8점, 4~5회 6점, 6회 이상 0점
- 총점: `mid + fin + att + hw` (100점 만점)
- 순위: 총점 내림차순, 동점은 공동 순위이며 다음 순위를 건너뜁니다 (예: 1, 1, 3). 강제 F도 순위에 포함됩니다.
- att 또는 hw가 0점이면 강제 F입니다.
- 나머지 학생을 대상으로 누적 상위 30% A, 70% B, 95% C, 나머지 F를 적용합니다. 경계 인원은 반올림하고 동점 총점은 같은 등급에 둡니다. 동점자 그룹이 경계를 넘으면 목표 비율과 실제 비율이 달라질 수 있습니다. 강제 F 때문에도 최종 비율은 목표와 차이가 날 수 있으며, 앱은 실제 등급 인원 분포를 보여줍니다.

## 실행

```bash
UV_PROJECT_ENVIRONMENT=grading uv run streamlit run app.py
```

브라우저에서 `http://localhost:8501`을 엽니다. 학번과 이름이 모두 DB와 정확하게 일치해야 성적이 표시됩니다. 조회 실패 메시지는 학번 존재 여부를 구분하지 않습니다. 결과 화면의 `조회 완료`를 누르면 조회 정보와 입력값이 초기화됩니다.

## 테스트

```bash
UV_PROJECT_ENVIRONMENT=grading uv run pytest -q
```

테스트는 별도 임시 데이터를 사용하며 실제 학생 자료를 출력하지 않습니다.

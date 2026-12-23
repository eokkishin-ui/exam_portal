# 시험준비 포털 (Flask 1차 버전)

손해평가사 1차·2차 · 경영지도사 2차 · G-TELP Level 2 준비용 개인 포털입니다.
지금 들어 있는 기능:
- **홈 대시보드**: D-day, 과목별 진도, 최근 공부한 항목, 최근 14일 학습량
- **검색**: 암기카드·예상문제·자료실을 한꺼번에 찾기
- **어두운 모드**: 오른쪽 위 달 모양 버튼으로 바꾸기
- **암기카드**: 상법 보험편 189장 · 농어업재해보험법령 291장 · 재배학 및 원예작물학 108장 · G-TELP 문법 130장 · 손해평가사 2차 용어 295장(카드 파일은 따로 올려야 해요, 아래 참고)
- **카드 메모**: 정답 화면 아래에 내 메모를 적어 두기 (메모한 카드만 모아 보기, 검색 가능)
- **예상문제**: 손해평가사 과목별 100문제 · G-TELP 문법 52문제(4지선다) — 먼저 풀고 채점 후 정답·해설, 틀린 문제만 다시 풀기
- **자료실**: 폴더 만들기, PC·휴대폰에서 파일 올리기(PDF·Word·한글·그림 등), 기본 정리본 6종 (G-TELP 문법 핵심포인트 포함)
- **비밀번호 로그인**

> 처음 실행하면 **비밀번호 만들기** 화면이 나와요. 인터넷에 올리는 방법은 **DEPLOY.md** 를 보세요.

---

## 1. 처음 한 번만: 설치

### ① 파이썬 설치
- **Windows**: https://www.python.org/downloads/ 에서 최신 버전을 내려받아 설치해요.
  설치 첫 화면 아래쪽의 **"Add python.exe to PATH"를 꼭 체크**하세요.
- **Mac**: 같은 주소에서 macOS용 설치 파일을 받아 설치해요.

설치 확인: 명령 창(Windows는 `cmd`, Mac은 `터미널`)을 열고 입력해요.
```
python --version
```
`Python 3.xx` 가 나오면 성공이에요. (Mac은 `python3 --version`)

### ② 압축 풀기
`exam_portal.zip`을 원하는 곳에 풀어요. 예: `문서\exam_portal`

### ③ Flask 설치
명령 창에서 그 폴더로 이동한 뒤 설치해요.
```
cd 문서\exam_portal
pip install -r requirements.txt
```
(Mac은 `cd ~/Documents/exam_portal` 그리고 `pip3 install -r requirements.txt`)

---

## 2. 매번: 실행

```
python app.py
```
(Mac은 `python3 app.py`)

화면에 `Running on http://127.0.0.1:5000` 이 나오면 브라우저에서
**http://127.0.0.1:5000** 을 열어요.
끝낼 때는 명령 창에서 `Ctrl + C`.

> 처음 실행하면 같은 폴더에 `portal.db` 파일이 생겨요. 학습 기록과 카드 메모, 비밀번호가 모두 여기 저장되니 지우지 마세요.
> 비밀번호를 잊어버렸다면: 서버를 끄고 `portal.db` 를 지우면 처음 상태(비밀번호 만들기)로 돌아가요. 단, 학습 기록도 함께 지워져요.

### 휴대폰에서도 보고 싶다면 (같은 와이파이)
1. `app.py` 맨 아래 `host="127.0.0.1"` 을 `host="0.0.0.0"` 으로 바꿔요.
2. PC의 IP 주소를 확인해요 (Windows: `ipconfig` → IPv4 주소, 예: 192.168.0.12).
3. 휴대폰 브라우저에서 `http://192.168.0.12:5000` 을 열어요.
   PC와 휴대폰이 **같은 기록(portal.db)** 을 함께 써요.
   (처음에 Windows 방화벽 허용 창이 뜨면 "개인 네트워크" 허용)

---

## 3. 파일 구조 (공부용 지도)

```
exam_portal/
├─ app.py            ← 본체. 주소(URL)마다 어떤 화면을 보여 줄지 정해요 (라우트)
├─ library.py        ← 자료실 (폴더·파일 올리기) — 블루프린트
├─ quiz.py           ← 예상문제 풀이 — 블루프린트
├─ db.py             ← 데이터베이스. 표 만들기, 카드 불러오기
├─ requirements.txt  ← 필요한 라이브러리 목록 (flask)
├─ .gitignore        ← GitHub에 올리지 않을 파일 목록 (portal.db 등)
├─ DEPLOY.md         ← 인터넷에 올리는 방법
├─ data/
│   ├─ sangbeop_cards.json   ← 상법 암기카드 데이터
│   ├─ nongup_cards.json     ← 농어업재해보험법령 암기카드 데이터 (법·시행령·손해평가요령)
│   ├─ nonghak_cards.json    ← 재배학 및 원예작물학 암기카드 데이터
│   ├─ gtelp_cards.json      ← G-TELP 문법 암기카드 데이터
│   └─ questions_*.json      ← 과목별 예상문제
├─ uploads/          ← 자료실에 올린 파일 (자동 생성, GitHub에는 안 올라감)
├─ docs/             ← 자료실 정리본 (.docx 원본 + 포털에서 읽는 .html)
├─ templates/        ← 화면(HTML) 틀. {{ }} 안에 파이썬 값이 들어가요 (Jinja)
│   ├─ base.html     ← 모든 화면 공통: 위쪽 메뉴
│   ├─ login.html    ← 로그인 / 비밀번호 만들기
│   ├─ _icons.html   ← 아이콘 그림 모음
│   ├─ home.html     ← 홈 대시보드
│   ├─ search.html   ← 검색 결과
│   ├─ study.html    ← 암기카드
│   └─ settings.html ← 시험 날짜 설정
└─ static/
    └─ style.css     ← 색·글꼴·배치
```

> **손해평가사 2차 용어 카드**: `data/loss2_cards.json` 은 용어해설집 원문이 들어 있어 GitHub에 올리지 않아요.
> PythonAnywhere **Files** 메뉴에서 `exam_portal/data/` 폴더에 이 파일을 직접 올리고 **Reload** 하세요. 내용을 고친 새 파일도 같은 방법으로 덮어쓰면 돼요(학습 기록은 그대로 남아요).

**흐름 한 줄 요약**: 브라우저가 주소 요청 → `app.py`의 함수 실행 → `db.py`로 DB에서 값 꺼냄 → `templates`의 HTML에 값을 끼워 넣어 돌려줌.

---

## 4. 직접 고쳐 보며 공부하기 (쉬운 순서)

1. **색 바꾸기**: `static/style.css` 맨 위 `--brand:#4f46e5`(버튼 색)를 다른 색으로 → 새로고침
2. **문구 바꾸기**: `templates/home.html` 의 `오늘은 무엇을 공부할까요?` 를 원하는 제목으로
3. **하루 최소 학습량 바꾸기**: `app.py` 의 `max(10, ...)` 에서 10을 20으로
4. **시험 추가하기**: `db.py` 의 `DEFAULT_EXAMS` 에 한 줄 추가 → `portal.db` 지우고 다시 실행
5. **새 과목 카드 추가하기**: `data/` 에 JSON 파일을 넣고 `db.py` 의 `SUBJECTS` 에 한 줄 추가

`debug=True` 로 켜져 있어서, 파이썬 파일을 저장하면 서버가 자동으로 다시 시작돼요.
에러 화면이 나오면 맨 아래 빨간 줄을 복사해서 Claude에게 보여 주세요.

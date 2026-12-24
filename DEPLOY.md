# 인터넷에 올리기 (GitHub + PythonAnywhere)

완성되면 **https://아이디.pythonanywhere.com** 주소로 PC·휴대폰 어디서나 접속할 수 있어요.
학습 기록은 PythonAnywhere 서버의 `portal.db`에 계속 저장됩니다.

```
[내 PC]  코드 수정 → GitHub Desktop으로 올리기(Push)
                         ↓
[GitHub] 코드 보관소
                         ↓  git pull
[PythonAnywhere] 실제로 돌아가는 서버 → Reload
```

---

## 0단계. 먼저 내 PC에서 확인
새 버전을 실행(`python app.py`)하면 **비밀번호 만들기** 화면이 나와요.
비밀번호를 만들고 잘 들어가지는지 확인해요. (내 PC용 비밀번호예요)

---

## 1단계. GitHub에 코드 올리기 (처음 한 번)

1. https://github.com 에서 회원가입해요.
2. **GitHub Desktop**(https://desktop.github.com)을 설치하고 GitHub 계정으로 로그인해요.
3. GitHub Desktop 메뉴 **File → Add local repository** → `exam_portal` 폴더 선택.
   "This directory does not appear to be a Git repository" 가 나오면 **create a repository** 를 눌러요.
   - Name: `exam_portal` / Git ignore: **None** (이미 `.gitignore` 파일이 있어요) → **Create repository**
4. 오른쪽 위 **Publish repository** 클릭.
   - **"Keep this code private" 체크를 해제**하면(공개) 다음 단계가 가장 쉬워요.
     코드에는 개인 정보가 없어요. 학습 기록·비밀번호가 담긴 `portal.db`는 `.gitignore`로 빠져 있어요.
   - 비공개로 하고 싶으면 4단계 아래 "비공개 저장소일 때"를 참고하세요.

---

## 2단계. PythonAnywhere 가입 (처음 한 번)

1. https://www.pythonanywhere.com → **Pricing & signup** → **Create a Beginner account**(무료).
2. 여기서 정한 **아이디(username)** 가 사이트 주소가 돼요. 예: `jeongstudy` → `jeongstudy.pythonanywhere.com`
3. 이메일 인증까지 마쳐요.

---

## 3단계. 코드를 PythonAnywhere로 가져오기 (처음 한 번)

1. 위쪽 메뉴 **Consoles** → **Bash** 를 눌러 검은 콘솔을 열어요.
2. 아래를 입력해요. (`GitHub아이디`는 본인 것으로)
   ```
   git clone https://github.com/GitHub아이디/exam_portal.git
   ```
3. `ls exam_portal` 을 입력해서 `app.py` 등이 보이면 성공이에요.

---

## 4단계. 웹앱 만들기 (처음 한 번)

1. 위쪽 메뉴 **Web** → **Add a new web app** → Next
2. **Manual configuration** 선택 → 가장 최신 Python 버전 선택 → Next
3. 만들어진 Web 화면에서 아래를 설정해요. (`아이디`는 PythonAnywhere 아이디)

   **Code 영역**
   - Source code: `/home/아이디/exam_portal`
   - Working directory: `/home/아이디/exam_portal`

   **WSGI configuration file** 링크를 눌러 파일을 열고, **내용을 전부 지운 뒤** 아래만 넣고 **Save**:
   ```python
   import sys
   path = '/home/아이디/exam_portal'
   if path not in sys.path:
       sys.path.insert(0, path)

   from app import app as application
   ```

   **Static files 영역** (Enter URL / Enter path)
   - URL: `/static/`
   - Directory: `/home/아이디/exam_portal/static/`

   **Security 영역**
   - **Force HTTPS** 를 Enabled 로 (비밀번호가 암호화돼서 전송돼요)

4. 맨 위 초록색 **Reload** 버튼 클릭.
5. `https://아이디.pythonanywhere.com` 접속 → **비밀번호 만들기** 화면이 나오면 성공!
   (내 PC와 다른 비밀번호여도 괜찮아요)

> **에러 화면이 나오면**: Web 화면의 **Error log** 링크를 열어 맨 아래 몇 줄을 복사해서 Claude에게 보여 주세요.
> 만약 `No module named 'flask'` 라면 Bash 콘솔에서 `pip install --user flask` 후 Reload.

### 비공개 저장소일 때
3단계의 `git clone` 에서 비밀번호를 물어요. GitHub 비밀번호 대신 **토큰**을 넣어야 해요.
GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained token** 을
`exam_portal` 저장소 **읽기(Contents: Read-only)** 권한으로 만들어 붙여 넣어요.

---

## 5단계. 코드를 고쳤을 때 (매번)

1. **내 PC**: GitHub Desktop 왼쪽 아래 Summary에 무엇을 바꿨는지 적고 **Commit to main** → **Push origin**
2. **PythonAnywhere**: Consoles → Bash 에서
   ```
   cd exam_portal
   git pull
   ```
3. **Web** 화면에서 **Reload**

학습 기록(`portal.db`)과 올린 자료·악보(`uploads` 폴더)은 git에 들어 있지 않아서 업데이트해도 그대로 남아요.

> **처음 한 번만 (좋은 자료 Word 미리보기용)**: Bash 콘솔에서 `pip install --user python-docx` 를 실행하고 Reload 하세요.
> 설치하지 않아도 포털은 동작하고, Word 파일은 "내려받기"로 열 수 있어요.
> 무료 계정의 저장공간은 512MB예요. 큰 PDF를 많이 올리면 금방 찰 수 있으니 좋은 자료 화면의 "사용 중" 용량을 가끔 확인하세요.

---

## 꼭 기억할 것

- **한 달에 한 번 연장**: 무료 계정의 웹앱은 일정 기간이 지나면 멈춰요.
  Web 화면의 **"Run until 1 month from today"** 버튼을 한 달 안에 눌러 주세요.
  (PythonAnywhere가 만료 전에 이메일로도 알려 줘요)
- **내 PC 기록을 서버로 옮기고 싶다면(선택)**: Web의 Reload 전에 **Files** 메뉴 →
  `exam_portal` 폴더 → **Upload a file** 로 내 PC의 `portal.db` 를 올려요.
  이때 비밀번호도 내 PC에서 만든 것으로 바뀌어요.
- **백업**: 가끔 Files 메뉴에서 `portal.db` 를 내려받아 두면 안심이에요.

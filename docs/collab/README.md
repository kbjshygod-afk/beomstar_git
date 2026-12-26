# Claude와 ChatGPT가 같이 일하는 방법

## 공용 작업 폴더
| 무엇 | 경로 |
|---|---|
| 저장소(공용 작업 폴더) | https://github.com/kbjshygod-afk/beomstar_git |
| 기준 브랜치 | `claude/dazzling-ride-a0nb4k` (기본 브랜치라 따로 고르지 않아도 돼요) |
| ChatGPT가 읽는 지시문 | `AGENTS.md` (저장소 맨 위 — Codex가 스스로 찾아 읽어요) |
| 작업 목록 | `docs/collab/tasks.md` |
| 결과 보고서 | `docs/collab/reports/` |
| 언어 앱 | `language-teacher/` · 시험은 `tools/tests/` |

Claude의 작업 폴더는 클라우드 안의 임시 컴퓨터(`/home/user/beomstar_git`)라서 ChatGPT가 직접 들어올 수 없어요.
대신 Claude가 한 일은 모두 위 저장소에 올라가므로, **저장소가 두 AI의 공용 작업 폴더**예요.

## 처음 한 번: ChatGPT에 저장소 연결하기
ChatGPT 화면은 자주 바뀌어서 단추 이름이 조금 다를 수 있어요.

1. https://chatgpt.com/codex 를 열고 ChatGPT 계정으로 들어가요(유료 요금제에 포함된 기능이에요).
2. **GitHub 연결**을 누르고 `kbjshygod-afk` 계정에서 **`beomstar_git` 저장소만** 골라 허용해요.
3. **환경(Environment) 만들기**에서 `beomstar_git`을 고르고, 설정 스크립트(setup script) 칸에 이 한 줄을 넣어요.
   ```
   bash tools/tests/setup.sh
   ```
4. 끝이에요. 비밀번호나 API 키는 어디에도 넣지 않아요.

## 처음 보낼 말 (그대로 복사)
```
kbjshygod-afk/beomstar_git 저장소에서 일해 줘. 기준 브랜치는 claude/dazzling-ride-a0nb4k 야.
먼저 AGENTS.md 를 끝까지 읽고, docs/collab/tasks.md 에서 담당이 ChatGPT이고 상태가 "대기"인 것 중 맨 위 작업 하나를 해 줘.
작업에 적힌 "고쳐도 되는 파일"만 고치고, 시험을 돌린 뒤 AGENTS.md 의 양식대로 PR을 올려 줘. 직접 합치지는 마.
끝나면 쉬운 한국어로 세 줄만 보고해 줘.
```

## 그다음부터 되풀이
| 순서 | 누구에게 | 보낼 말 |
|---|---|---|
| 1 | ChatGPT | `AGENTS.md 읽고 다음 작업 해 줘` |
| 2 | (ChatGPT가 PR을 올림 — 화면에 PR 만들기 단추가 있으면 눌러요) | |
| 3 | Claude | `챗GPT PR 확인해 줘` |
| 4 | Claude가 검토해서 합치거나 고칠 점을 PR에 남김 | |
| 5 | 고칠 점이 있으면 ChatGPT(같은 대화) | `PR에 달린 Claude 의견 반영해 줘` |

새 일을 맡기고 싶으면 Claude에게 `이거 챗GPT한테 시킬 작업으로 적어 줘: …`라고 하면 돼요. Claude가 `tasks.md`에 자세한 지시로 적어 두고, 1번부터 다시 해요.

## 안전장치
- ChatGPT는 **PR만** 올려요. 기본 브랜치에 들어가면 바로 실제 사이트에 배포되기 때문에, 합치는 것은 Claude가 시험을 돌려 본 뒤에 해요.
- 같은 파일을 둘이 동시에 고치지 않도록, Claude가 고치는 파일은 `tasks.md` 맨 위 🔒에 적어요.
- 이 저장소는 누구나 볼 수 있어요. 비밀번호·키·개인정보는 작업 지시에도 적지 않아요.

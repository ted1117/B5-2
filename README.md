# 파일이 언제 어떻게 바뀌었는지 기록하는 작은 프로그램 만들기

커밋 구조를 구축하고 브랜치를 관리하며, 커밋을 검색하고 정렬하는 시스템을 갖춘 Mini Git을 구현하여 Git의 동작 원리를 배워봅니다.

## 실행

Python 3.10 이상, 외부 라이브러리 없음. (Python 3.12에서 확인)

```bash
python3.12 main.py
```

`mini-git>` 프롬프트에 명령을 입력합니다. `exit` 또는 `quit`으로 종료합니다.

## 명령어

명령어는 대소문자를 구분하지 않습니다. 공백이 들어간 인자는 따옴표로 감쌉니다(`COMMIT "Add login feature"`).

| 명령어 | 동작 |
| --- | --- |
| `INIT <user_name>` | 저장소 초기화, `main` 브랜치 생성, 현재 사용자 설정 |
| `BRANCH <branch_name>` | 현재 커밋(HEAD)을 가리키는 브랜치 생성 |
| `SWITCH <branch_name>` | HEAD를 해당 브랜치로 이동 |
| `COMMIT <message>` | 현재 HEAD를 부모로 하는 커밋 생성, 역색인 갱신 |
| `LOG` | 모든 커밋을 부모가 자식보다 먼저 나오는 순서로 출력 |
| `LOG --sort-by=date\|author` | 시간순 또는 작성자 이름순(오름차순)으로 출력 |
| `PATH <commit1> <commit2>` | 두 커밋 사이의 최단 경로, 없으면 `No path` |
| `ANCESTORS <commit_hash>` | 해당 커밋의 모든 조상 |
| `SEARCH <keyword>` | 메시지에 키워드가 들어 있는 커밋 |
| `SEARCH --author=<name>` | 특정 작성자의 커밋 |
| `STATUS`, `HELP` | 현재 상태 / 도움말 |

오류 메시지: `Invalid args`, `Unknown branch: <name>`, `Unknown commit: <hash>`, `Unknown command: <name>`,
`Branch already exists: <name>`, `Not initialized. Run: INIT <user_name>`

### 알아 둘 동작

- **`INIT`을 다시 실행하면** 이력은 그대로 두고 현재 사용자만 바꿉니다. 여러 작성자의 커밋을 만들어 `SEARCH --author`, `LOG --sort-by=author`를 확인할 수 있습니다.
- **커밋 hash**는 7자리이며 실행할 때마다 달라집니다(내용 + 시각 + 순번의 SHA-1). 명령에는 7자리 전체를 입력합니다.
- **`SEARCH <keyword>`** 는 단어 단위로 일치합니다(`login`은 찾지만 `log`로는 `login`을 찾지 못합니다). 대소문자는 무시하고, 여러 단어를 주면 모두 포함한 커밋만 나옵니다. `--author`는 이름이 정확히 같아야 합니다.
- **커밋이 하나도 없을 때 만든 브랜치**는 부모 없는 커밋으로 시작하므로, 다른 브랜치와 이어지지 않은 이력이 됩니다(`PATH`가 `No path`를 출력하는 경우).
- **정렬 동률**: 시각이나 작성자가 같은 커밋끼리는 `LOG`(위상 정렬) 순서를 유지합니다.

## 실행 예시

```text
mini-git> init "Alice"
Initialized repository.
Current branch: main
Current user: Alice

mini-git> commit "Initial commit"
[main d623c36] Initial commit

mini-git> branch feature
Created branch: feature

mini-git> switch feature
Switched to branch: feature

mini-git> commit "Add login feature"
[feature 2241b05] Add login feature

mini-git> switch main
Switched to branch: main

mini-git> INIT Bob
Repository already initialized.
Current branch: main
Current user: Bob

mini-git> commit "Add payment feature"
[main 318543c] Add payment feature

mini-git> log
commit d623c36 (Alice, 2026-11-15 19:33:09) [main]
Initial commit
commit 2241b05 (Alice, 2026-11-15 19:33:09) [feature] parents: d623c36
Add login feature
commit 318543c (Bob, 2026-11-15 19:33:09) [main] parents: d623c36
Add payment feature

mini-git> path 2241b05 318543c
Path: 2241b05 -> d623c36 -> 318543c

mini-git> ancestors 318543c
Ancestors of 318543c (1):
- d623c36: Initial commit

mini-git> search "login"
Found 1 commit:

- 2241b05: Add login feature

mini-git> search --author=Bob
Found 1 commit:

- 318543c: Add payment feature
```

`[main]`은 커밋이 만들어진 브랜치, `parents:`는 부모 커밋입니다.

## 코드 구조

| 파일 | 내용 |
| --- | --- |
| `main.py` | 엔트리 포인트 |
| `minigit/cli.py` | REPL, 명령 파싱(`MiniGitCLI._tokenize`), 출력 형식 |
| `minigit/repository.py` | 브랜치 / HEAD / 사용자 상태와 명령별 동작 |
| `minigit/commit_graph.py` | `Commit`, `CommitGraph`: 위상 정렬, 최단 경로, 조상 탐색 |
| `minigit/index.py` | `InvertedIndex`: keyword / author 역색인 |
| `minigit/sorting.py` | 병합 정렬 |

## 구현 원리

### 커밋 그래프가 DAG인 이유

- 자식에서 부모로 향하는 간선
- 생성된 커밋은 변경 불가, 새 커밋의 부모는 기존 커밋으로 제한
- 나중 커밋 → 이전 커밋으로만 간선이 이어지므로 사이클 형성 불가
- 브랜치 분기 시 한 부모에 여러 자식 연결 가능, Git의 병합 커밋처럼 한 자식에 여러 부모 연결 가능
- 병합 명령 미제공, `CommitGraph`는 부모가 0개 이상인 커밋 처리 가능
- `hash → Commit` 딕셔너리에 커밋 저장, 평균 O(1)에 조회

### LOG: 부모가 먼저 나오는 순서 (위상 정렬)

- Kahn 알고리즘으로 위상 정렬
- 각 커밋의 미출력 부모 수 계산, 부모가 없는 커밋부터 큐에 추가
- 커밋을 하나 출력할 때마다 각 자식의 미출력 부모 수를 1씩 감소시키고, 0이 된 자식을 큐에 추가
- 모든 부모의 출력이 끝난 뒤 자식을 큐에 넣어 부모 우선 순서 보장
- 시간복잡도 O(V + E)

### PATH: 최단 경로 (BFS)

- 부모-자식 연결을 무방향 간선으로 취급하고 너비 우선 탐색(BFS) 수행
- 가까운 정점부터 방문해, 모든 간선의 가중치가 같을 때 최초 도달 거리로 최단 거리 확정
- 사전순으로 가장 작은 최단 경로를 선택하는 두 단계
  - 도착 커밋에서 BFS를 수행해 도달 가능한 각 커밋의 도착점까지 거리 계산
  - 출발 커밋에서 도착점까지 거리가 정확히 1 줄어드는 이웃 중 hash가 가장 작은 커밋으로 이동 반복
- 매 단계에서 거리를 1씩 줄여 최단 경로 보장, 가장 작은 hash를 선택해 사전순 최소 보장
- 시간복잡도 O(V + E)

### ANCESTORS: 조상 탐색

- 해당 커밋에서 부모 방향으로만 BFS 수행
- 여러 경로에서 같은 조상을 만나도 `visited` 집합으로 중복 방문 방지
- 시간복잡도 O(V + E)

### 정렬

- 병합 정렬 직접 구현
- 리스트를 반으로 나눠 각각 정렬한 뒤, 정렬된 두 리스트를 앞에서부터 비교하며 병합
- 평균과 최악의 시간복잡도 모두 O(n log n) (분할 깊이 log n × 단계별 병합 비용 n)
- 추가 공간 O(n)
- `key` 함수로 비교 기준 지정 (`date`는 timestamp, `author`는 소문자로 바꾼 이름)
- 비교 값이 같으면 왼쪽 원소를 먼저 선택해 원래 순서(위상 정렬 순서)를 유지하는 안정 정렬

### 역색인

- 커밋 생성 시 메시지를 공백으로 분리하고, 각 단어를 소문자로 변환한 뒤 양끝 문장부호 제거
- `단어 → 커밋 hash 목록` 및 `작성자 → 커밋 hash 목록`에 등록
- 순회 검색은 커밋 N개의 메시지를 모두 확인하는 데 O(N × 메시지 길이) 소요
- 역색인 검색은 딕셔너리에서 단어를 한 번 조회하는 데 평균 O(1), 결과 반환에는 결과 개수만큼의 비용 소요
- 커밋 생성 시 단어 수만큼 등록하고 추가 메모리를 사용해 검색 비용 절감

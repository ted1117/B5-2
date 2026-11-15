# Mini Git

Git의 핵심 구조(커밋 그래프, 브랜치, 로그, 검색)를 직접 구현한 CLI 프로그램입니다.
커밋 메타데이터만 다루며, 모든 데이터는 메모리에만 있습니다(프로그램을 끄면 사라집니다).

## 실행

Python 3.10 이상, 외부 라이브러리 없음. (Python 3.12에서 확인)

```bash
python3.12 main.py
```

`mini-git>` 프롬프트에 명령을 입력합니다. `exit` 또는 `quit`으로 종료합니다.

테스트 실행:

```bash
python3.12 -m unittest discover -s tests
```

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
| `minigit/cli.py` | REPL, 명령 파싱(`tokenize`), 출력 형식 |
| `minigit/repository.py` | 브랜치 / HEAD / 사용자 상태와 명령별 동작 |
| `minigit/commit_graph.py` | `Commit`, `CommitGraph`: 위상 정렬, 최단 경로, 조상 탐색 |
| `minigit/index.py` | `InvertedIndex`: keyword / author 역색인 |
| `minigit/sorting.py` | 병합 정렬 |
| `tests/test_minigit.py` | 단위 테스트 |

`sorted()`, `list.sort()`, 그래프 라이브러리는 쓰지 않았습니다.

## 구현 원리

### 커밋 그래프가 DAG인 이유

커밋은 자신의 부모를 가리킵니다(자식 → 부모 방향 간선). 커밋은 한번 만들어지면 바뀌지 않고, 새 커밋은 이미 존재하는 커밋만 부모로 삼을 수 있습니다. 그래서 간선은 항상 "나중 커밋 → 이전 커밋"으로만 생기고, 되돌아오는 길(사이클)이 만들어질 수 없습니다. 브랜치가 갈라지면 한 부모에 자식이 여럿 생기고, Git의 병합 커밋처럼 한 커밋이 부모를 여럿 가질 수도 있으므로 트리가 아니라 DAG입니다. 이 프로그램에는 병합 명령이 없지만, `CommitGraph`는 부모가 0개 이상인 커밋을 그대로 다룹니다.

커밋은 `hash → Commit` 딕셔너리에 저장해 평균 O(1)에 찾습니다.

### LOG: 부모가 먼저 나오는 순서 (위상 정렬)

Kahn 알고리즘을 씁니다. 각 커밋의 "아직 출력되지 않은 부모 수"를 세고, 그 값이 0인 커밋(부모 없는 커밋)부터 큐에 넣습니다. 커밋을 하나 출력할 때마다 그 자식들의 값을 1씩 줄이고, 0이 된 자식을 큐에 넣습니다. 모든 부모가 출력된 뒤에야 자식이 큐에 들어가므로 순서가 보장됩니다. 시간복잡도 O(V + E).

### PATH: 최단 경로 (BFS)

부모-자식 연결을 무방향 간선으로 보고 너비 우선 탐색을 합니다. BFS는 가까운 정점부터 차례로 방문하므로, 간선 가중치가 모두 같을 때 처음 도달한 거리가 곧 최단 거리입니다.

사전순으로 가장 작은 경로를 고르기 위해 두 단계로 나눴습니다.

1. 도착 커밋에서 BFS를 돌려 모든 커밋의 "도착점까지 거리"를 구합니다.
2. 출발 커밋에서 시작해, 거리가 정확히 1 줄어드는 이웃 중 hash가 가장 작은 커밋으로 이동하기를 반복합니다.

거리가 1씩 줄어드는 이웃만 따라가므로 항상 최단 경로이고, 매 단계에서 가장 작은 hash를 고르므로 사전순 최소입니다. O(V + E).

### ANCESTORS: 조상 탐색

해당 커밋에서 부모 방향으로만 BFS를 합니다. 부모가 여럿인 커밋이 있으면 같은 조상을 여러 경로로 만나므로 `visited` 집합으로 한 번씩만 담습니다. O(V + E).

### 정렬

병합 정렬을 직접 구현했습니다. 리스트를 반으로 나눠 각각 정렬한 뒤, 두 정렬된 리스트를 앞에서부터 비교하며 합칩니다.

- 시간복잡도: 평균과 최악 모두 O(n log n) (반으로 나누는 깊이 log n × 단계마다 합치는 비용 n)
- 추가 공간: O(n)
- 안정 정렬: 값이 같으면 왼쪽(원래 앞에 있던) 원소를 먼저 꺼냅니다.

`key` 함수를 받아 비교 기준을 바꿉니다(`date`는 timestamp, `author`는 소문자로 바꾼 이름).
안정 정렬이라 값이 같은 커밋끼리는 원래 순서(위상 정렬 순서)가 유지됩니다.

### 역색인

커밋을 만들 때 메시지를 공백으로 나누고 소문자로 바꾼 뒤(양끝 문장부호 제거) `단어 → 커밋 hash 목록`에 등록하고, `작성자 → 커밋 hash 목록`에도 등록합니다.

- 순회 검색: 커밋 N개의 메시지를 모두 확인 → O(N × 메시지 길이)
- 역색인 검색: 딕셔너리에서 단어를 한 번 조회 → 평균 O(1) + 결과 개수

검색 비용을 커밋 생성 시점(단어 수만큼의 등록)으로 옮기고, 메모리를 더 쓰는 대신 검색을 빠르게 한 것입니다.

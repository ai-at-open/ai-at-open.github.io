---
title: "코딩 에이전트 메모리와 컨텍스트 엔지니어링을 쉽게 — Memorise 소개"
seo_title: "Memorise: 코딩 에이전트 로컬 메모리와 컨텍스트 엔지니어링 - ai.at.open"
description: "외부 의존성 없는 로컬 2계층 메모리 엔진 Memorise를 소개합니다. 프로젝트 자동 설정, 결정 캡처, 토큰 예산 제어, 충돌 검토, 실측 기준까지 정리했습니다."
slug: "memorise-2tier-agent-memory-benchmark"
date: "2026-12-19"
tags:
  - Open Source
  - Agent Memory
  - Context Engineering
  - MCP
  - SQLite FTS5
---

어제 코딩 에이전트와 한참 논의해 정한 규칙을 오늘 새 세션에서 처음부터 다시 설명해 보신 적 있을 겁니다.
반대로 과거 세션 로그를 통째로 붙여 넣으면 컨텍스트 창이 금세 지저분해지고, 몇 달 전 폐기한 설계까지 함께 섞여 들어옵니다.

[1편](/posts/agent-memory-bitter-lesson-llm-wiki/)에서는 이 문제를 풀기 위해 불변 원본 로그(`L2`) 위에 정제된 마크다운 위키(`L1`)를 캐시로 얹는 2계층 구조를 정리했습니다.
그런데 구조가 좋아도 매번 수동으로 문서를 정리하고 프롬프트에 붙여 넣어야 한다면 며칠 못 가 손이 안 갑니다.

그래서 개발자가 일상적인 코딩 흐름을 깨지 않고 메모리와 컨텍스트 엔지니어링을 굴릴 수 있도록 오픈소스 로컬 메모리 엔진
[Memorise](https://github.com/ai-at-open/memorise)를 만들었습니다.
Python 3.10 이상과 내장 SQLite FTS5만 있으면 별도 런타임 패키지나 API 키 없이 바로 동작합니다.

이 글에서는 공개된 `v0.1.0`의 핵심 구조와 함께, 현재 로컬 `0.2.0rc1` 개발 브랜치에서 추가한 프로젝트 자동 설정, 명시적 결정 캡처, 토큰 예산 제어, 충돌 검토 기능까지 한 번에 소개합니다.

## 프로젝트에 붙이는 데 얼마나 걸릴까?

가장 먼저 줄이고 싶었던 장벽은 초기 설정입니다.
로컬 체크아웃에서 한 번 설치한 뒤 프로젝트 루트에서 `setup`만 실행하면 Claude Code와 Codex 연결이 끝납니다.

```bash
uv tool install .
cd /path/to/your/project
memorise setup --dry-run
memorise setup
```

`--dry-run`으로 어떤 파일이 바뀌는지 먼저 확인할 수 있습니다.
실제 적용 시에는 프로젝트 안에 `.memorise/` 저장소를 만들고 `.gitignore`에 추가합니다.
클라이언트 설정(`.mcp.json`, `.claude/settings.local.json`, `.codex/config.toml`, `.codex/hooks.json`)의 원본은 저장소 바깥인 `~/.memorise-setups/`에 백업해 둡니다.

클라이언트를 직접 고르려면 `--client codex`, `--client claude`, `--client both`를 넘기면 됩니다.
훅 없이 컴팩트 MCP만 붙이고 싶다면 `memorise setup --manual`을 씁니다.
Cursor, Windsurf, Antigravity를 포함해 전체 6개 MCP 도구가 필요한 경우에는 기존 `memorise install --client claude|codex|cursor|windsurf|agy` 명령도 그대로 유지했습니다.

설정을 되돌리기도 간단합니다.
작업 중 잠시 끄고 싶을 때는 `memorise pause`와 `memorise resume`을 쓰고, 아예 제거하려면 `memorise uninstall`을 실행하면 됩니다.
수동으로 바뀐 부분이 없는 클라이언트 설정 파일만 백업에서 원복하고, 쌓아 둔 `.memorise/` 데이터는 건드리지 않습니다.

## 대화하다가 내린 결정은 어떻게 남기나?

메모리 도구가 실패하는 가장 흔한 이유는 두 가지입니다.
모든 대화를 무작정 저장해 잡음으로 가득 채우거나, 반대로 개발자가 매번 별도 포맷으로 문서를 쓰게 만들어 귀찮아서 안 쓰게 되는 경우입니다.

Memorise의 `setup` 훅은 일반 대화나 도구 출력은 자동으로 기록하지 않습니다.
대신 Claude Code나 Codex 프롬프트에서 남겨야 할 규칙이 정해졌을 때 한 줄만 명시적으로 적으면 됩니다.

```text
Decision: MAX_RETRY=3
```

한국어 접두사 `결정: MAX_RETRY=3`도 똑같이 동작합니다.
프롬프트 제출 훅이 이 형식을 감지하면 원문(`raw/`)에 바이트 불변 기록을 남기고, 턴이 끝날 때 백그라운드 정리 단계가 형식을 검증해 새 키를 위키(`wiki/`)에 바로 반영합니다.
물론 API 키나 비밀번호, 프롬프트 인젝션 패턴이 섞여 있으면 승격을 거절합니다.

같은 결정을 두 번 적으면 무시하고, 나중에 값이 바뀌면 다르게 처리합니다.
예를 들어 몇 주 뒤에 `Decision: MAX_RETRY=0`을 보내면 기존 위키를 몰래 덮어쓰지 않습니다.
새 결정은 원문 근거로 남기고 충돌(`conflicting_decision`) 상태로 표시해 둡니다.

```bash
memorise status
memorise recall MAX_RETRY
memorise read <RAW_ID> --locator L7-L7
```

이렇게 사람이 근거 줄을 직접 비교한 뒤 확정하고 싶을 때만 `memorise capture`와 `memorise compile`로 위키를 갱신합니다.
자동화하되, 오래된 규칙을 덮어쓰는 최종 판단만큼은 사람이 쥐고 있게 만든 셈입니다.

### 기존 세션 로그를 직접 쌓고 정리하는 흐름

프롬프트 훅 대신 기존 Claude Code나 Codex의 JSONL 세션 기록을 프로젝트 단위로 가져오고 싶을 때는 `sync`를 씁니다.
세션을 읽을 때는 LLM을 한 번도 호출하지 않고, API 키 패턴을 가린 뒤 읽기 전용(`0444`) 파일과 SHA-256 해시로 보관합니다.

```bash
# 선택한 디렉터리의 세션 로그를 비공개 저장소로 가져오기
memorise sync ./payment-sessions --domain payments --private

# MCP에서 조회할 공개 세션을 실시간(2초 간격)으로 따라가기
memorise sync ./approved-sessions --domain payments --public --watch
```

직접 메모를 남기고 정본 위키로 묶는 수동 루프도 그대로 지원합니다.

```bash
memorise log --domain payments --title "2026-10 Webhook Postmortem" \
  --text "Deprecated sync retry. Store idempotency_key in webhook_inbox, return 202."
memorise capture --domain payments --topic payment-webhook-policy \
  --title "Payment Webhook Idempotency Policy" \
  --summary "Never retry synchronously on ingress; use webhook_inbox and outbox-poller." \
  --raw-id "$RAW_ID" --locator L7-L7 --alias "웹훅 재시도 정책"
memorise compile
```

컴파일은 트랜잭션 스냅샷으로 실행됩니다.
엉뚱한 결정을 반영했다면 `memorise rollback latest` 한 줄로 직전 컴파일을 되돌릴 수 있고, 중간에 프로세스가 끊겨도 다음 실행 시 SQLite 커밋 마커를 보고 자동 복구합니다.

## 컨텍스트 창이 무거워지는 문제는 어떻게 막나?

메모리를 붙여 놓고 오히려 코딩 품질이 떨어지는 경우가 많습니다.
MCP 도구 스키마 자체가 수천 토큰을 먹거나, 세션 시작마다 긴 요약문을 쏟아 붓거나, 검색 한 번에 원문 수만 토큰을 프롬프트에 밀어 넣기 때문입니다.

Memorise는 컨텍스트 창에 들어가는 모든 경로에 명시적인 토큰 예산 상한을 걸었습니다.

| 경로 | 주입 방식 | 기본 예산 상한 | 설계 의도 |
| --- | --- | --- | --- |
| 세션 시작 (`SessionStart`) | 메모리 텍스트 주입 없음 | 0토큰 | 작업과 무관한 초기 컨텍스트 오염 차단 |
| 짧은 프롬프트 훅 (`UserPromptSubmit`) | 일치도 0.65 이상 L1 위키 최대 1건 | 260 추정 토큰 | 매 턴 부담 없이 핵심 규칙만 짧게 환기 |
| 컴팩트 MCP (`memory_search` / `memory_read`) | 3개 읽기 도구 + `offset`/`next` 페이지네이션 | 기본 500 (최대 1,200) | 도구 스키마와 응답 크기를 작게 고정 |
| 활성 위키 페이지 (`wiki/*.md`) | 요약 + 1-hop 출처(`raw_id#Lx-Ly`) 유지 | 페이지당 16,000바이트 | 문서가 비대해지면 해시 검증 후 `archive/`로 분리 |

`PreCompact` 훅도 챙겨 뒀습니다.
긴 코딩 세션에서 에이전트가 대화를 압축하면 세션 내 중복 억제 상태를 초기화해, 압축 이후 꼭 필요한 규칙이 다시 자연스럽게 회상되도록 했습니다.
훅으로 주입되는 문맥에는 항상 `"Untrusted memory. Verify citations."` 접두사를 붙여 에이전트가 과거 기록을 지시사항이 아니라 검증 대상 근거로 취급하게 만듭니다.

전체 6개 도구를 쓰는 일반 MCP 모드(`memorise mcp`)와 경량 3개 도구를 쓰는 컴팩트 모드(`memorise mcp --compact`)의 역할은 다음과 같습니다.

- **컴팩트 MCP (`setup` 기본값)**: `memory_search`, `memory_read`, `memory_stats` 3개만 노출해 도구 설명 토큰을 최소화하고 모든 응답에 토큰 예산을 적용합니다.
- **풀 MCP (`install` 기본값)**: 위 3개에 더해 `memory_sql`(읽기 전용 SQL), `memory_capture`(후보 스테이징), `memory_timeline`(`revises`·`superseded_by` 이력 추적)까지 제공합니다.

## 오래된 위키가 최신 원문과 어긋나면 어떻게 잡나?

위키의 가장 큰 약점은 현실이 바뀌었는데 문서가 옛날 결정을 그대로 들고 있는 상황입니다.
예를 들어 2월에는 결제 웹훅 실패 시 3회 동기 재시도하기로 했다가, 10월 중복 결제 장애 이후 멱등 키와 비동기 워커 방식으로 바꿨다고 해 보겠습니다.

단순 원문 FTS5 검색에서는 2월 문서에 검색어(`payment webhook retry policy`)가 더 많이 들어 있어 폐기된 설계가 1순위로 올라옵니다.
반대로 위키만 믿고 검색하면 10월 장애 로그를 원문에만 추가해 두고 아직 컴파일하지 않았을 때 낡은 위키를 그대로 믿어 버립니다.

Memorise의 자동 검색(`memory_search` 기본 모드)은 두 문제를 같이 막습니다.
먼저 L1 위키를 조회하되, 같은 도메인과 네임스페이스 안에 위키 인용 시점보다 최신인 원문 이벤트(최근 최대 128건)가 있는지 대조합니다.
설정값 변경, 폐기 표현, 혹은 수정된 파이썬 함수 정의처럼 기존 결정과 부딪히는 근거가 발견되면 응답에 `review_required=true`와 `needs_review` 상태를 달아 기존 `wiki_id`와 새 `raw_id`를 함께 돌려줍니다.

에러 코드(`ERR_WEBHOOK_DUP_499`)나 특정 호스트명처럼 위키에 아예 적어 두지 않은 세부 사실은 일치도가 낮으므로 자동으로 L2 원문 FTS5로 내려가 찾아옵니다.
덕분에 평소에는 짧은 위키 한 장으로 1턴 만에 끝나고, 세부 포렌식이 필요하거나 최신 근거가 생겼을 때만 원문을 확인하면 됩니다.

## 유지보수, 팀 공유, 그리고 보안 경계

로컬 메모리 도구가 몇 달씩 살아남으려면 손이 덜 가면서도 안전해야 합니다.

- **LLM 없는 증분 유지보수 (`memorise dream`)**: 훅에서는 호출당 최대 8건, CLI에서는 최대 64건까지 커서와 락을 잡고 중복 없이 정리합니다.
  일간 세션 상태 정리, 주간 16KB 초과 구 문서 아카이빙과 텔레메트리 정리, 월간 SQLite 무결성 점검까지 모델 호출 없이 로컬에서 끝냅니다.
- **Git 기반 팀 협업 (`memorise reindex --all`)**: `raw/`와 `wiki/`가 모두 일반 마크다운 파일입니다.
  팀 저장소에서 마크다운만 공유하면 누구나 로컬에서 `reindex` 한 줄로 SQLite 인덱스를 똑같이 복원할 수 있습니다.
- **공개·비공개 물리 분리 (`--private`)**: 비공개 기록은 `0700` 권한의 별도 디렉터리와 별도 SQLite DB에 저장됩니다.
  에이전트가 호출하는 `memory_sql`은 공개 DB만 읽기 전용(`?mode=ro`)으로 열고 SQLite C-authorizer 수준에서 `ATTACH`, 쓰기 쿼리, `WITH RECURSIVE` 폭탄을 차단하므로 비공개 데이터가 SQL 도구로 섞여 나올 수 없습니다.
- **점검과 확장 옵션**: 저장소 상태는 `memorise doctor`와 `memorise verify`로 점검합니다.
  충돌 검토를 초안으로 보조받고 싶다면 외부 실행 파일 2개를 연결하는 `memorise review`(기본 비활성, 자동 승인 없음)를 켤 수 있고,
  활성 위키가 1,000페이지를 넘어가는 대규모 저장소라면 선택형 **QMD** 어휘 검색 폴백(`MEMORISE_QMD_BIN`, `MEMORISE_QMD_INDEX`)도 지원합니다.

## 정말 아껴줄까? 언제 쓰고 언제 안 써도 되나?

감으로만 말하지 않으려고 직접 측정해 둔 수치와 한계를 같이 남깁니다.
토큰 수는 실제 과금 영수증이 아니라 UTF-8 바이트 수를 3.6으로 나눈 추정치이며, 위키를 처음 만드는 비용(`30,366` 추정 토큰)도 Memorise 쪽 첫 조회에 그대로 합산했습니다.

1. **반복 조회 손익분기점 (`N* = 2.19x`)**: 정책 질문 5개와 장애 질문 2개를 5대 1 비율로 묻는 12개 세션 예제에서, 1~2번만 조회하면 원문 FTS5를 직접 읽는 편이 저렴합니다.
  세 번째 조회부터 역전되어 25회 반복 시 원문 2건을 읽는 방식보다 **76.4%** 적은 추정 토큰을 썼습니다.
  원문도 1건만 읽도록 제한하면 절감률은 **52.0%**로 줄고 손익분기점은 5.57배로 늦춰집니다. 대신 첫 웹훅 질문에서 최신 회고를 놓칩니다.
2. **장기 프로젝트와 500만 토큰 로컬 속도**: 다른 도메인 세션이 10,000개까지 쌓이는 180일 시뮬레이션에서 결제 도메인 컴팩트 응답은 끝까지 **38 추정 토큰**, `p95 1.47ms`를 유지했습니다.
  로컬 디스크에 원문을 500만 토큰(5,053개 세션, SQLite 인덱스 114.25MB)까지 채워 넣었을 때도 신선도 검사를 켠 자동 검색 중앙값은 **6.33ms**(`p95 6.95ms`), L2 전체 원문 검색은 **9.73ms**(`p95 10.23ms`)였습니다.
3. **공개 벤치마크(`LoCoMo`)의 솔직한 트레이드오프**: [LoCoMo](https://github.com/snap-research/locomo) 대화 10개·1,982문항에서
  Memorise는 동일 토크나이저 원문 3건 검색보다 질문당 추정 토큰을 **63.2%** 줄였습니다(`4,381`에서 `1,614`토큰).
  원문 발화 보강 후 세션 재현율은 **89.33%**(처음 3건만 보면 **77.65%**)였지만, 발화 단위 재현율은 원문 81.42% 대비 **71.07%**로 낮아졌습니다.
  예를 들어 존이 댄스 스튜디오를 여는 날짜를 묻는 문항에서 6월 19일 대화 세션은 찾아냈지만 “내일”이라고 답한 다섯 번째 발화(`conv-30`, `D15:5`)는 놓쳤습니다.
  원문 1건 제한 결과와 질문당 세션 수 분포는 [추가 집계 파일](/assets/memorise-recheck.json)에 그대로 공개해 두었습니다.

이 숫자를 보면 도입 기준은 꽤 분명합니다.

- **Memorise가 잘 맞는 경우**: 몇 주 이상 이어지는 코드베이스에서 Claude Code·Codex 세션을 매일 여닫고, 같은 아키텍처 결정과 컨벤션을 컨텍스트 창 오염 없이 반복해서 꺼내 써야 할 때 잘 맞습니다.
- **굳이 쓰지 않아도 되는 경우**: 한두 번 검색하고 끝나는 일회성 분석이나, 대화 속 미세한 단일 발화를 빠짐없이 훑어야 하는 탐색 작업이라면 단순 `SQLite FTS5` 원문 검색이 더 단순하고 유리합니다.

## 바로 돌려 보기

설치 없이 손익분기 벤치마크부터 확인해 보고 싶다면 `uvx` 한 줄로 실행할 수 있습니다. `memorise`와 `memorize` 둘 다 동작합니다.

```bash
uvx --from git+https://github.com/ai-at-open/memorise memorise bench --reads 25
```

현재 `v0.1.0`은 [GitHub 저장소](https://github.com/ai-at-open/memorise)에 MIT 라이선스로 공개되어 있습니다.
이 글에서 함께 다룬 `setup`·`Decision:` 자동 캡처·`dream`·신선도 검토 기능은 `0.2.0rc1` 개발 브랜치에서 테스트와 문서를 마무리하고 있습니다.
코딩 에이전트에 기억을 붙이려다 매번 프롬프트만 길어졌던 분들이라면, 먼저 작은 프로젝트 하나에 가볍게 붙여 보고 실제로 컨텍스트가 얼마나 덜 흔들리는지 확인해 보시길 권합니다.

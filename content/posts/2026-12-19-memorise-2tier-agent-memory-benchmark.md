---
title: "Memorise 오픈소스 공개: 초기 컴파일 비용까지 포함한 2계층 에이전트 메모리 실측 벤치마크"
seo_title: "Memorise 2계층 에이전트 메모리 오픈소스 & 벤치마크 - ai.at.open"
description: "외부 의존성 0개 Python 표준 라이브러리로 구현한 2계층 에이전트 메모리 MCP 엔진 Memorise의 아키텍처와 손익분기점(N*=2.19x), ACL 2024 LoCoMo 1,982문항, 500만 토큰 레이턴시 실측 결과를 공개합니다."
slug: "memorise-2tier-agent-memory-benchmark"
date: "2026-12-19"
tags:
  - Open Source
  - Agent Memory
  - MCP
  - SQLite FTS5
  - Benchmark
---

앞선 글([LLM-Wiki 세컨드 브레인은 이제 쓸모없을까?](https://ai-at-open.github.io/posts/agent-memory-bitter-lesson-llm-wiki/))에서 원본 이벤트 로그만 `SQLite + FTS5`로 직접 뒤지는 방식과 유휴 시간에 마크다운 위키를 정제해 두는 방식을 실무 코딩 환경 기준으로 비교해 봤습니다.

글을 올리고 나니 자연스럽게 다음 질문이 남았습니다.

유휴 시간에 LLM이 위키를 정제하는 데 쓴 초기 컴파일 토큰까지 전부 비용에 합산하면, 도대체 몇 번째 조회부터 원본 로그 직접 검색보다 저렴해질까요? 그리고 자체 제작한 유리한 예제 말고 공개된 학술 장기 기억 데이터셋에 그대로 넣었을 때도 정말 토큰이 줄고 근거 재현율이 유지될까요?

머릿속 계산 대신 코드로 답을 확인하려고 외부 런타임 의존성 0개(Python 3.10+ 표준 라이브러리 + 내장 `sqlite3 FTS5` 단독)로 동작하는 2계층 에이전트 메모리 엔진 **[Memorise](https://github.com/ai-at-open/memorise)**를 구현해 MIT 라이선스로 공개했습니다.

{{MEMORISE_BENCHMARK_CHART}}

## 왜 다시 바퀴를 깎았나: L1 위키 캐시 + L2 불변 원본 원장

기존 에이전트 메모리 도구들을 실제 코딩 저장소에 붙이려 할 때마다 아쉬웠던 지점은 세 가지였습니다.

1. **원본 유실**: 쓰기 시점에 대화를 요약해 벡터 DB에 넣고 원본 세션 문맥을 버리면, 몇 주 뒤 특정 장애 에러 코드(`ERR_WEBHOOK_DUP_499`)나 카나리 노드 IP를 찾을 때 복구할 방법이 없습니다.
2. **무거운 외부 의존성**: 로컬 코딩 에이전트 하나에 기억력을 붙이자고 Docker 컨테이너, 별도 벡터 DB, 무거운 패키지 트리를 띄우는 건 배보다 배꼽이 큽니다.
3. **구버전 설계 부활**: 원본 로그에 `FTS5`만 걸어 두면 여덟 달 전 길게 토론했던 폐기된 v1 설계 로그가 짧은 최신 장애 회고록보다 BM25 상위에 걸려 에이전트가 옛날 설계를 다시 구현하는 사고가 터집니다.

`Memorise`는 컴퓨터 구조의 캐시 계층(`L1 Cache + Disk`)을 그대로 가져와 이 세 가지를 단순하게 풀었습니다.

- **L2 불변 원본 원장(`raw/sources/*.md` + `SQLite WAL/FTS5`)**: `Claude Code`, `Codex`, `Antigravity` 세션 JSONL이나 마크다운 기록을 LLM 토큰 **0개**로 즉시 적재합니다. 저장 전 API 키·토큰 패턴을 먼저 마스킹하고 읽기 전용(`0444`)과 SHA-256 해시로 바이트 불변성을 검증합니다.
- **L1 정본 위키 캐시(`wiki/*.md`)**: 후보(`inbox/`)를 트랜잭션 단위로 컴파일해 현재 유효한 규칙(`status: active`), 대체된 과거 결정(`revises` / `superseded`), 한영·코드 심볼 별칭, 그리고 반드시 **1-hop 원본 파일·라인 위치(`raw_id#L7-L18`)**를 함께 기록합니다. 잘못 컴파일되면 `memorise rollback latest` 한 줄로 직전 스냅샷으로 되돌리고, 팀 Git 저장소에서는 마크다운 파일만으로 `memorise reindex`를 실행해 SQLite 인덱스를 100% 복원할 수 있습니다.
- **L1 고속 경로와 커버리지 기반 L2 자동 폴백**: `memory_search`는 먼저 가벼운 L1 위키 캐시를 확인해 일치율이 높으면 원본 500만 토큰 테이블을 아예 스캔하지 않고 1턴 만에 반환합니다. 반대로 위키에 적히지 않은 세부 에러 코드나 포트 번호 질문이 들어오면 정보 토큰 커버리지가 낮아진 것을 감지해 자동으로 L2 원본 `FTS5` 검색으로 내려갑니다.

보안 경계도 물리적으로 나눴습니다. 민감한 개인 기준이나 비공개 메모(`--private`)는 `0700` 권한의 별도 디렉터리와 별도 SQLite 파일(`private/.index/memory.sqlite3`)에 격리됩니다. 에이전트에게 열어주는 읽기 전용 SQL 도구(`memory_sql`)는 공개 DB 파일만 `?mode=ro`로 열며, C 레벨 `sqlite3.set_authorizer`와 가상머신 스텝 예산(`set_progress_handler`)으로 데이터 변경, `ATTACH`, 재귀 CTE 폭탄을 원천 차단합니다.

## 속임수 없는 3종 벤치마크 실측 결과

오픈소스 메모리 벤치마크가 흔히 비판받는 지점은 자기 엔진에만 유리한 가중치를 넣거나 초기 색인·컴파일 비용을 슬쩍 빼버리는 것입니다. 이번 측정([benchmark_report.json](https://github.com/ai-at-open/memorise/blob/main/benchmarks/results/benchmark_report.json))에서는 다음 세 가지 원칙을 강제했습니다.

- 원본 `SQL + FTS5` 검색 결과에 임의의 멀티턴 부풀리기 배수를 곱하지 않고 실제 반환 문서 바이트 기준 토큰만 계산한다.
- 스프린트 동안 한 번도 조회되지 않은 백그라운드 도메인 세션 6개를 포함해, 2단계 L1 위키 컴파일에 들어간 초기 토큰(`30,366` 토큰)을 100% `Memorise` 누적 토큰에 먼저 부과한다.
- 토크나이저 차이로 인한 착시를 막기 위해 기본 `unicode61`뿐 아니라 `Memorise`와 동일한 다국어·코드 토크나이저를 쓴 `Raw-FTS5`도 나란히 측정한다.

### 1. 손익분기점(`Break-Even N* = 2.19x`): 어디서 지고 어디서 이기나

12개 엔지니어링 세션(설계 개편 이력, 한영 교차 질의, 미컴파일 장애 포렌식 코드 포함)에서 조회 반복 배수 `N`을 `1x`부터 `50x`까지 늘려가며 총 누적 토큰을 측정했습니다.

- **`N = 1x` (단발성 조회)**: `Raw-Only FTS5` **22,397 토큰** vs `Memorise` **35,566 토큰** (`30,366` 컴파일 + `5,200` 조회). 한두 번 묻고 버릴 로그라면 원본 SQLite 단독이 확실히 더 쌉니다.
- **`N = 2x`**: `Raw-Only FTS5` **37,468 토큰** vs `Memorise` **37,630 토큰**으로 사실상 동률이 됩니다.
- **`N = 3x` (손익분기 `N* = 2.19x` 돌파)**: `Raw-Only FTS5` 52,539 토큰 vs `Memorise` **39,694 토큰**(`-24.4%`)으로 역전됩니다.
- **`N = 25x` (실무 스프린트 반복 참조)**: `Raw-Only FTS5` 413,405 토큰 vs `Memorise` **97,646 토큰**으로 초기 컴파일 비용을 다 합쳐도 **총 누적 토큰이 76.4% 절감**(순수 조회 토큰 기준 `-83.7%`)되며, `50x`에서는 **80.1%**(`826,810` → `164,926` 토큰)까지 절감됩니다.

정확도 절제 실험(Ablation) 결과도 2계층이 왜 둘 다 필요한지 그대로 보여줍니다. 사전 요약만 남긴 `Eager Lossy`와 L2 폴백을 끈 `L1-Only Wiki`는 모두 미수록 장애 코드·노드 IP 질문에서 막혀 **92.6%**에 그쳤고, `Raw-Only FTS5`는 장황한 구버전 v1 설계 로그가 BM25 1위로 올라오는 함정에 걸려 Top-1 기준 **63.0%**에 머물렀습니다. 두 계층을 결합한 `Memorise`만 개편된 최신 정책과 원본 포렌식 질의를 모두 통과해 **100.0%**를 기록했습니다.

### 2. 공식 학술 벤치마크 교차 검증: ACL 2024 `LoCoMo` (1,982문항)

자체 시나리오 바깥에서도 검증하기 위해 Snap Research가 공개한 장기 다중 세션 대화 벤치마크 `LoCoMo` 원본(`locomo10.json`, `sha256: 79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`) 전체 대화 10개, 근거 라벨이 붙은 **1,982개 질의응답**을 평가했습니다. 저자의 주관이 개입되지 않도록 데이터셋 자체에 수록된 세션 요약과 관찰 노트를 그대로 L1에 컴파일해 비교했습니다.

- **세션 근거 재현율(`Session Recall@3`)**: 기본 `Vanilla SQLite FTS5` `78.59%`, 동일 토크나이저 `Raw-FTS5` `81.36%`, `L1-Only` `76.92%` 대비 **`Memorise` 2계층(L1 + 1-hop 턴 슬라이스 + L2 이벤트 보강)이 `89.33%`**로 가장 높았습니다.
- **질의당 평균 유입 토큰**: `Raw-FTS5` `4,381` tok/q(`Vanilla FTS5` `3,219` tok/q)에서 **`Memorise` `1,614` tok/q로 63.2% 감소**했습니다.
- **한계와 트레이드오프**: `LoCoMo`는 코딩 로그와 달리 한 세션이 900토큰 남짓한 깨끗한 일상 대화라, 세션 3개 원문 전체(`4,381` 토큰)를 통째로 붓는 방식이 개별 턴 ID 재현율(`81.42%` vs `Memorise` `71.07%`, `L1-Only` `62.78%`)에서는 유리한 구간이 존재합니다. 요약과 정밀 슬라이싱이 토큰을 3분의 1로 줄이는 대신 주변부 턴 일부를 덜 가져오는 정직한 트레이드오프이며, 저장소의 `benchmarks/run_suite.py`로 누구나 똑같이 재현할 수 있습니다.

### 3. 로컬 500만 토큰 온디스크 스케일과 지연 시간

네트워크 왕복이 없는 내장 SQLite WAL + L1 고속 경로 조합이 대용량에서 얼마나 버티는지 실제 디스크에 `5만` → `50만` → `500만` 토큰을 채워 측정했습니다.

- **5만 토큰(`1.3MB` DB)**: L1 히트 `p50` **0.94ms** (`p95` 1.15ms) / L2 FTS5 `p50` 6.15ms
- **50만 토큰(`11.6MB` DB)**: L1 히트 `p50` **1.36ms** (`p95` 1.46ms) / L2 FTS5 `p50` 7.54ms
- **500만 토큰(`114.1MB` DB, 5,083세션)**: L1 히트 `p50` **3.62ms** (`p95` 3.82ms) / L2 FTS5 `p50` 21.02ms

Ubuntu, macOS, Windows 3대 OS와 Python 3.10~3.13 매트릭스에서 16-워커 멀티프로세스 동시 쓰기·컴파일 스트레스 테스트와 적대적 `FTS5` 구문 퍼징 테스트까지 모두 통과시켜 두었습니다.

## 10초 체험과 에이전트 MCP 연결

저장소를 클론하거나 API 키를 준비할 필요 없이 `uvx`가 설치된 터미널에서 아래 한 줄로 손익분기 벤치마크를 바로 돌려보실 수 있습니다. (`memorise`와 미국식 철자 `memorize` 명령어가 둘 다 동작합니다.)

```bash
# 1. 클론 없이 손익분기(Break-Even N*) 벤치마크 즉시 실행
uvx --from git+https://github.com/ai-at-open/memorise memorise bench --reads 25

# 2. CLI 설치 및 코딩 에이전트 MCP 설정 1줄 자동 병합 (자동 .bak 백업 지원)
uv tool install git+https://github.com/ai-at-open/memorise.git
memorise install --client claude
# Codex / Cursor / Windsurf / Antigravity 지원:
# memorise install --client codex --scope user
```

직접 운영 중인 프로젝트 세션 로그를 넣어보시거나 `Memorise`가 실패하는 까다로운 반례, 새로운 에이전트 하네스 파서 요청이 있다면 언제든 GitHub 저장소에 이슈와 PR을 남겨주세요.

- GitHub 저장소: [https://github.com/ai-at-open/memorise](https://github.com/ai-at-open/memorise)
- 배경 아티클(1편): [LLM-Wiki 세컨드 브레인은 이제 쓸모없을까? 에이전트 메모리의 Bitter Lesson을 실무에서 다시 계산해보자](https://ai-at-open.github.io/posts/agent-memory-bitter-lesson-llm-wiki/)
